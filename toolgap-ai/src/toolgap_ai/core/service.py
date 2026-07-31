"""Orchestrates the full missing-capability -> proposal -> approval -> retry lifecycle."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

from toolgap_ai.builtin.calculator import calculator
from toolgap_ai.builtin.json_formatter import json_formatter
from toolgap_ai.config import Settings, get_settings
from toolgap_ai.core.planner import CapabilityGap, Plan, Planner, UnknownRequest
from toolgap_ai.core.recipes import get_recipe
from toolgap_ai.core.registry import ToolRegistry
from toolgap_ai.core.runner import TestRunner
from toolgap_ai.core.tool import Tool, ToolValidationError
from toolgap_ai.models.domain import AuditEvent, ToolProposal, ToolResult
from toolgap_ai.persistence.store import Store
from toolgap_ai.security.scanner import SecurityScanner


class ToolgapService:
    """Ties together the planner, security scanner, test runner, registry, and store."""

    def __init__(
        self,
        registry: ToolRegistry,
        store: Store,
        tools_dir: str,
        planner: Planner | None = None,
        scanner: SecurityScanner | None = None,
        runner: TestRunner | None = None,
    ) -> None:
        self.registry = registry
        self.store = store
        self.tools_dir = tools_dir
        self.planner = planner or Planner()
        self.scanner = scanner or SecurityScanner()
        self.runner = runner or TestRunner()
        os.makedirs(self.tools_dir, exist_ok=True)

    # ---- read paths -----------------------------------------------------
    def list_tools(self):
        return self.registry.list_tools()

    def list_proposals(self) -> list[ToolProposal]:
        return self.store.list_proposals()

    def get_proposal(self, proposal_id: str) -> ToolProposal | None:
        return self.store.get_proposal(proposal_id)

    def list_audit(self) -> list[AuditEvent]:
        return self.store.list_audit()

    # ---- primary lifecycle -----------------------------------------------------
    def ask(self, request: str) -> ToolResult:
        try:
            plan = self.planner.plan(request, self.registry)
        except UnknownRequest as exc:
            return ToolResult(status="error", message=str(exc))

        if isinstance(plan, Plan):
            return self._execute(plan.tool_name, plan.args)
        return self._propose(request, plan)

    def _execute(self, tool_name: str, args: dict[str, Any]) -> ToolResult:
        tool = self.registry.get(tool_name)
        try:
            data = tool.run(args)
        except ToolValidationError as exc:
            return ToolResult(status="error", message=str(exc), tool_name=tool_name)
        except Exception as exc:  # noqa: BLE001
            message = f"Tool '{tool_name}' raised: {exc}"
            return ToolResult(status="error", message=message, tool_name=tool_name)
        return ToolResult(
            status="completed",
            message=f"Executed {tool_name} successfully.",
            data=data,
            tool_name=tool_name,
        )

    def _propose(self, request: str, gap: CapabilityGap) -> ToolResult:
        try:
            recipe = get_recipe(gap.capability)
        except KeyError:
            return ToolResult(
                status="error",
                message=(
                    f"Missing capability detected for '{gap.capability}', "
                    "but no generation recipe is available."
                ),
            )

        findings = self.scanner.scan(recipe.code)
        test_output = self.runner.run_tests(recipe.code, recipe.tests_code) if not findings else []

        proposal = ToolProposal(
            request=request,
            tool_name=recipe.tool_name,
            description=recipe.description,
            input_schema=recipe.input_schema,
            output_description=recipe.output_description,
            code=recipe.code,
            tests_code=recipe.tests_code,
            args=gap.args,
            security_findings=findings,
            test_output=test_output,
        )
        self.store.save_proposal(proposal)
        self.store.add_audit(
            AuditEvent(
                event_type="proposal_created",
                proposal_id=proposal.id,
                tool_name=proposal.tool_name,
                message=f"Missing capability detected. Proposal created for {proposal.tool_name}.",
            )
        )
        return ToolResult(
            status="approval_required",
            message=f"Missing capability detected. Proposal created for {proposal.tool_name}.",
            proposal_id=proposal.id,
            tool_name=proposal.tool_name,
        )

    # ---- approval -----------------------------------------------------
    def approve(self, proposal_id: str) -> ToolResult:
        proposal = self.store.get_proposal(proposal_id)
        if proposal is None:
            return ToolResult(status="error", message=f"Proposal '{proposal_id}' not found.")
        if proposal.status != "pending":
            return ToolResult(
                status="error",
                message=f"Proposal '{proposal_id}' is not pending (status={proposal.status}).",
                proposal_id=proposal_id,
            )
        if proposal.security_findings:
            return ToolResult(
                status="error",
                message=f"Proposal '{proposal_id}' has unresolved security findings and cannot be approved.",
                proposal_id=proposal_id,
            )

        # Re-run tests at approval time so approval reflects the code as it will be shipped.
        test_output = self.runner.run_tests(proposal.code, proposal.tests_code)
        if not test_output or any(line.startswith("FAIL") for line in test_output):
            proposal.test_output = test_output
            self.store.save_proposal(proposal)
            return ToolResult(
                status="error",
                message=f"Generated tests failed for proposal '{proposal_id}'; approval aborted.",
                proposal_id=proposal_id,
            )

        module_path = Path(self.tools_dir) / f"{proposal.tool_name}.py"
        module_path.write_text(proposal.code)

        func = self._load_function(module_path, proposal.tool_name)
        self.registry.register(
            Tool(
                name=proposal.tool_name,
                description=proposal.description,
                input_schema=proposal.input_schema,
                func=func,
                source="generated",
            )
        )

        proposal.test_output = test_output
        proposal.status = "approved"
        self.store.save_proposal(proposal)
        self.store.add_audit(
            AuditEvent(
                event_type="proposal_approved",
                proposal_id=proposal.id,
                tool_name=proposal.tool_name,
                message=f"Tool '{proposal.tool_name}' approved and registered.",
            )
        )
        return ToolResult(
            status="completed",
            message=f"Tool '{proposal.tool_name}' approved and registered.",
            proposal_id=proposal_id,
            tool_name=proposal.tool_name,
        )

    def retry(self, proposal_id: str) -> ToolResult:
        proposal = self.store.get_proposal(proposal_id)
        if proposal is None:
            return ToolResult(status="error", message=f"Proposal '{proposal_id}' not found.")
        if proposal.status != "approved":
            return ToolResult(
                status="error",
                message=f"Proposal '{proposal_id}' is not approved yet (status={proposal.status}).",
                proposal_id=proposal_id,
            )
        if not self.registry.has(proposal.tool_name):
            return ToolResult(
                status="error",
                message=f"Tool '{proposal.tool_name}' is approved but not loaded in the registry.",
                proposal_id=proposal_id,
            )

        result = self._execute(proposal.tool_name, proposal.args)
        self.store.add_audit(
            AuditEvent(
                event_type="request_retried",
                proposal_id=proposal.id,
                tool_name=proposal.tool_name,
                message=f"Retried original request using '{proposal.tool_name}'.",
            )
        )
        return result

    # ---- startup: reload previously approved generated tools ----
    def load_generated_tools(self) -> None:
        for proposal in self.store.list_proposals():
            if proposal.status != "approved" or self.registry.has(proposal.tool_name):
                continue
            module_path = Path(self.tools_dir) / f"{proposal.tool_name}.py"
            if not module_path.exists():
                continue
            try:
                func = self._load_function(module_path, proposal.tool_name)
            except Exception:  # noqa: BLE001
                continue
            self.registry.register(
                Tool(
                    name=proposal.tool_name,
                    description=proposal.description,
                    input_schema=proposal.input_schema,
                    func=func,
                    source="generated",
                )
            )

    @staticmethod
    def _load_function(module_path: Path, function_name: str):
        module_name = f"toolgap_generated_{function_name}"
        spec = importlib.util.spec_from_file_location(module_name, module_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load module from {module_path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        return getattr(module, function_name)


def build_default_registry() -> ToolRegistry:
    """A fresh registry containing only the builtin tools."""
    registry = ToolRegistry()
    registry.register(
        Tool(
            name="calculator",
            description="Evaluates a basic arithmetic expression without using eval().",
            input_schema={"expression": "str"},
            func=calculator,
            source="builtin",
        )
    )
    registry.register(
        Tool(
            name="json_formatter",
            description="Pretty-prints a JSON string with 2-space indentation.",
            input_schema={"text": "str"},
            func=json_formatter,
            source="builtin",
        )
    )
    return registry


def build_service(settings: Settings | None = None) -> ToolgapService:
    """Factory used by both the CLI and the API so they share the same on-disk state."""
    settings = settings or get_settings()
    registry = build_default_registry()
    store = Store(settings.db_path)
    service = ToolgapService(registry=registry, store=store, tools_dir=settings.tools_dir)
    service.load_generated_tools()
    return service
