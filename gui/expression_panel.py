"""左侧表达式输入与展示。"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable


class ExpressionPanel(ttk.Frame):
    def __init__(
        self,
        master: tk.Misc,
        *,
        on_parse: Callable[[str], None] | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(master, **kwargs)
        self._on_parse = on_parse

        ttk.Label(
            self,
            text="表达式：支持 SymPy 标准语法（乘号须显式写作 *）。LaTeX 模式见下方勾选。",
        ).pack(anchor=tk.W)
        self._text = tk.Text(self, height=6, width=40, wrap=tk.WORD, font=("Consolas", 10))
        self._text.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        self._latex_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(self, text="使用 LaTeX 输入公式", variable=self._latex_var).pack(anchor=tk.W, pady=(4, 0))

        row = ttk.Frame(self)
        row.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(row, text="解析并更新变量", command=self._emit_parse).pack(side=tk.LEFT)
        ttk.Button(row, text="计算近似值", command=self._emit_compute).pack(side=tk.LEFT, padx=(8, 0))

        self._text.bind("<Control-Return>", self._on_ctrl_return)

    def _on_ctrl_return(self, _event: tk.Event) -> str:
        self._emit_compute()
        return "break"

    def get_expression(self) -> str:
        return self._text.get("1.0", tk.END).strip()

    def use_latex(self) -> bool:
        return bool(self._latex_var.get())

    def set_expression(self, text: str) -> None:
        self._text.delete("1.0", tk.END)
        self._text.insert("1.0", text)

    def _emit_parse(self) -> None:
        if self._on_parse:
            self._on_parse("parse")

    def _emit_compute(self) -> None:
        if self._on_parse:
            self._on_parse("compute")
