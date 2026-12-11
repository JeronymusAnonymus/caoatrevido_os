"""Safe arithmetic expression evaluation for the desktop calculator."""

import ast
import math
from typing import Callable, Dict, Union


Number = Union[int, float]


def _safe_power(left: Number, right: Number) -> Number:
    if abs(right) > 100:
        raise ValueError("Expoente demasiado grande.")
    result = left ** right
    if isinstance(result, complex):
        raise ValueError("O resultado não pode ser complexo.")
    return result


def _safe_round(value: Number, digits: int = 0) -> Number:
    if abs(digits) > 100:
        raise ValueError("Precisão de arredondamento demasiado grande.")
    return round(value, digits)


_FUNCTIONS: Dict[str, Callable[..., object]] = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "log": math.log10,
    "ln": math.log,
    "sqrt": math.sqrt,
    "pow": _safe_power,
    "abs": abs,
    "round": _safe_round,
    "exp": math.exp,
    "deg": math.degrees,
    "rad": math.radians,
}


def _add(left: Number, right: Number) -> Number:
    return left + right


def _subtract(left: Number, right: Number) -> Number:
    return left - right


def _multiply(left: Number, right: Number) -> Number:
    return left * right


def _divide(left: Number, right: Number) -> Number:
    return left / right


def _floor_divide(left: Number, right: Number) -> Number:
    return left // right


def _modulo(left: Number, right: Number) -> Number:
    return left % right


_BINARY_OPERATORS: Dict[type, Callable[[Number, Number], Number]] = {
    ast.Add: _add,
    ast.Sub: _subtract,
    ast.Mult: _multiply,
    ast.Div: _divide,
    ast.FloorDiv: _floor_divide,
    ast.Mod: _modulo,
    ast.Pow: _safe_power,
}


def evaluate_expression(expression: str) -> Number:
    if not expression.strip() or len(expression) > 256:
        raise ValueError("Expressão vazia ou demasiado longa.")
    try:
        parsed = ast.parse(expression.replace("^", "**"), mode="eval")
    except SyntaxError as error:
        raise ValueError("Expressão inválida.") from error
    if sum(1 for _ in ast.walk(parsed)) > 80:
        raise ValueError("Expressão demasiado complexa.")
    try:
        return _checked_number(_evaluate_node(parsed.body))
    except ArithmeticError as error:
        raise ValueError("Operação aritmética inválida.") from error


def _evaluate_node(node: ast.AST) -> Number:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Só são permitidos números.")
        return _checked_number(node.value)

    if isinstance(node, ast.Name):
        if node.id == "pi":
            return math.pi
        if node.id == "e":
            return math.e
        raise ValueError("Constante desconhecida.")

    if isinstance(node, ast.BinOp):
        operation = _BINARY_OPERATORS.get(type(node.op))
        if operation is None:
            raise ValueError("Operador não permitido.")
        return _checked_number(
            operation(_evaluate_node(node.left), _evaluate_node(node.right))
        )

    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _evaluate_node(node.operand)
        return _checked_number(value if isinstance(node.op, ast.UAdd) else -value)

    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        function = _FUNCTIONS.get(node.func.id)
        if function is None or node.keywords:
            raise ValueError("Função não permitida.")
        arguments = [_evaluate_node(argument) for argument in node.args]
        return _checked_number(function(*arguments))

    raise ValueError("Expressão contém operações não permitidas.")


def _checked_number(value: object) -> Number:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Resultado não numérico.")
    if isinstance(value, int) and value.bit_length() > 4096:
        raise ValueError("Resultado demasiado grande.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Resultado não finito.")
    return value
