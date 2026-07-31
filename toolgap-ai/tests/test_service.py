from toolgap_ai.config import Settings
from toolgap_ai.core.registry import ToolRegistry
from toolgap_ai.core.service import ToolgapService, build_default_registry
from toolgap_ai.persistence.store import Store


def _service(tmp_path) -> ToolgapService:
    settings = Settings(data_dir=str(tmp_path / ".toolgap"))
    registry: ToolRegistry = build_default_registry()
    store = Store(settings.db_path)
    return ToolgapService(registry=registry, store=store, tools_dir=settings.tools_dir)


def test_full_tool_lifecycle(tmp_path):
    service = _service(tmp_path)
    request = "How many days are between 2026-01-01 and 2026-01-17?"

    # 1-5: capability gap detected, proposal generated, scanned, and tested.
    ask_result = service.ask(request)
    assert ask_result.status == "approval_required"
    assert ask_result.tool_name == "date_difference"
    assert ask_result.proposal_id is not None

    proposal = service.get_proposal(ask_result.proposal_id)
    assert proposal is not None
    assert proposal.security_findings == []
    assert proposal.test_output == [
        "PASS test_date_difference",
        "PASS test_date_difference_is_absolute",
    ]
    assert not service.registry.has("date_difference")

    # 6-8: human approval registers the tool.
    approve_result = service.approve(ask_result.proposal_id)
    assert approve_result.status == "completed"
    assert service.registry.has("date_difference")

    # 9-10: retry the original request and get the answer.
    retry_result = service.retry(ask_result.proposal_id)
    assert retry_result.status == "completed"
    assert retry_result.data == 16
    assert retry_result.tool_name == "date_difference"
