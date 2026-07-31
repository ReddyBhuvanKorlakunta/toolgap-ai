"""AST-based static security scanner for dynamically generated tool code.

This is a trust-boundary control, not a sandbox: it statically rejects code
that imports disallowed modules or calls dangerous builtins before that code
is ever executed. See docs/SECURITY.md for the full threat model and the
scanner's known limitations.
"""

from __future__ import annotations

import ast

ALLOWED_IMPORTS: frozenset[str] = frozenset(
    {
        "datetime",
        "math",
        "re",
        "json",
        "collections",
        "statistics",
        "itertools",
        "string",
        "textwrap",
        "decimal",
        "fractions",
    }
)

DISALLOWED_CALLS: frozenset[str] = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "open",
        "input",
        "__import__",
        "globals",
        "locals",
        "vars",
        "getattr",
        "setattr",
        "delattr",
        "exit",
        "quit",
    }
)

DISALLOWED_MODULES: frozenset[str] = frozenset(
    {
        "os",
        "sys",
        "subprocess",
        "socket",
        "shutil",
        "pathlib",
        "importlib",
        "ctypes",
        "pickle",
        "marshal",
        "multiprocessing",
        "threading",
        "requests",
        "http",
        "urllib",
        "ftplib",
        "telnetlib",
        "sqlite3",
    }
)


class SecurityScanner:
    """Walks a generated tool's AST and flags anything outside the safe subset."""

    def scan(self, source: str) -> list[str]:
        findings: list[str] = []
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            return [f"Syntax error: {exc}"]

        for node in ast.walk(tree):
            findings.extend(self._check_node(node))
        return findings

    def _check_node(self, node: ast.AST) -> list[str]:
        findings: list[str] = []

        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                findings.extend(self._check_module(root))

        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            findings.extend(self._check_module(root))

        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in DISALLOWED_CALLS:
                findings.append(f"Disallowed call to '{func.id}()'")
            if isinstance(func, ast.Attribute) and func.attr in DISALLOWED_CALLS:
                findings.append(f"Disallowed call to '.{func.attr}()'")

        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__") and node.attr not in {
                "__init__",
                "__repr__",
                "__str__",
                "__eq__",
                "__len__",
            }:
                findings.append(f"Disallowed dunder attribute access '.{node.attr}'")

        elif isinstance(node, (ast.With, ast.AsyncWith)):
            findings.append("Disallowed 'with' statement (file/resource access is not permitted)")

        return findings

    def _check_module(self, root: str) -> list[str]:
        if root in DISALLOWED_MODULES:
            return [f"Disallowed import of module '{root}'"]
        if root and root not in ALLOWED_IMPORTS:
            return [f"Import of module '{root}' is not in the allowed list"]
        return []
