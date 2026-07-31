# ToolGap AI

**A local-first agent that notices when it's missing a tool, writes one, tests it, scans it for unsafe code, and asks a human to approve it before ever using it.**

No cloud APIs, no external accounts, no API keys. Everything — planning, code generation, security scanning, test execution, persistence, and the web UI — runs on your machine.

```text
User: How many days are between 2026-01-01 and 2026-01-17?
```

The agent doesn't have a `date_difference` tool yet, so it:

1. Detects the missing capability.
2. Creates a typed `date_difference` tool proposal (name, description, JSON input schema).
3. Generates the Python implementation.
4. Generates automated tests for it.
5. Runs an AST-based static security scan on the generated code.
6. Runs the generated tests in an isolated subprocess.
7. Stops and waits for a human to approve it.
8. On approval, dynamically registers the tool.
9. Retries the original request.
10. Returns `16`.

---

## Table of contents

- [Why this exists](#why-this-exists)
- [Quick start](#quick-start)
- [Using the CLI](#using-the-cli)
- [Using the API + browser UI](#using-the-api--browser-ui)
- [Running with Docker](#running-with-docker)
- [Configuration](#configuration)
- [Project structure](#project-structure)
- [How it works](#how-it-works)
- [Security model](#security-model)
- [Testing & CI](#testing--ci)
- [Roadmap](#roadmap)
- [License](#license)

---

## Why this exists

Most "LLM tool calling" demos assume the tool already exists. ToolGap AI is built
around the more interesting failure mode: **what happens when it doesn't?** Instead
of just failing, the agent treats a missing capability as a first-class event with
its own lifecycle — generate, scan, test, approve, register, retry — with a human
in the loop before any generated code becomes reachable at runtime.

The planner and code generator are deterministic by design (see
[How it works](#how-it-works)), which means the entire lifecycle above is
reproducible offline, in CI, and in `pytest`, with zero API keys or network calls.
`src/toolgap_ai/llm/` documents the seam for plugging in a real local model
(Ollama) later.

## Quick start

Requires Python 3.10+ (3.11+ recommended).

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"

pytest              # 6 passed
toolgap demo        # runs the full lifecycle end to end and prints each stage
```

## Using the CLI

```bash
toolgap tools                    # list every registered tool (builtin + approved generated)
toolgap ask "<request>"          # ask the agent to do something
toolgap proposals                 # inspect every proposal ever generated, with full detail
toolgap approve <proposal-id>     # approve a pending proposal, registering it as a live tool
toolgap retry <proposal-id>       # re-run the request that originally created a proposal
toolgap demo                      # run the whole missing-capability lifecycle end to end
```

### Example: a tool that already exists

```bash
$ toolgap ask "Calculate 12 * (8 + 2)"
{
  "status": "completed",
  "message": "Executed calculator successfully.",
  "data": 120,
  "tool_name": "calculator"
}
```

The calculator never calls Python's `eval()` — it parses the expression with `ast`
and evaluates a restricted node set by hand.

### Example: a missing capability

```bash
$ toolgap ask "How many days are between 2026-01-01 and 2026-01-17?"
{
  "status": "approval_required",
  "message": "Missing capability detected. Proposal created for date_difference.",
  "proposal_id": "…",
  "tool_name": "date_difference"
}

$ toolgap proposals
# shows the generated implementation, generated tests, security findings (empty),
# and test output: PASS test_date_difference / PASS test_date_difference_is_absolute

$ toolgap approve <proposal-id>
$ toolgap retry <proposal-id>
{
  "status": "completed",
  "message": "Executed date_difference successfully.",
  "data": 16,
  "tool_name": "date_difference"
}
```

## Using the API + browser UI

```bash
uvicorn toolgap_ai.api.app:app --reload
# or: make run
```

Open **http://127.0.0.1:8000** for a small browser UI (submit a request, approve
the latest proposal, retry, and inspect registered tools). OpenAPI docs are at
`/docs` (Swagger) and `/redoc` (ReDoc).

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/tools` | List registered tools |
| GET | `/proposals` | List every generated proposal |
| GET | `/audit` | List the audit trail |
| POST | `/ask` | Submit a natural-language request |
| POST | `/proposals/{id}/approve` | Approve a pending proposal |
| POST | `/proposals/{id}/retry` | Retry the request behind a proposal |

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"request": "How many days are between 2026-01-01 and 2026-01-17?"}'

curl http://127.0.0.1:8000/health
# {"status": "ok"}
```

The CLI and the API share the same on-disk SQLite database and generated-tools
directory (`.toolgap/` by default), so a proposal created via one is visible and
approvable from the other.

## Running with Docker

```bash
docker compose up --build
```

Open `http://127.0.0.1:8000`. Stop with `docker compose down`. The SQLite database
and generated tool modules live in a named volume (`toolgap-data`), so approved
tools survive container restarts.

## Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Default | Purpose |
|---|---|---|
| `TOOLGAP_PROVIDER` | `deterministic` | `deterministic` (default, no model) or `ollama` |
| `TOOLGAP_OLLAMA_MODEL` | `llama3.2:3b` | Model name, if using Ollama |
| `TOOLGAP_OLLAMA_URL` | `http://127.0.0.1:11434` | Local Ollama server URL |
| `TOOLGAP_DATA_DIR` | `.toolgap` | Where the SQLite DB + generated tools live |

Ollama is entirely optional and entirely local — see `docs/BUILD_FROM_SCRATCH.md`
Step 14. Nothing in this project requires an external account or a cloud API key.

## Project structure

```text
toolgap-ai/
├── .github/workflows/ci.yml       Lint + test on every push/PR
├── docs/
│   ├── ARCHITECTURE.md            Component-by-component design notes
│   ├── BUILD_FROM_SCRATCH.md      Full phased walkthrough
│   └── SECURITY.md                Threat model and scanner details
├── examples/requests.md           Sample requests to try
├── src/toolgap_ai/
│   ├── api/app.py                 FastAPI JSON API + browser demo UI
│   ├── builtin/                   calculator.py, json_formatter.py
│   ├── core/                      planner, recipes, registry, runner, service, tool
│   ├── llm/                       base.py (provider interface), ollama.py (local model client)
│   ├── models/domain.py           Pydantic request/response/proposal models
│   ├── persistence/store.py       SQLite proposals + audit trail
│   ├── security/scanner.py        AST-based static scanner
│   ├── cli.py                     Typer CLI
│   └── config.py                  Environment-based settings
├── tests/                         test_api, test_calculator, test_scanner, test_service
├── Dockerfile / docker-compose.yml
├── Makefile / pyproject.toml / LICENSE
```

## How it works

```text
request
  │
  ▼
Planner ──(known tool)──► Registry ──► Tool.run() ──► ToolResult
  │
  └─(capability gap)
       ▼
   Recipe catalog → SecurityScanner → TestRunner (subprocess) → ToolProposal → SQLite
       │
       ▼
   [ human approval ]
       ▼
   Registry.register() ──► .toolgap/tools/<name>.py
       ▼
   retry ──► Tool.run() ──► ToolResult
```

- **Planner** (`core/planner.py`) — deterministic keyword/regex matching from a
  request to either a known tool + arguments, or an unregistered capability.
- **Recipes** (`core/recipes.py`) — a small catalog of deterministic code
  generators (currently `date_difference`, `text_stats`), standing in for an LLM
  code-generation call so the whole lifecycle is reproducible offline.
- **Scanner** (`security/scanner.py`) — walks the generated code's AST, rejecting
  disallowed imports, dangerous builtin calls, dunder attribute access, and
  file/resource access before anything executes.
- **Runner** (`core/runner.py`) — executes the generated tests in a fresh,
  isolated subprocess with a timeout.
- **Service** (`core/service.py`) — orchestrates ask → propose → approve → retry,
  persists proposals and audit events, and dynamically imports approved tools.

Full details in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Security model

Three independent controls sit between "code was generated" and "code runs":
a static AST allow-list scan, isolated subprocess test execution, and a
mandatory human approval step that re-validates everything at approval time.
See [`docs/SECURITY.md`](docs/SECURITY.md) for the full threat model, exactly
what the scanner blocks, and its documented limitations (this is a portfolio-
grade trust boundary, not a production sandbox).

## Testing & CI

```bash
pytest                      # 6 passed
pytest --cov=toolgap_ai     # with coverage
ruff check .                # lint
mypy src                    # type check
```

`.github/workflows/ci.yml` runs lint + tests on Python 3.11 and 3.12 for every
push and pull request.

## Roadmap

- Wire `llm/ollama.py` into the planner/recipes so novel tools can be generated
  by a real local model instead of selected from the fixed recipe catalog.
- Sandbox *approved* tool execution (not just generated-test execution) in an
  isolated subprocess or container with resource limits.
- Add authentication to the API for anything beyond local, single-user use.

## License

MIT — see [`LICENSE`](LICENSE).
