# Security Model

## Trust boundary

Generated tool code originates from a fixed, deterministic recipe catalog
(`core/recipes.py`) in this build, not from arbitrary user input or an
unconstrained LLM completion. Even so, the lifecycle is built as though the
generated code *were* untrusted, because that is the realistic threat model
once an LLM-backed generator is wired in (see `docs/ARCHITECTURE.md`): a
prompt-injected or hallucinating model could otherwise produce code that reads
files, makes network calls, or shells out.

Three independent controls sit between "code was generated" and "code runs
against real user input":

1. **Static AST scan** (`security/scanner.py`) — runs before anything is
   executed.
2. **Isolated test execution** (`core/runner.py`) — runs the generated tests
   in a fresh subprocess, not the service's own process.
3. **Human approval** (`core/service.py: approve`) — a person must explicitly
   approve a proposal; approval is refused if the scanner found anything, and
   the tests are re-run at approval time (not trusted from creation time).

## What the AST scanner blocks

`SecurityScanner.scan(source)` parses the source with `ast.parse` and walks
every node, flagging:

- **Imports outside an allow-list.** Only `datetime`, `math`, `re`, `json`,
  `collections`, `statistics`, `itertools`, `string`, `textwrap`, `decimal`,
  and `fractions` are permitted. Anything else — including explicitly
  dangerous modules like `os`, `sys`, `subprocess`, `socket`, `shutil`,
  `pathlib`, `importlib`, `ctypes`, `pickle`, `requests`, `sqlite3` — is
  rejected by name, with a clearer message for the explicitly-dangerous set.
- **Calls to dangerous builtins**: `eval`, `exec`, `compile`, `open`, `input`,
  `__import__`, `globals`, `locals`, `vars`, `getattr`, `setattr`, `delattr`,
  `exit`, `quit` — as both bare names and as attribute calls (e.g.
  `builtins.eval`).
- **Dunder attribute access** other than a small safe set (`__init__`,
  `__repr__`, `__str__`, `__eq__`, `__len__`), which closes off common
  sandbox-escape patterns that pivot through `__class__`, `__globals__`,
  `__subclasses__`, etc.
- **`with` statements**, since the primary legitimate use in this context
  (file access) is exactly what should not be reachable from a generated tool.

A proposal with any findings cannot be approved — `approve()` returns
`status="error"` and does not write, import, or register anything.

## What test execution isolates

`TestRunner.run_tests` writes the tool module and its generated tests to a
throwaway temporary directory and runs them via
`subprocess.run([sys.executable, "run_tests.py"], ...)` with a timeout. This
means a hanging or crashing generated test cannot hang or crash the CLI/API
process, and nothing the test does touches the service's own working
directory or environment beyond what the AST scan already permits.

## Known limitations

This is a portfolio-grade, documented trust boundary — not a production
sandbox. In particular:

- The AST allow-list is a **denylist-flavored allow-list**: it is
  comprehensive for common escape vectors but not exhaustive against a
  determined adversary (e.g. certain pure-Python "no imports needed" CPU/
  memory exhaustion patterns, or exotic bytecode tricks, are not specifically
  countered).
- Approved tool code executes **in-process** inside the CLI/API once loaded
  (via `importlib`), with the same OS-level privileges as the service itself.
  There is no OS-level sandbox (container, seccomp, gVisor, etc.) around
  approved tool execution — the AST scan and human approval step are the
  controls, not process isolation.
- The subprocess isolation described above applies to **test execution
  during the proposal/approval phase**, not to running the approved tool
  afterward.
- There is no rate limiting, authentication, or authorization on the API in
  this build — it is designed for local, single-user use.

A natural hardening path, if this were taken beyond a portfolio project, would
be: run both test execution *and* approved-tool execution inside a proper
sandboxed subprocess or container with resource limits, add authentication to
the API, and replace the allow-list scanner with a combination of allow-listing
plus a real seccomp/gVisor-style runtime boundary.
