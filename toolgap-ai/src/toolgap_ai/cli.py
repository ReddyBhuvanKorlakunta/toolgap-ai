"""Typer CLI for ToolGap AI."""

from __future__ import annotations

import json

import typer
from rich.console import Console
from rich.table import Table

from toolgap_ai.core.service import build_service

app = typer.Typer(help="ToolGap AI - a local-first agent that detects and builds its own missing tools.")
console = Console()


def _print_result(result) -> None:
    console.print_json(json.dumps(result.model_dump()))


@app.command()
def tools() -> None:
    """List every tool currently registered (builtin + approved generated)."""
    service = build_service()
    table = Table(title="Registered Tools")
    table.add_column("Name")
    table.add_column("Source")
    table.add_column("Description")
    for info in service.list_tools():
        table.add_row(info.name, info.source, info.description)
    console.print(table)


@app.command()
def ask(request: str) -> None:
    """Ask the agent to fulfill a natural-language request."""
    service = build_service()
    result = service.ask(request)
    _print_result(result)


@app.command()
def proposals() -> None:
    """Inspect every tool proposal generated so far."""
    service = build_service()
    for proposal in service.list_proposals():
        console.rule(f"{proposal.tool_name} ({proposal.id})")
        console.print(f"[bold]Status:[/bold] {proposal.status}")
        console.print(f"[bold]Request:[/bold] {proposal.request}")
        console.print(f"[bold]Description:[/bold] {proposal.description}")
        console.print(f"[bold]Input schema:[/bold] {proposal.input_schema}")
        console.print(f"[bold]Output description:[/bold] {proposal.output_description}")
        console.print(f"[bold]Security findings:[/bold] {proposal.security_findings or 'none'}")
        console.print("[bold]Test output:[/bold]")
        for line in proposal.test_output:
            color = "green" if line.startswith("PASS") else "red"
            console.print(f"  [{color}]{line}[/{color}]")
        console.print(f"[bold]Created at:[/bold] {proposal.created_at}")


@app.command()
def approve(proposal_id: str) -> None:
    """Approve a pending proposal, registering it as a live tool."""
    service = build_service()
    result = service.approve(proposal_id)
    _print_result(result)


@app.command()
def retry(proposal_id: str) -> None:
    """Retry the original request that triggered a (now-approved) proposal."""
    service = build_service()
    result = service.retry(proposal_id)
    _print_result(result)


@app.command()
def demo() -> None:
    """Run the full missing-capability lifecycle end to end, for a live demo."""
    service = build_service()
    request = "How many days are between 2026-01-01 and 2026-01-17?"

    console.rule("[bold]1. Initial request[/bold]")
    console.print(request)

    console.rule("[bold]2-5. Missing tool detected -> proposal -> security scan -> tests[/bold]")
    ask_result = service.ask(request)
    _print_result(ask_result)

    if ask_result.status != "approval_required" or ask_result.proposal_id is None:
        console.print("[red]Expected an approval_required response; stopping demo.[/red]")
        raise typer.Exit(code=1)

    proposal_id = ask_result.proposal_id
    proposal = service.get_proposal(proposal_id)
    if proposal is not None:
        for line in proposal.test_output:
            color = "green" if line.startswith("PASS") else "red"
            console.print(f"  [{color}]{line}[/{color}]")

    console.rule("[bold]6. Tool approved[/bold]")
    approve_result = service.approve(proposal_id)
    _print_result(approve_result)

    console.rule("[bold]7. Request retried[/bold]")
    retry_result = service.retry(proposal_id)
    _print_result(retry_result)

    console.rule("[bold]Done[/bold]")
    console.print(f"Result: [bold green]{retry_result.data}[/bold green]")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
