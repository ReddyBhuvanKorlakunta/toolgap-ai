# Architecture

## Overview

ToolGap AI is organized as a small pipeline of single-responsibility components,
wired together by `core.service.ToolgapService`. The same service instance backs
both the CLI (`cli.py`) and the API (`api/app.py`), and both share the same
on-disk SQLite database and generated-tools directory (`.toolgap/` by default), so
state created via one interface is visible from the other.

```text
request
  │
  ▼
Planner ──(known tool)──► Registry ──► Tool.run() ──► ToolResult
  │
  └─(capability gap)
       │
       ▼
   Recipe catalog (deterministic code generation)
       │
       ▼
   SecurityScanner (AST allow-list)
       │
       ▼
   TestRunner (subprocess-isolated generated tests)
       │
       ▼
   ToolProposal ──► Store (SQLite)
       │
       ▼
   [ human approval ]
       │
       ▼
   Registry.register() ──► .toolgap/tools/<name>.py
       │
       ▼
   retry ──► Tool.run() ──► ToolResult
```

## Components

**`core.planner.Planner`** — deterministic, regex/keyword-based intent matching.
Given a request and the current registry, it either returns a `Plan` (a known
tool name + extracted arguments) or a `CapabilityGap` (an unregistered capability
+ extracted arguments). This is the seam where a real LLM-based planner could
replace pattern matching without changing anything downstream.

**`core.recipes`** — a small catalog of deterministic "code generation" recipes
(`date_difference`, `text_stats`). Each recipe carries the tool's name,
description, JSON-like input schema, output description, a full Python
implementation, and a matching generated test file. This stands in for an LLM
code-generation call, which keeps the whole lifecycle runnable and testable
offline with no external accounts. `llm.ollama.OllamaProvider` is the documented
seam for swapping in real generation later.

**`security.scanner.SecurityScanner`** — walks the generated code's AST and
flags any import outside a small allow-list (`datetime`, `math`, `re`, `json`,
etc.), any call to a disallowed builtin (`eval`, `exec`, `open`, `__import__`,
...), any disallowed module (`os`, `sys`, `subprocess`, `socket`, ...), dunder
attribute access, and `with` statements. See `docs/SECURITY.md` for the full
threat model.

**`core.runner.TestRunner`** — writes the generated code and generated tests to
a temp directory and executes them in a fresh subprocess, capturing `PASS
test_name` / `FAIL test_name: reason` lines. Running in a subprocess (rather
than `exec`-ing in-process) keeps a crashing or hanging generated test from
affecting the service process; a timeout further bounds worst-case behavior.

**`persistence.store.Store`** — a thin SQLite layer with two tables:
`proposals` (the full proposal record, including code/tests/findings/status)
and `audit_events` (an append-only log of `proposal_created`,
`proposal_approved`, and `request_retried` events).

**`core.registry.ToolRegistry`** — an in-memory map of tool name to `Tool`
(schema + callable). Builtin tools (`calculator`, `json_formatter`) are
registered at service construction; generated tools are registered dynamically
after approval, and reloaded from `.toolgap/tools/` on service startup by
replaying approved proposals from the store.

**`core.tool.Tool`** — validates a dict of arguments against a tool's declared
input schema (field name → type name) before calling the underlying function.

**`core.service.ToolgapService`** — orchestrates `ask` (plan → execute or
propose), `approve` (safety checks → re-test → write module → dynamic import →
register → persist), and `retry` (re-execute the now-registered tool using the
arguments captured at proposal time).

## Data flow example

1. `ask("How many days are between 2026-01-01 and 2026-01-17?")` — the planner
   finds two ISO dates and maps them to the `date_difference` capability, which
   is not yet registered, so it becomes a `CapabilityGap`.
2. The `date_difference` recipe is scanned (no findings) and its tests run in a
   subprocess (`PASS test_date_difference`, `PASS test_date_difference_is_absolute`).
3. A `ToolProposal` is persisted and a `proposal_created` audit event is logged.
   The caller gets `status="approval_required"` plus the `proposal_id`.
4. `approve(proposal_id)` re-validates (pending, no findings, tests still pass),
   writes `date_difference.py` into `.toolgap/tools/`, dynamically imports it,
   and registers a `Tool` in the registry with `source="generated"`.
5. `retry(proposal_id)` re-executes the original arguments against the
   now-registered tool and returns `status="completed", data=16`.

## Why deterministic instead of a live LLM call by default

Both the planner and the code-generation recipes are deterministic. This keeps
the entire lifecycle (including the "how many days" example) reproducible in
CI and in `pytest`, and means the project runs fully offline with zero external
accounts. `llm/base.py` and `llm/ollama.py` define the provider interface and a
local (Ollama) implementation for anyone who wants to extend the planner/recipes
to generate genuinely novel tools instead of selecting from the fixed catalog.
