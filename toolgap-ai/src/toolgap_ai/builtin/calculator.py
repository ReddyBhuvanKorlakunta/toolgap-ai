"""A safe arithmetic calculator that never calls eval()/exec().

Expressions are parsed into an AST and walked manually, permitting only
numeric literals and a fixed set of arithmetic operators.
"""

from __future__ import annotations

import ast
import operator

Number = int | float

_BIN_OPS: dict[type, object] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.FloorDiv: operator.floordiv,
}

_UNARY_OPS: dict[type, object] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


class CalculatorError(ValueError):
    """Raised when an expression contains anything outside safe arithmetic."""


def _eval_node(node: ast.AST) -> Number:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise CalculatorError(f"Unsupported constant: {node.value!r}")
    if isinstance(node, ast.BinOp):
        op_func = _BIN_OPS.get(type(node.op))
        if op_func is None:
            raise CalculatorError(f"Unsupported operator: {type(node.op).__name__}")
        return op_func(_eval_node(node.left), _eval_node(node.right))  # type: ignore[operator]
    if isinstance(node, ast.UnaryOp):
        op_func = _UNARY_OPS.get(type(node.op))
        if op_func is None:
            raise CalculatorError(f"Unsupported unary operator: {type(node.op).__name__}")
        return op_func(_eval_node(node.operand))  # type: ignore[operator]
    raise CalculatorError(f"Unsupported expression element: {type(node).__name__}")


def calculator(expression: str) -> Number:
    """Safely evaluate a basic arithmetic expression and return the numeric result."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise CalculatorError(f"Could not parse expression: {exc}") from exc

    result = _eval_node(tree)
    if isinstance(result, float) and result.is_integer():
        return int(result)
    return result
