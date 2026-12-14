from __future__ import annotations

import ast
from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_UP,
)
from typing import Any

ROUNDING_MODES = {
    "ceil": "向上取整",
    "floor": "向下取整",
    "half_up": "四舍五入",
    "trunc": "截断取整",
}

ROUNDING_OPTIONS = [
    {"value": key, "label": label} for key, label in ROUNDING_MODES.items()
]

# 公式中可用的字段。变量名与后端计算上下文保持一致。
FORMULA_VARIABLES = [
    {"name": "wholesale_price", "label": "批发价"},
    {"name": "market_circulation_price", "label": "流通价"},
    {"name": "spread", "label": "价差（流通-批发）"},
    {"name": "abs_spread", "label": "价差绝对值"},
    {"name": "loss_spread", "label": "倒挂价差"},
    {"name": "premium_spread", "label": "溢价价差"},
    {"name": "loss_points", "label": "亏损积分"},
    {"name": "base_points", "label": "基础积分"},
    {"name": "spread_points", "label": "顺价积分"},
    {"name": "price_class_points", "label": "价类基础分"},
    {"name": "margin_rate", "label": "盈利率"},
    {"name": "consumption_rate", "label": "消耗率"},
    {"name": "is_inversion", "label": "倒挂标志"},
    {"name": "is_flat", "label": "平价标志"},
    {"name": "is_premium", "label": "溢价标志"},
    {"name": "is_manual", "label": "人工赋分标志"},
]

VARIABLE_NAMES = tuple(item["name"] for item in FORMULA_VARIABLES)

FUNCTION_LABELS = [
    {"name": "ceil", "label": "向上取整", "template": "ceil("},
    {"name": "floor", "label": "向下取整", "template": "floor("},
    {"name": "round", "label": "四舍五入", "template": "round("},
    {"name": "trunc", "label": "截断取整", "template": "trunc("},
    {"name": "abs", "label": "绝对值", "template": "abs("},
    {"name": "max", "label": "最大值", "template": "max("},
    {"name": "min", "label": "最小值", "template": "min("},
]

_FIXED_FUNCTION_ARGS = {
    "ceil": 1,
    "floor": 1,
    "round": 1,
    "trunc": 1,
    "abs": 1,
}
_VARIADIC_FUNCTIONS = {"max", "min"}


class FormulaError(Exception):
    """公式语法或计算错误。"""


def _to_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return Decimal(1 if value else 0)
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise FormulaError(f"无法将 {value!r} 转为数值") from exc


def _check_node(node: ast.AST, allowed_vars: set[str]) -> None:
    if isinstance(node, ast.Expression):
        _check_node(node.body, allowed_vars)
        return
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(
            node.value, (int, float)
        ):
            raise FormulaError("公式只支持数字常量")
        return
    if isinstance(node, ast.Name):
        if node.id not in allowed_vars:
            raise FormulaError(f"未知字段：{node.id}")
        return
    if isinstance(node, ast.BinOp):
        if not isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)
        ):
            raise FormulaError("公式只支持加、减、乘、除")
        _check_node(node.left, allowed_vars)
        _check_node(node.right, allowed_vars)
        return
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, (ast.UAdd, ast.USub)):
            raise FormulaError("公式只支持正负号")
        _check_node(node.operand, allowed_vars)
        return
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise FormulaError("公式只支持内置取整函数")
        name = node.func.id
        if name not in _FIXED_FUNCTION_ARGS and name not in _VARIADIC_FUNCTIONS:
            raise FormulaError(f"未知函数：{name}")
        if node.keywords:
            raise FormulaError("公式函数不支持命名参数")
        args = node.args
        if name in _FIXED_FUNCTION_ARGS:
            if len(args) != _FIXED_FUNCTION_ARGS[name]:
                raise FormulaError(f"{name} 函数需要 1 个参数")
        elif not args:
            raise FormulaError(f"{name} 函数至少需要 1 个参数")
        for arg in args:
            _check_node(arg, allowed_vars)
        return
    raise FormulaError("公式中包含不支持的语法")


def validate_formula(
    expression: str,
    allowed_vars: tuple[str, ...] = VARIABLE_NAMES,
) -> set[str]:
    text = str(expression or "").strip()
    if not text:
        raise FormulaError("公式不能为空")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise FormulaError(f"公式语法错误：{exc.msg}") from exc
    allowed = set(allowed_vars)
    _check_node(tree, allowed)
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used.add(node.id)
    return used


def _eval_node(node: ast.AST, context: dict[str, Decimal]) -> Decimal:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, context)
    if isinstance(node, ast.Constant):
        return _to_decimal(node.value)
    if isinstance(node, ast.Name):
        if node.id not in context:
            raise FormulaError(f"字段 {node.id} 没有可用值")
        return _to_decimal(context[node.id])
    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand, context)
        if isinstance(node.op, ast.USub):
            return -operand
        return operand
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, context)
        right = _eval_node(node.right, context)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise FormulaError("公式中出现除以 0")
            return left / right
        raise FormulaError("公式中包含不支持的运算符")
    if isinstance(node, ast.Call):
        name = node.func.id
        args = [_eval_node(arg, context) for arg in node.args]
        if name == "max":
            return max(args)
        if name == "min":
            return min(args)
        value = args[0]
        if name == "abs":
            return abs(value)
        if name == "ceil":
            return value.to_integral_value(rounding=ROUND_CEILING)
        if name == "floor":
            return value.to_integral_value(rounding=ROUND_FLOOR)
        if name == "round":
            return value.to_integral_value(rounding=ROUND_HALF_UP)
        if name == "trunc":
            return value.to_integral_value(rounding=ROUND_DOWN)
        raise FormulaError(f"未知函数：{name}")
    raise FormulaError("公式中包含不支持的语法")


def evaluate_formula(
    expression: str,
    context: dict[str, Any],
    allowed_vars: tuple[str, ...] = VARIABLE_NAMES,
) -> Decimal:
    validate_formula(expression, allowed_vars)
    text = str(expression or "").strip()
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:  # pragma: no cover - validate 已拦截
        raise FormulaError(f"公式语法错误：{exc.msg}") from exc
    values = {key: _to_decimal(value) for key, value in context.items()}
    result = _eval_node(tree, values)
    if not result.is_finite():
        raise FormulaError("公式计算结果不是有效数字")
    return result


def apply_rounding(value: Decimal, mode: str) -> int:
    rounding = {
        "ceil": ROUND_CEILING,
        "floor": ROUND_FLOOR,
        "half_up": ROUND_HALF_UP,
        "trunc": ROUND_DOWN,
    }.get(str(mode or "").strip())
    if rounding is None:
        raise FormulaError(f"未知取整方式：{mode}")
    return int(value.quantize(Decimal("1"), rounding=rounding))


def evaluate_rounded(
    expression: str,
    context: dict[str, Any],
    mode: str,
    allowed_vars: tuple[str, ...] = VARIABLE_NAMES,
) -> int:
    return apply_rounding(
        evaluate_formula(expression, context, allowed_vars), mode
    )
