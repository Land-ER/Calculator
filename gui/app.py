"""主窗口：左侧表达式与变量，右侧结果存储。"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from math_engine import (
    MathEngineError,
    evaluate_numeric,
    format_value_display,
    parse_expression,
    variable_symbols,
)

from gui.expression_panel import ExpressionPanel
from gui.result_store import ResultStorePanel
from gui.variables_panel import VariablesPanel


class CalculatorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("表达式计算器")
        self.minsize(880, 520)
        self.geometry("960x600")

        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        left = ttk.Frame(paned, padding=(0, 0, 8, 0))
        paned.add(left, weight=1)

        self._expr_panel = ExpressionPanel(left, on_parse=self._on_expr_action)
        self._expr_panel.pack(fill=tk.BOTH, expand=True)

        self._vars_panel = VariablesPanel(
            left,
            title="变量（输入数值，支持分数与简单表达式）",
        )
        self._vars_panel.pack(fill=tk.X, pady=(10, 0))

        ttk.Separator(left, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)

        preview = ttk.LabelFrame(left, text="当前近似结果")
        preview.pack(fill=tk.X)
        self._preview_value = tk.StringVar(value="—")
        ttk.Label(preview, textvariable=self._preview_value, font=("Consolas", 12)).pack(
            anchor=tk.W, padx=6, pady=6
        )

        right = ttk.Frame(paned, padding=(8, 0, 0, 0))
        paned.add(right, weight=1)

        self._result_store = ResultStorePanel(right)
        self._result_store.pack(fill=tk.BOTH, expand=True)
        self._result_store.set_save_callback(self._collect_snapshot_payload)

    def _on_expr_action(self, action: str) -> None:
        if action == "parse":
            self._parse_only()
        elif action == "compute":
            self._compute()

    def _parse_only(self) -> None:
        text = self._expr_panel.get_expression()
        try:
            pr = parse_expression(text, latex=self._expr_panel.use_latex())
            names = [s.name for s in variable_symbols(pr.expr)]
            self._vars_panel.rebuild(names)
            self._preview_value.set("已解析，请填写变量后计算")
        except MathEngineError as e:
            messagebox.showerror("解析错误", str(e), parent=self)

    def _compute(self) -> None:
        text = self._expr_panel.get_expression()
        try:
            pr = parse_expression(text, latex=self._expr_panel.use_latex())
            needed = [s.name for s in variable_symbols(pr.expr)]
            current = sorted(self._vars_panel.variable_names())
            if sorted(needed) != current:
                self._vars_panel.rebuild(needed)
            values = self._vars_panel.get_values()
            val = evaluate_numeric(pr.expr, values)
            self._preview_value.set(str(val))
        except (MathEngineError, ValueError) as e:
            messagebox.showerror("计算错误", str(e), parent=self)

    def _collect_snapshot_payload(self) -> dict:
        text = self._expr_panel.get_expression()
        pr = parse_expression(text, latex=self._expr_panel.use_latex())
        needed = [s.name for s in variable_symbols(pr.expr)]
        current = sorted(self._vars_panel.variable_names())
        if sorted(needed) != current:
            self._vars_panel.rebuild(needed)
        values = self._vars_panel.get_values()
        val = evaluate_numeric(pr.expr, values)
        self._preview_value.set(str(val))
        vars_text = ", ".join(f"{k}={format_value_display(values[k])}" for k in sorted(values))
        return {
            "expression": text,
            "variables_text": vars_text,
            "value_text": str(val),
            "group_id": 0,
        }
