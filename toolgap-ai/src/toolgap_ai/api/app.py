"""FastAPI application: JSON API + a minimal browser demo UI."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from toolgap_ai import __version__
from toolgap_ai.core.service import build_service
from toolgap_ai.models.domain import AuditEvent, ToolInfo, ToolProposal, ToolResult

app = FastAPI(title="ToolGap AI", version=__version__)
service = build_service()


class AskRequest(BaseModel):
    request: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tools", response_model=list[ToolInfo])
def list_tools() -> list[ToolInfo]:
    return service.list_tools()


@app.get("/proposals", response_model=list[ToolProposal])
def list_proposals() -> list[ToolProposal]:
    return service.list_proposals()


@app.get("/audit", response_model=list[AuditEvent])
def list_audit() -> list[AuditEvent]:
    return service.list_audit()


@app.post("/ask", response_model=ToolResult)
def ask(payload: AskRequest) -> ToolResult:
    return service.ask(payload.request)


@app.post("/proposals/{proposal_id}/approve", response_model=ToolResult)
def approve(proposal_id: str) -> ToolResult:
    result = service.approve(proposal_id)
    if result.status == "error" and "not found" in result.message:
        raise HTTPException(status_code=404, detail=result.message)
    return result


@app.post("/proposals/{proposal_id}/retry", response_model=ToolResult)
def retry(proposal_id: str) -> ToolResult:
    result = service.retry(proposal_id)
    if result.status == "error" and "not found" in result.message:
        raise HTTPException(status_code=404, detail=result.message)
    return result


_INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>ToolGap AI</title>
<meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
  :root { color-scheme: light dark; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; max-width: 860px; margin: 40px auto; padding: 0 16px; line-height: 1.5; }
  h1 { font-size: 1.5rem; }
  .card { border: 1px solid #8884; border-radius: 10px; padding: 16px; margin-bottom: 16px; }
  input[type=text] { width: 100%; padding: 8px; font-size: 1rem; box-sizing: border-box; }
  button { padding: 8px 14px; font-size: 0.95rem; margin-top: 8px; margin-right: 8px; cursor: pointer; border-radius: 6px; border: 1px solid #8884; background: #6366f1; color: white; }
  button.secondary { background: transparent; color: inherit; }
  button:disabled { opacity: 0.5; cursor: not-allowed; }
  pre { background: #0001; padding: 12px; border-radius: 8px; overflow-x: auto; white-space: pre-wrap; word-break: break-word; }
  .status { font-weight: 600; }
  .status-completed { color: #16a34a; }
  .status-approval_required { color: #d97706; }
  .status-error { color: #dc2626; }
  small { opacity: 0.7; }
</style>
</head>
<body>
  <h1>ToolGap AI</h1>
  <p><small>Local-first agent that detects missing tools, generates and validates them, and asks for your approval before using them.</small></p>

  <div class="card">
    <label for="request"><strong>Ask the agent something</strong></label>
    <input id="request" type="text" value="How many days are between 2026-01-01 and 2026-01-17?" />
    <div>
      <button onclick="submitAsk()">Submit request</button>
      <button class="secondary" onclick="approveLatest()">Approve latest proposal</button>
      <button class="secondary" onclick="retryLatest()">Retry original request</button>
      <button class="secondary" onclick="refreshTools()">Refresh tools</button>
    </div>
  </div>

  <div class="card">
    <strong>Response</strong>
    <pre id="response">(nothing yet)</pre>
  </div>

  <div class="card">
    <strong>Registered tools</strong>
    <pre id="tools">(loading...)</pre>
  </div>

<script>
let lastProposalId = null;

function render(el, obj) {
  document.getElementById(el).textContent = JSON.stringify(obj, null, 2);
}

async function submitAsk() {
  const request = document.getElementById('request').value;
  const res = await fetch('/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ request })
  });
  const data = await res.json();
  if (data.proposal_id) lastProposalId = data.proposal_id;
  render('response', data);
  refreshTools();
}

async function approveLatest() {
  if (!lastProposalId) { alert('Submit a request that needs a new tool first.'); return; }
  const res = await fetch(`/proposals/${lastProposalId}/approve`, { method: 'POST' });
  const data = await res.json();
  render('response', data);
  refreshTools();
}

async function retryLatest() {
  if (!lastProposalId) { alert('Submit a request that needs a new tool first.'); return; }
  const res = await fetch(`/proposals/${lastProposalId}/retry`, { method: 'POST' });
  const data = await res.json();
  render('response', data);
}

async function refreshTools() {
  const res = await fetch('/tools');
  const data = await res.json();
  render('tools', data);
}

refreshTools();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _INDEX_HTML
