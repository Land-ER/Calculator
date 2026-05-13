"""坐标轴选择对话框：用户选择 X/Y 轴变量及标签。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Mapping, Sequence

import sympy as sp
from sympy.physics.units.quantities import Quantity as SpQuantity


def _try_parse_numeric(text: str) -> float | None:
    """尝试将文本转为 float；若为含物理单位的表达式（如 5*kilogram）或分数（1/2）也一并处理。"""
    t = text.strip()
    try:
        return float(t)
    except ValueError:
        pass
    try:
        from math_engine import parse_variable_value

        expr = parse_variable_value(t)
        if expr.free_symbols:
            return None
        # 去除物理量单位，仅取数值系数
        for q in expr.atoms(SpQuantity):
            expr = expr.subs(q, 1)
        result = expr.evalf()
        if result.has(sp.nan) or result.has(sp.zoo):
            return None
        return float(result)
    except Exception:
        return None


def _extract_numeric(variables_text: str, var_name: str) -> float | None:
    """从变量文本（如 'x=1, y=2'）中提取指定变量的数值。"""
    for part in variables_text.split(","):
        if "=" in part:
            name, val = part.split("=", 1)
            if name.strip() == var_name:
                return _try_parse_numeric(val)
    return None


def _parse_available_vars(snapshots: Sequence[Mapping[str, Any]]) -> list[str]:
    """收集所有选中快照中的变量名。"""
    s: set[str] = set()
    for snap in snapshots:
        vt = snap.get("variables_text", "")
        for part in vt.split(","):
            if "=" in part:
                s.add(part.split("=", 1)[0].strip())
    return sorted(s)


def _extract_plot_data(
    snapshots: Sequence[Mapping[str, Any]], x_var: str, y_var: str,
) -> tuple[list[float], list[float]]:
    """根据用户选择的 X/Y 变量从快照中提取绘图数据。"""
    xs: list[float] = []
    ys: list[float] = []
    for i, snap in enumerate(snapshots, start=1):
        if x_var == "序号":
            x = float(i)
        else:
            x = _extract_numeric(snap.get("variables_text", ""), x_var)
            if x is None:
                continue

        if y_var == "计算结果":
            y = _try_parse_numeric(snap.get("value_text", "0"))
            if y is None:
                continue
        else:
            y = _extract_numeric(snap.get("variables_text", ""), y_var)
            if y is None:
                continue

        xs.append(x)
        ys.append(y)
    return xs, ys


class PlotDialog(tk.Toplevel):
    """对话框：让用户选择折线散点图的 X/Y 轴变量及标签。"""

    def __init__(
        self,
        parent: tk.Misc,
        snapshots: Sequence[Mapping[str, Any]],
    ) -> None:
        super().__init__(parent)
        self.title("选择绘图坐标轴")
        self.transient(parent)
        self.grab_set()

        self._snapshots = snapshots
        self._all_vars = _parse_available_vars(snapshots)
        self._result: dict[str, Any] | None = None

        self._build_ui()
        self.wait_window()

    # ── UI ──────────────────────────────────────────

    def _build_ui(self) -> None:
        pad = {"padx": 10, "pady": 4}

        # X 轴
        ttk.Label(self, text="X 轴变量：").grid(row=0, column=0, sticky=tk.W, **pad)
        x_opts = ["序号"] + self._all_vars
        self._x_var = tk.StringVar()
        self._x_combo = ttk.Combobox(
            self, textvariable=self._x_var, values=x_opts, state="readonly", width=22,
        )
        self._x_combo.grid(row=0, column=1, **pad)
        self._x_combo.current(0)

        ttk.Label(self, text="X 轴标签：").grid(row=1, column=0, sticky=tk.W, **pad)
        self._x_label = tk.StringVar()
        ttk.Entry(self, textvariable=self._x_label, width=24).grid(row=1, column=1, **pad)

        # Y 轴
        ttk.Label(self, text="Y 轴变量：").grid(row=2, column=0, sticky=tk.W, **pad)
        y_opts = ["计算结果"] + self._all_vars
        self._y_var = tk.StringVar()
        self._y_combo = ttk.Combobox(
            self, textvariable=self._y_var, values=y_opts, state="readonly", width=22,
        )
        self._y_combo.grid(row=2, column=1, **pad)
        self._y_combo.current(0)

        ttk.Label(self, text="Y 轴标签：").grid(row=3, column=0, sticky=tk.W, **pad)
        self._y_label = tk.StringVar()
        ttk.Entry(self, textvariable=self._y_label, width=24).grid(row=3, column=1, **pad)

        # 自动同步标签
        self._x_combo.bind("<<ComboboxSelected>>", self._on_x_change)
        self._y_combo.bind("<<ComboboxSelected>>", self._on_y_change)

        # 数据预览
        info = ttk.LabelFrame(self, text="数据预览")
        info.grid(row=4, column=0, columnspan=2, sticky=tk.EW, **pad)
        self._info_text = tk.StringVar(value=f"选中快照：{len(self._snapshots)} 条")
        ttk.Label(info, textvariable=self._info_text).pack(padx=6, pady=6, anchor=tk.W)
        ttk.Button(info, text="刷新预览", command=self._refresh_preview).pack(padx=6, pady=(0, 6))

        # 按钮
        btn_row = ttk.Frame(self)
        btn_row.grid(row=5, column=0, columnspan=2, pady=(8, 12))
        ttk.Button(btn_row, text="导出 PDF", command=self._on_export).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_row, text="取消", command=self.destroy).pack(side=tk.LEFT, padx=4)

    def _on_x_change(self, _event: object = None) -> None:
        cur = self._x_label.get()
        if not cur or cur in self._all_vars or cur == "序号":
            self._x_label.set(self._x_var.get())

    def _on_y_change(self, _event: object = None) -> None:
        cur = self._y_label.get()
        if not cur or cur in self._all_vars or cur == "计算结果":
            self._y_label.set(self._y_var.get())

    def _refresh_preview(self) -> None:
        xs, ys = _extract_plot_data(
            self._snapshots, self._x_var.get(), self._y_var.get(),
        )
        if len(xs) < 2:
            self._info_text.set(f"有效数据点不足 2 个（当前 {len(xs)}）")
            return
        self._info_text.set(
            f"数据点：{len(xs)}\n"
            f"X 范围：{min(xs):.6g} ～ {max(xs):.6g}\n"
            f"Y 范围：{min(ys):.6g} ～ {max(ys):.6g}"
        )

    # ── export ──────────────────────────────────────

    def _on_export(self) -> None:
        xs, ys = _extract_plot_data(
            self._snapshots, self._x_var.get(), self._y_var.get(),
        )
        if len(xs) < 2:
            messagebox.showerror("数据不足", "有效数据点不足 2 个，请检查所选变量在快照中是否有对应数值。", parent=self)
            return
        self._result = {
            "x_values": xs,
            "y_values": ys,
            "x_label": self._x_label.get() or self._x_var.get(),
            "y_label": self._y_label.get() or self._y_var.get(),
        }
        self.destroy()

    def get_result(self) -> dict[str, Any] | None:
        return self._result
