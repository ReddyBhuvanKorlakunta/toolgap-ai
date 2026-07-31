"""Executes generated tool code and its generated tests in an isolated subprocess."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

_RUNNER_SCRIPT = '''
import sys
import traceback

namespace = {}
with open("tool_module.py") as f:
    code_source = f.read()
with open("tool_tests.py") as f:
    tests_source = f.read()

exec(compile(code_source, "tool_module.py", "exec"), namespace)
exec(compile(tests_source, "tool_tests.py", "exec"), namespace)

test_names = [name for name in namespace if name.startswith("test_") and callable(namespace[name])]
test_names.sort()

for name in test_names:
    try:
        namespace[name]()
        print(f"PASS {name}")
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL {name}: {exc}")
'''


class TestRunner:
    """Runs generated `code` + `tests_code` in a fresh subprocess and reports results."""

    def run_tests(self, code: str, tests_code: str, timeout: float = 10.0) -> list[str]:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            (tmp_path / "tool_module.py").write_text(code)
            (tmp_path / "tool_tests.py").write_text(tests_code)
            (tmp_path / "run_tests.py").write_text(_RUNNER_SCRIPT)

            try:
                completed = subprocess.run(
                    [sys.executable, "run_tests.py"],
                    cwd=tmpdir,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                return ["FAIL test_execution: timed out"]

            lines = [line for line in completed.stdout.splitlines() if line.startswith(("PASS", "FAIL"))]
            if completed.returncode != 0 and not lines:
                stderr = completed.stderr.strip().splitlines()
                reason = stderr[-1] if stderr else "unknown error"
                return [f"FAIL test_execution: {reason}"]
            return lines
