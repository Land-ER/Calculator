"""表达式解析、变量提取与数值求值（含 SymPy 物理单位）。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

_TRANSFORMATIONS = (convert_xor,) + standard_transformations
_LATEX_TRANSFORMATIONS = (convert_xor,) + standard_transformations + (implicit_multiplication_application,)

_PARSER_LOCALS: dict[str, Any] = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "asin": sp.asin,
    "acos": sp.acos,
    "atan": sp.atan,
    "sqrt": sp.sqrt,
    "log": sp.log,
    "ln": sp.log,
    "exp": sp.exp,
    "pi": sp.pi,
    "E": sp.E,
}


def _physics_unit_locals() -> dict[str, Any]:
    """常用 SI 及常见导出单位（供变量值下拉菜单快速输入，不参与量纲运算）。"""
    from sympy.physics.units import (
        acceleration_due_to_gravity,
        ampere,
        angstrom,
        atmosphere,
        bar,
        candela,
        centimeter,
        coulomb,
        day,
        degree,
        electronvolt,
        farad,
        foot,
        gram,
        henry,
        hertz,
        hour,
        inch,
        joule,
        kelvin,
        kilogram,
        kilometer,
        liter,
        meter,
        micrometer,
        microsecond,
        mile,
        milligram,
        millimeter,
        millisecond,
        minute,
        mole,
        nanometer,
        nanosecond,
        newton,
        ohm,
        pascal,
        radian,
        second,
        siemens,
        tesla,
        tonne,
        volt,
        watt,
        weber,
    )
    from sympy.physics.units.prefixes import centi, deci, giga, kilo, mega, micro, milli, nano, tera

    units: list[Any] = [
        meter, kilogram, second, ampere, kelvin, mole, candela,
        gram, milligram, millimeter, centimeter, kilometer, micrometer, nanometer, angstrom,
        millisecond, microsecond, nanosecond, minute, hour, day,
        newton, joule, watt, pascal, hertz, coulomb, volt, ohm, siemens, farad, henry, tesla, weber,
        liter, bar, atmosphere, electronvolt, radian, degree,
        inch, foot, mile, tonne, acceleration_due_to_gravity,
    ]
    out: dict[str, Any] = {str(u.name): u for u in units}
    for key, p in (
        ("kilo", kilo), ("milli", milli), ("micro", micro), ("nano", nano),
        ("mega", mega), ("centi", centi), ("deci", deci), ("giga", giga), ("tera", tera),
    ):
        out[key] = p
    # 常用简写别名（多字母，避免与常见变量名冲突）
    out.update({
        "mm": millimeter, "cm": centimeter, "km": kilometer,
        "mg": milligram, "kg": kilogram,
        "ms": millisecond, "us": microsecond, "ns": nanosecond,
        "min": minute,
        "Ohm": ohm,
        "eV": electronvolt, "rad": radian, "deg": degree,
    })
    return out


_PHYSICS_NAME_MAP: dict[str, Any] = _physics_unit_locals()
_FULL_PARSER_LOCALS: dict[str, Any] = {**_PARSER_LOCALS, **_PHYSICS_NAME_MAP}


def _inject_physics_names(expr: sp.Expr) -> sp.Expr:
    """parse_expr 可能因 auto_symbol 变换将单位名转成 Symbol，逐一替换回真正的 Quantity 对象。"""
    out = expr
    for name, obj in _PHYSICS_NAME_MAP.items():
        out = out.subs(sp.Symbol(name), obj)
    return out


@dataclass(frozen=True)
class ParseResult:
    expr: sp.Expr
    raw: str


class MathEngineError(Exception):
    pass


def _strip_latex_wrappers(text: str) -> str:
    """去掉常见数学环境定界符，便于直接粘贴整段 LaTeX。"""
    s = text.strip()
    pairs = (
        ("$$", "$$"),
        ("$", "$"),
        (r"\[", r"\]"),
        (r"\(", r"\)"),
    )
    for left, right in pairs:
        if len(s) > len(left) + len(right) and s.startswith(left) and s.endswith(right):
            return s[len(left) : -len(right)].strip()
    return s


def _latex_to_plain_text(text: str) -> str:
    """将 LaTeX 数学公式字符串转换为 SymPy parse_expr 可识别的纯文本。

    处理：\sin、\cos、\frac、\sqrt、下标 x_{abc}、上标 x^{2}、希腊字母等。
    配合 _LATEX_TRANSFORMATIONS（含 implicit_multiplication_application）使用
    即可正确处理省略的乘号。
    """
    s = text.strip()

    # \left, \right 去掉（保留后续括号/定界符）
    s = re.sub(r'\\(?:left|right)\b', '', s)

    # 运算符命令
    s = re.sub(r'\\cdot\b', '*', s)
    s = re.sub(r'\\times\b', '*', s)

    # 希腊字母
    for name in [
        "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta",
        "iota", "kappa", "lambda", "mu", "nu", "xi", "omicron", "pi", "rho",
        "sigma", "tau", "upsilon", "phi", "chi", "psi", "omega",
    ]:
        s = re.sub(rf'\\{name}\b', name, s)

    # \frac{a}{b} → ((a)/(b))
    while "\\frac" in s:
        s = re.sub(r'\\frac\{([^{}]*)\}\{([^{}]*)\}', r'((\1)/(\2))', s)

    # \sqrt[n]{x} → x**(1/n), \sqrt{x} → sqrt(x)
    s = re.sub(
        r'\\sqrt(?:\[([^{}]*)\])?\{([^{}]*)\}',
        lambda m: f'sqrt({m.group(2)})' if not m.group(1) else f'({m.group(2)})**(1/({m.group(1)}))',
        s,
    )

    # 函数名（较长者优先匹配，避免 \sin 比 \sinh 先匹配等）
    for name in sorted(
        ["arcsin", "arccos", "arctan", "asin", "acos", "atan",
         "sinh", "cosh", "tanh", "sin", "cos", "tan",
         "log", "ln", "exp", "sqrt"],
        key=len, reverse=True,
    ):
        s = re.sub(rf'\\{name}\b', name, s)

    # 上标 ^{...} → **(...)
    s = re.sub(r'\^\{([^{}]*)\}', r'**(\1)', s)

    # 下标 _{...} → _...  （x_{abc} → x_abc，parse_expr 原生支持下划线符号名）
    s = re.sub(r'_\{([^{}]*)\}', r'_\1', s)

    # 去掉其余未识别的 LaTeX 命令
    s = re.sub(r'\\[a-zA-Z]+', '', s)

    # 剩余花括号转圆括号（仅作分组）
    s = s.replace('{', '(').replace('}', ')')

    return s


def _parse_latex_to_expr(inner: str) -> sp.Expr:
    plain = _latex_to_plain_text(inner)
    if not plain:
        raise MathEngineError("LaTeX 转换后内容为空")
    try:
        expr = parse_expr(
            plain,
            local_dict=dict(_FULL_PARSER_LOCALS),
            transformations=_LATEX_TRANSFORMATIONS,
        )
    except Exception as e:
        raise MathEngineError(f"无法解析 LaTeX 表达式: {e}") from e
    return _inject_physics_names(expr)


def parse_expression(text: str, *, latex: bool = False) -> ParseResult:
    text = (text or "").strip()
    if not text:
        raise MathEngineError("表达式为空")
    raw = text
    if latex:
        inner = _strip_latex_wrappers(text)
        if not inner:
            raise MathEngineError("LaTeX 内容为空")
        expr = _parse_latex_to_expr(inner)
        return ParseResult(expr=expr, raw=raw)
    try:
        expr = parse_expr(
            text,
            local_dict=dict(_FULL_PARSER_LOCALS),
            transformations=_TRANSFORMATIONS,
        )
    except Exception as e:
        raise MathEngineError(f"无法解析表达式: {e}") from e
    return ParseResult(expr=_inject_physics_names(expr), raw=raw)


def parse_variable_value(text: str) -> sp.Expr:
    """解析变量输入：纯数字或带物理量的表达式（如 3.14、10*meter/second、5*kilo*gram）。"""
    t = (text or "").strip()
    if not t:
        raise MathEngineError("变量值为空")
    try:
        return _inject_physics_names(
            parse_expr(
                t,
                local_dict=dict(_FULL_PARSER_LOCALS),
                transformations=_TRANSFORMATIONS,
            )
        )
    except Exception as e:
        raise MathEngineError(f"无法解析变量取值: {e}") from e


def variable_symbols(expr: sp.Expr) -> list[sp.Symbol]:
    return sorted(expr.free_symbols, key=lambda s: s.name)


def evaluate_numeric(expr: sp.Expr, values: dict[str, sp.Expr]) -> sp.Expr:
    """代入变量后求值，返回数值近似；含物理量时统一为 SI 单位后返回。"""
    from sympy.physics.units.quantities import Quantity
    from sympy.physics.units.util import quantity_simplify

    for sym in expr.free_symbols:
        if sym.name not in values:
            raise MathEngineError(f"缺少变量取值: {sym.name}")
    subs: dict[sp.Symbol, sp.Expr] = {
        sp.Symbol(name): values[name] for name in values if sp.Symbol(name) in expr.free_symbols
    }
    try:
        val = expr.subs(subs)
    except Exception as e:
        raise MathEngineError(f"代入或运算失败: {e}") from e

    # 含物理量：化简为 SI 单位后返回（不做跨量纲检查）
    if val.atoms(Quantity):
        try:
            val = quantity_simplify(val, across_dimensions=True, unit_system="SI")
        except Exception:
            pass
        try:
            val = val.evalf()
        except Exception:
            pass
        return val

    try:
        val = val.evalf()
    except Exception as e:
        raise MathEngineError(f"求值失败: {e}") from e
    if val.has(sp.nan) or val.has(sp.zoo):
        raise MathEngineError("结果为无效数值（NaN 或无穷）")
    if val.free_symbols:
        raise MathEngineError("求值后仍含未知符号，请检查表达式与变量名")
    return val


def format_value_display(expr: sp.Expr) -> str:
    """用于界面与快照展示的简短字符串。"""
    return str(sp.simplify(expr))
