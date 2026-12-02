"""Motor de cálculo científico seguro.

Evalúa expresiones matemáticas recorriendo el AST de Python con una lista
blanca de nodos, operadores, funciones y constantes. Nunca usa eval().
"""

from __future__ import annotations

import ast
import math
import operator
import re
from dataclasses import dataclass
from typing import Callable, Literal

AngleMode = Literal["deg", "rad"]

MAX_EXPRESSION_LENGTH = 500
MAX_EXPONENT = 10_000
MAX_FACTORIAL = 170  # 171! desborda float


class CalculationError(ValueError):
    """Error de cálculo con mensaje apto para el usuario."""


@dataclass(frozen=True)
class FunctionInfo:
    name: str
    description: str
    arity: int = 1


# --------------------------------------------------------------------------- #
# Funciones disponibles
# --------------------------------------------------------------------------- #

def _factorial(x: float) -> float:
    if x < 0 or x != int(x):
        raise CalculationError("El factorial solo acepta enteros no negativos")
    if x > MAX_FACTORIAL:
        raise CalculationError(f"Factorial demasiado grande (máximo {MAX_FACTORIAL})")
    return float(math.factorial(int(x)))


def _log(x: float, base: float | None = None) -> float:
    if x <= 0:
        raise CalculationError("El logaritmo solo está definido para x > 0")
    if base is None:
        return math.log10(x)
    if base <= 0 or base == 1:
        raise CalculationError("Base de logaritmo inválida")
    return math.log(x, base)


def _ln(x: float) -> float:
    if x <= 0:
        raise CalculationError("ln solo está definido para x > 0")
    return math.log(x)


def _sqrt(x: float) -> float:
    if x < 0:
        raise CalculationError("Raíz cuadrada de número negativo")
    return math.sqrt(x)


def _cbrt(x: float) -> float:
    return math.copysign(abs(x) ** (1 / 3), x)


def _nroot(x: float, n: float) -> float:
    if n == 0:
        raise CalculationError("El índice de la raíz no puede ser 0")
    if x < 0:
        if n == int(n) and int(n) % 2 == 1:
            return -((-x) ** (1 / n))
        raise CalculationError("Raíz par de número negativo")
    return x ** (1 / n)


def _ncr(n: float, k: float) -> float:
    if n != int(n) or k != int(k) or n < 0 or k < 0:
        raise CalculationError("nCr requiere enteros no negativos")
    return float(math.comb(int(n), int(k)))


def _npr(n: float, k: float) -> float:
    if n != int(n) or k != int(k) or n < 0 or k < 0:
        raise CalculationError("nPr requiere enteros no negativos")
    return float(math.perm(int(n), int(k)))


FUNCTION_INFO: list[FunctionInfo] = [
    FunctionInfo("sin", "Seno"),
    FunctionInfo("cos", "Coseno"),
    FunctionInfo("tan", "Tangente"),
    FunctionInfo("asin", "Arcoseno"),
    FunctionInfo("acos", "Arcocoseno"),
    FunctionInfo("atan", "Arcotangente"),
    FunctionInfo("sinh", "Seno hiperbólico"),
    FunctionInfo("cosh", "Coseno hiperbólico"),
    FunctionInfo("tanh", "Tangente hiperbólica"),
    FunctionInfo("sqrt", "Raíz cuadrada"),
    FunctionInfo("cbrt", "Raíz cúbica"),
    FunctionInfo("root", "Raíz n-ésima: root(x, n)", 2),
    FunctionInfo("log", "Logaritmo base 10, o log(x, base)", 2),
    FunctionInfo("ln", "Logaritmo natural"),
    FunctionInfo("exp", "e elevado a x"),
    FunctionInfo("abs", "Valor absoluto"),
    FunctionInfo("fact", "Factorial"),
    FunctionInfo("ncr", "Combinaciones: ncr(n, k)", 2),
    FunctionInfo("npr", "Permutaciones: npr(n, k)", 2),
    FunctionInfo("floor", "Redondeo hacia abajo"),
    FunctionInfo("ceil", "Redondeo hacia arriba"),
    FunctionInfo("round", "Redondeo: round(x, decimales)", 2),
]

FUNCTION_NAMES = frozenset(f.name for f in FUNCTION_INFO)

CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
    "phi": (1 + math.sqrt(5)) / 2,
}

_BIN_OPS: dict[type, Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.FloorDiv: operator.floordiv,
}

_UNARY_OPS: dict[type, Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _build_functions(angle_mode: AngleMode) -> dict[str, Callable[..., float]]:
    to_rad = math.radians if angle_mode == "deg" else (lambda x: x)
    from_rad = math.degrees if angle_mode == "deg" else (lambda x: x)

    def _tan(x: float) -> float:
        r = to_rad(x)
        if abs(math.cos(r)) < 1e-15:
            raise CalculationError("Tangente indefinida para este ángulo")
        return math.tan(r)

    def _clean_trig(value: float) -> float:
        # Evita resultados como sin(180°) = 1.2246e-16
        return 0.0 if abs(value) < 1e-12 else value

    def _asin(x: float) -> float:
        if not -1 <= x <= 1:
            raise CalculationError("asin solo acepta valores entre -1 y 1")
        return from_rad(math.asin(x))

    def _acos(x: float) -> float:
        if not -1 <= x <= 1:
            raise CalculationError("acos solo acepta valores entre -1 y 1")
        return from_rad(math.acos(x))

    return {
        "sin": lambda x: _clean_trig(math.sin(to_rad(x))),
        "cos": lambda x: _clean_trig(math.cos(to_rad(x))),
        "tan": lambda x: _clean_trig(_tan(x)),
        "asin": _asin,
        "acos": _acos,
        "atan": lambda x: from_rad(math.atan(x)),
        "sinh": math.sinh,
        "cosh": math.cosh,
        "tanh": math.tanh,
        "sqrt": _sqrt,
        "cbrt": _cbrt,
        "root": _nroot,
        "log": _log,
        "ln": _ln,
        "exp": math.exp,
        "abs": abs,
        "fact": _factorial,
        "ncr": _ncr,
        "npr": _npr,
        "floor": lambda x: float(math.floor(x)),
        "ceil": lambda x: float(math.ceil(x)),
        "round": lambda x, d=0: float(round(x, int(d))),
    }


# --------------------------------------------------------------------------- #
# Normalización de la entrada
# --------------------------------------------------------------------------- #

_REPLACEMENTS = {
    "×": "*",
    "÷": "/",
    "−": "-",
    "^": "**",
    "π": "pi",
    "√": "sqrt",
    "∛": "cbrt",
}

_FACTORIAL_RE = re.compile(r"(\d+(?:\.\d+)?|\))!")


def _expand_factorials(expr: str) -> str:
    """Convierte la notación postfija `n!` / `(...)!` en `fact(...)`."""
    while "!" in expr:
        match = _FACTORIAL_RE.search(expr)
        if not match:
            raise CalculationError("Uso inválido de '!'")
        end = match.end() - 1  # posición del '!'
        token = match.group(1)
        if token == ")":
            depth, start = 0, end - 1
            while start >= 0:
                if expr[start] == ")":
                    depth += 1
                elif expr[start] == "(":
                    depth -= 1
                    if depth == 0:
                        break
                start -= 1
            if start < 0:
                raise CalculationError("Paréntesis desbalanceados")
            # Incluye el nombre de la función si el paréntesis le pertenece
            while start > 0 and (expr[start - 1].isalnum() or expr[start - 1] == "_"):
                start -= 1
        else:
            start = match.start()
        expr = f"{expr[:start]}fact({expr[start:end]}){expr[end + 1:]}"
    return expr


_TOKEN_RE = re.compile(
    r"\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?|[A-Za-z_]\w*|\*\*|\S"
)


def _insert_implicit_multiplication(expr: str) -> str:
    """Permite escribir `2pi`, `3(4+1)`, `(1+2)(3)` o `2sin(30)`."""
    tokens = _TOKEN_RE.findall(expr)
    out: list[str] = []
    for tok in tokens:
        if out:
            prev = out[-1]
            prev_is_value = prev[0].isdigit() or prev[0] == "." or prev == ")" or (
                (prev[0].isalpha() or prev[0] == "_") and prev not in FUNCTION_NAMES
            )
            cur_starts_value = tok[0].isdigit() or tok[0] == "." or tok == "(" or (
                tok[0].isalpha() or tok[0] == "_"
            )
            if prev_is_value and cur_starts_value:
                out.append("*")
        out.append(tok)
    return "".join(out)


def normalize(expression: str) -> str:
    expr = expression.strip()
    for src, dst in _REPLACEMENTS.items():
        expr = expr.replace(src, dst)
    expr = _expand_factorials(expr)
    return _insert_implicit_multiplication(expr)


# --------------------------------------------------------------------------- #
# Evaluador
# --------------------------------------------------------------------------- #

class _Evaluator:
    def __init__(self, angle_mode: AngleMode, variables: dict[str, float]):
        self.functions = _build_functions(angle_mode)
        self.names = {**CONSTANTS, **variables}

    def visit(self, node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return self.visit(node.body)

        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise CalculationError("Solo se permiten números")
            return float(node.value)

        if isinstance(node, ast.Name):
            if node.id in self.names:
                return self.names[node.id]
            if node.id in self.functions:
                raise CalculationError(f"Falta '(' después de {node.id}")
            raise CalculationError(f"Identificador desconocido: {node.id}")

        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](self.visit(node.operand))

        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left = self.visit(node.left)
            right = self.visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
                raise CalculationError("Exponente demasiado grande")
            if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
                raise CalculationError("División entre cero")
            result = _BIN_OPS[type(node.op)](left, right)
            if isinstance(result, complex):
                raise CalculationError("El resultado no es un número real")
            return result

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            name = node.func.id
            if name not in self.functions:
                raise CalculationError(f"Función desconocida: {name}")
            if node.keywords:
                raise CalculationError("No se permiten argumentos con nombre")
            args = [self.visit(a) for a in node.args]
            try:
                return self.functions[name](*args)
            except TypeError:
                raise CalculationError(f"Número de argumentos inválido para {name}") from None

        raise CalculationError("Expresión no soportada")


def evaluate(
    expression: str,
    angle_mode: AngleMode = "deg",
    variables: dict[str, float] | None = None,
) -> float:
    """Evalúa una expresión y devuelve un float finito."""
    if not expression or not expression.strip():
        raise CalculationError("La expresión está vacía")
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise CalculationError(f"Expresión demasiado larga (máx. {MAX_EXPRESSION_LENGTH})")

    expr = normalize(expression)
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        raise CalculationError("Sintaxis inválida") from None

    try:
        result = _Evaluator(angle_mode, variables or {}).visit(tree)
    except CalculationError:
        raise
    except ZeroDivisionError:
        raise CalculationError("División entre cero") from None
    except OverflowError:
        raise CalculationError("Desbordamiento: el resultado es demasiado grande") from None
    except (ValueError, ArithmeticError) as exc:
        raise CalculationError(f"Error matemático: {exc}") from None
    except RecursionError:
        raise CalculationError("Expresión demasiado anidada") from None

    if math.isnan(result) or math.isinf(result):
        raise CalculationError("Resultado no definido")
    return float(result)


def format_result(value: float, precision: int = 12) -> str:
    """Formatea el resultado de forma legible (notación científica si conviene)."""
    if value == 0:
        return "0"
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.{precision}g}".replace("e+", "e")
