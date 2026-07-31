# Build From Scratch — ToolGap AI

This is the phased walkthrough for the project. It doubles as a learning path (each
phase maps to one architectural concern) and as an operational runbook (each phase
ends in something you can run and verify).

The project in this repository has already been built and its test suite verified
(`6 passed`). Everything below works with local tools only — no external accounts,
API keys, or cloud services are required at any step.

## Project idea

ToolGap AI is a local-first LLM agent that recognizes when it does not have the
right tool to complete a request.

```text
User: How many days are between 2026-01-01 and 2026-01-17?
```

Initially, the agent has no `date_difference` tool. It then:

1. Detects the missing capability.
2. Creates a typed `date_difference` tool proposal.
3. Generates the Python implementation.
4. Generates automated tests.
5. Runs an AST-based security scan.
6. Runs the generated tests.
7. Waits for human approval.
8. Registers the approved tool dynamically.
9. Retries the original request.
10. Returns `16`.

## Project structure

```text
toolgap-ai/
├── .github/workflows/ci.yml
├── docs/{ARCHITECTURE,BUILD_FROM_SCRATCH,SECURITY}.md
├── examples/requests.md
├── src/toolgap_ai/
│   ├── api/app.py                 FastAPI JSON API + browser demo UI
│   ├── builtin/{calculator,json_formatter}.py
│   ├── core/{planner,recipes,registry,runner,service,tool}.py
│   ├── llm/{base,ollama}.py       optional local-model seam, unused by default
│   ├── models/domain.py           Pydantic request/response/proposal models
│   ├── persistence/store.py       SQLite proposals + audit trail
│   ├── security/scanner.py        AST-based static scanner
│   ├── cli.py                     Typer CLI
│   └── config.py
├── tests/{test_api,test_calculator,test_scanner,test_service}.py
├── Dockerfile / docker-compose.yml
├── Makefile / pyproject.toml / LICENSE / README.md
```

## Step 1: Check Python

The project targets Python 3.11+, and is also verified to run on 3.10+.

```bash
python3 --version
```

## Step 2: Create the virtual environment

```bash
cd toolgap-ai
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

## Step 3: Install the project

```bash
pip install -e ".[dev]"
```

This installs FastAPI, Uvicorn, Pydantic, Typer, Rich, HTTPX, Pytest, pytest-cov, Ruff, and MyPy.

Confirm the package:

```bash
python -c "import toolgap_ai; print(toolgap_ai.__version__)"
# 0.1.0
```

## Step 4: Run the automated tests

```bash
pytest
# 6 passed
pytest --cov=toolgap_ai
ruff check .
```

Or via the Makefile:

```bash
make test
make lint
```

## Step 5: View the existing tools

```bash
toolgap tools
```

Initially the registry contains `calculator` and `json_formatter`. Generated tools
are added only after approval.

## Step 6: Use an existing tool

```bash
toolgap ask "Calculate 12 * (8 + 2)"
```

```json
{
  "status": "completed",
  "message": "Executed calculator successfully.",
  "data": 120,
  "tool_name": "calculator"
}
```

The calculator never calls Python's `eval()`. It parses the expression with the
`ast` module and only permits a fixed set of arithmetic operators.

## Step 7: Trigger a missing capability

```bash
toolgap ask "How many days are between 2026-01-01 and 2026-01-17?"
```

```json
{
  "status": "approval_required",
  "message": "Missing capability detected. Proposal created for date_difference.",
  "proposal_id": "generated-uuid",
  "tool_name": "date_difference"
}
```

Copy the `proposal_id`.

## Step 8: Inspect the generated proposal

```bash
toolgap proposals
```

Each proposal records: the original request, tool name and description, the JSON
input schema, the output description, the full generated implementation, the
generated tests, security scan findings, test output, approval status, and a
creation timestamp. You should see:

```text
PASS test_date_difference
PASS test_date_difference_is_absolute
```

## Step 9: Approve the tool

```bash
toolgap approve <proposal-id>
```

The service loads the proposal, confirms it is pending and has no security
findings, re-runs the generated tests, writes the approved tool into
`.toolgap/tools/`, dynamically imports it, registers it in the tool registry,
updates the proposal status, and records an audit event.

## Step 10: Retry the original request

```bash
toolgap retry <proposal-id>
```

```json
{
  "status": "completed",
  "message": "Executed date_difference successfully.",
  "data": 16,
  "tool_name": "date_difference"
}
```

The complete tool-building lifecycle is now working.

## One-command demonstration

```bash
toolgap demo
```

```text
Initial request
    ↓
Missing tool detected
    ↓
Proposal generated
    ↓
Security scan completed
    ↓
Tests completed
    ↓
Tool approved
    ↓
Request retried
    ↓
16 returned
```

## Step 11: Run the FastAPI application

```bash
uvicorn toolgap_ai.api.app:app --reload
# or: make run
```

Open `http://127.0.0.1:8000` for the browser demo UI, `http://127.0.0.1:8000/docs`
for interactive OpenAPI docs, or `http://127.0.0.1:8000/redoc` for ReDoc.

API endpoints:

```text
GET  /health
GET  /tools
GET  /proposals
POST /ask
POST /proposals/{proposal_id}/approve
POST /proposals/{proposal_id}/retry
GET  /audit
```

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"request": "How many days are between 2026-01-01 and 2026-01-17?"}'

curl http://127.0.0.1:8000/health
# {"status": "ok"}
```

## Step 12: Try the second generated tool

```bash
toolgap ask "Count words: Hello world. ToolGap works!"
```

The agent proposes a `text_stats` tool. After approval and retry:

```json
{
  "words": 4,
  "characters": 27,
  "sentences": 2
}
```

## Step 13: Run with Docker

```bash
docker compose up --build
```

Open `http://127.0.0.1:8000`. Stop with `docker compose down`. The SQLite database
and generated tools live in the `toolgap-data` named volume, so state survives
container restarts.

## Step 14 (optional): Add a local model with Ollama

The deterministic planner is the default, which keeps the whole lifecycle testable
offline with no API key. If you want to experiment with a real local model instead:

```bash
brew install ollama
ollama serve
# in another terminal
ollama pull llama3.2:3b
```

```bash
export TOOLGAP_PROVIDER=ollama
export TOOLGAP_OLLAMA_MODEL=llama3.2:3b
export TOOLGAP_OLLAMA_URL=http://127.0.0.1:11434
```

`src/toolgap_ai/llm/base.py` and `src/toolgap_ai/llm/ollama.py` already provide the
provider interface and an Ollama client. Wiring the provider into
`core/planner.py`/`core/recipes.py` so it can generate genuinely novel tools
(instead of picking from the fixed recipe catalog) is the natural next
implementation phase — deterministic mode remains the tested, offline fallback.

## Step 15 (optional): Local version control

No external account is required for this — it's entirely local:

```bash
cd toolgap-ai
git init
git branch -M main
git add .
git commit -m "Build ToolGap AI local tool-building agent"
git status
# nothing to commit, working tree clean
```

If and when you want a remote (e.g. GitHub), that's a separate, optional step you
can take later from your own account — it is not part of building or running this
project.

## Why this project has portfolio value

It touches AI engineering (LLM-style tool calling, structured outputs, agent
planning, human-in-the-loop workflows, local model support, capability discovery),
backend engineering (FastAPI, Pydantic, layered architecture, service/registry
patterns, dynamic module loading), data and persistence (SQLite, proposal
lifecycle, audit events), security (AST scanning, restricted imports/calls,
approval gates, input validation), software quality (unit + end-to-end tests,
coverage, Ruff, MyPy config, CI), and infrastructure (Docker, Compose, volumes,
env-based configuration) — all in one coherent, runnable system.
