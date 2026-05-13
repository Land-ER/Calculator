"""表达式下方：变量名 + 输入框（支持物理单位）。"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import sympy as sp

from math_engine import MathEngineError, parse_variable_value

# 物理量分类 → 单位名列表（仅作快速输入用，引擎不再做单位解析）
UNIT_CATEGORIES: dict[str, list[str]] = {
    "长度": [
        "meter", "kilometer", "centimeter", "millimeter",
        "micrometer", "nanometer", "angstrom", "inch", "foot", "mile",
    ],
    "面积": [
        "meter**2", "centimeter**2", "millimeter**2", "kilometer**2",
    ],
    "体积": ["liter", "meter**3", "centimeter**3", "millimeter**3"],
    "质量": ["kilogram", "gram", "milligram", "tonne"],
    "时间": ["second", "millisecond", "microsecond", "nanosecond", "minute", "hour", "day"],
    "速度": [
        "meter/second", "kilometer/hour", "kilometer/second",
        "mile/hour", "foot/second",
    ],
    "加速度": [
        "meter/second**2", "acceleration_due_to_gravity",
    ],
    "密度": [
        "kilogram/meter**3", "gram/centimeter**3", "kilogram/liter",
    ],
    "力": ["newton", "newton*meter"],
    "能量/功": ["joule", "electronvolt"],
    "功率": ["watt"],
    "压强": ["pascal", "bar", "atmosphere"],
    "频率": ["hertz"],
    "电荷": ["coulomb"],
    "电压": ["volt"],
    "电阻": ["ohm"],
    "电导": ["siemens"],
    "电容": ["farad"],
    "电感": ["henry"],
    "磁通量": ["weber"],
    "磁感应强度": ["tesla"],
    "动量": ["kilogram*meter/second"],
    "电流": ["ampere"],
    "热力学温度": ["kelvin"],
    "物质的量": ["mole"],
    "发光强度": ["candela"],
    "浓度": ["mole/liter", "mole/meter**3"],
    "角度": ["radian", "degree"],
    "词头": ["kilo", "milli", "micro", "nano", "mega", "centi", "deci", "giga", "tera"],
}

class VariablesPanel(ttk.LabelFrame):
    def __init__(
        self,
        master: tk.Misc,
        *,
        title: str = "变量",
        **kwargs: object,
    ) -> None:
        super().__init__(master, text=title, **kwargs)
        self._rows: ttk.Frame = ttk.Frame(self)
        self._rows.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self._vars: dict[str, tk.StringVar] = {}
        self._unit_vars: dict[str, tk.StringVar] = {}

    def rebuild(self, names: list[str]) -> None:
        for child in self._rows.winfo_children():
            child.destroy()
        self._vars.clear()
        self._unit_vars.clear()
        for name in names:
            row = ttk.Frame(self._rows)
            row.pack(fill=tk.X, pady=2)
            ttk.Label(row, text=f"{name} =", width=12, anchor=tk.W).pack(side=tk.LEFT)
            var = tk.StringVar(value="0")
            self._vars[name] = var
            ttk.Entry(row, textvariable=var, width=20).pack(side=tk.LEFT, fill=tk.X, expand=True)
            self._add_unit_menu(row, name)

    def _add_unit_menu(self, parent: ttk.Frame, var_name: str) -> None:
        """添加级联菜单选择单位，选中后存储在 _unit_vars 中，不直接拼接到输入框。"""
        unit_var = tk.StringVar(value="")
        self._unit_vars[var_name] = unit_var

        menubtn = tk.Menubutton(parent, text="选择单位 ▼", relief=tk.RAISED, borderwidth=2)
        menu = tk.Menu(menubtn, tearoff=0)
        for category, units in UNIT_CATEGORIES.items():
            sub = tk.Menu(menu, tearoff=0)
            for unit in units:
                sub.add_command(
                    label=unit,
                    command=lambda u=unit, v=unit_var, btn=menubtn: self._set_unit(v, btn, u),
                )
            menu.add_cascade(label=category, menu=sub)
        menu.add_separator()
        menu.add_command(
            label="清除单位",
            command=lambda v=unit_var, btn=menubtn: self._set_unit(v, btn, ""),
        )
        menubtn["menu"] = menu
        menubtn.pack(side=tk.LEFT, padx=(4, 0))

    @staticmethod
    def _set_unit(var: tk.StringVar, btn: tk.Menubutton, unit_name: str) -> None:
        var.set(unit_name)
        btn.config(text=unit_name if unit_name else "选择单位 ▼")

    def get_values(self) -> dict[str, sp.Expr]:
        out: dict[str, sp.Expr] = {}
        for name, var in self._vars.items():
            raw = var.get().strip()
            if raw == "":
                raise ValueError(f"变量 {name} 未填写")
            try:
                expr = parse_variable_value(raw)
                uv = self._unit_vars.get(name)
                if uv is not None:
                    unit_name = uv.get().strip()
                    if unit_name:
                        unit_expr = parse_variable_value(unit_name)
                        expr = expr * unit_expr
                out[name] = expr
            except MathEngineError as e:
                raise ValueError(str(e)) from e
        return out

    def variable_names(self) -> list[str]:
        return list(self._vars.keys())
