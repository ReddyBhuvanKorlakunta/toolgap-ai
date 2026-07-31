"""SQLite-backed persistence for proposals and audit events."""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from toolgap_ai.models.domain import AuditEvent, ToolProposal

_SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    id TEXT PRIMARY KEY,
    request TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    description TEXT NOT NULL,
    input_schema TEXT NOT NULL,
    output_description TEXT NOT NULL,
    code TEXT NOT NULL,
    tests_code TEXT NOT NULL,
    args TEXT NOT NULL,
    security_findings TEXT NOT NULL,
    test_output TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    proposal_id TEXT,
    tool_name TEXT,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class Store:
    """Thin SQLite persistence layer. One connection per call, safe for the demo CLI/API."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        directory = os.path.dirname(db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_proposal(self, proposal: ToolProposal) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO proposals
                    (id, request, tool_name, description, input_schema, output_description,
                     code, tests_code, args, security_findings, test_output, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    args=excluded.args,
                    security_findings=excluded.security_findings,
                    test_output=excluded.test_output,
                    status=excluded.status
                """,
                (
                    proposal.id,
                    proposal.request,
                    proposal.tool_name,
                    proposal.description,
                    json.dumps(proposal.input_schema),
                    proposal.output_description,
                    proposal.code,
                    proposal.tests_code,
                    json.dumps(proposal.args),
                    json.dumps(proposal.security_findings),
                    json.dumps(proposal.test_output),
                    proposal.status,
                    proposal.created_at,
                ),
            )

    def get_proposal(self, proposal_id: str) -> ToolProposal | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
        if row is None:
            return None
        return self._row_to_proposal(row, conn=None)

    def list_proposals(self) -> list[ToolProposal]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM proposals ORDER BY created_at DESC").fetchall()
        return [self._row_to_proposal(row, conn=None) for row in rows]

    def _row_to_proposal(self, row: tuple, conn: None) -> ToolProposal:
        (
            id_,
            request,
            tool_name,
            description,
            input_schema,
            output_description,
            code,
            tests_code,
            args,
            security_findings,
            test_output,
            status,
            created_at,
        ) = row
        return ToolProposal(
            id=id_,
            request=request,
            tool_name=tool_name,
            description=description,
            input_schema=json.loads(input_schema),
            output_description=output_description,
            code=code,
            tests_code=tests_code,
            args=json.loads(args),
            security_findings=json.loads(security_findings),
            test_output=json.loads(test_output),
            status=status,
            created_at=created_at,
        )

    def update_proposal_status(self, proposal_id: str, status: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE proposals SET status = ? WHERE id = ?", (status, proposal_id))

    def add_audit(self, event: AuditEvent) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events (id, event_type, proposal_id, tool_name, message, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event.id,
                    event.event_type,
                    event.proposal_id,
                    event.tool_name,
                    event.message,
                    event.created_at,
                ),
            )

    def list_audit(self) -> list[AuditEvent]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM audit_events ORDER BY created_at DESC").fetchall()
        return [
            AuditEvent(
                id=r[0],
                event_type=r[1],
                proposal_id=r[2],
                tool_name=r[3],
                message=r[4],
                created_at=r[5],
            )
            for r in rows
        ]
