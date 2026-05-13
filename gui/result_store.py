"""右侧：多组结果、可拖动卡片、选择后合并分组。"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable
import uuid

from gui.plot_dialog import PlotDialog
from gui.plot_export import export_scatter_plot_pdf


def _group_color(group_id: int) -> str:
    palette = ("#2e7d32", "#1565c0", "#6a1b9a", "#c62828", "#ef6c00", "#00838f")
    if group_id <= 0:
        return "#bdbdbd"
    return palette[(group_id - 1) % len(palette)]


class _ResultCard(ttk.Frame):
    def __init__(
        self,
        master: tk.Misc,
        *,
        snapshot_id: str,
        expression: str,
        variables_text: str,
        value_text: str,
        group_id: int,
        on_select_toggle: Callable[[str, bool], None],
        **kwargs: object,
    ) -> None:
        super().__init__(master, relief=tk.RIDGE, borderwidth=2, padding=6, **kwargs)
        self.snapshot_id = snapshot_id
        self._on_select_toggle = on_select_toggle
        self._selected = False

        self.columnconfigure(0, weight=1)

        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky=tk.EW)
        self._sel_var = tk.BooleanVar(value=False)
        chk = ttk.Checkbutton(
            head,
            text="选中",
            variable=self._sel_var,
            command=self._toggle,
        )
        chk.pack(side=tk.LEFT)
        gid = "未分组" if group_id <= 0 else f"组 {group_id}"
        ttk.Label(head, text=gid, foreground=_group_color(group_id)).pack(side=tk.RIGHT)

        ttk.Label(self, text="表达式", font=("", 8)).grid(row=1, column=0, sticky=tk.W)
        expr_lbl = ttk.Label(self, text=expression, wraplength=220, font=("Consolas", 9))
        expr_lbl.grid(row=2, column=0, sticky=tk.W)

        ttk.Label(self, text="变量取值", font=("", 8)).grid(row=3, column=0, sticky=tk.W, pady=(6, 0))
        ttk.Label(self, text=variables_text, wraplength=220, font=("Consolas", 9)).grid(
            row=4, column=0, sticky=tk.W
        )

        ttk.Label(self, text="近似结果", font=("", 8)).grid(row=5, column=0, sticky=tk.W, pady=(6, 0))
        ttk.Label(self, text=value_text, font=("Consolas", 10, "bold")).grid(
            row=6, column=0, sticky=tk.W
        )

    def _toggle(self) -> None:
        self._selected = self._sel_var.get()
        self._on_select_toggle(self.snapshot_id, self._selected)


class ResultStorePanel(ttk.Frame):
    """画布上放置可拖动的结果卡片；支持多选后合并为组或解散组。"""

    def __init__(self, master: tk.Misc, **kwargs: object) -> None:
        super().__init__(master, **kwargs)
        self._next_group = 1
        self._snapshots: dict[str, dict] = {}
        self._canvas_ids: dict[str, int] = {}
        self._drag_data: dict[str, tuple[float, float, int]] = {}
        self._selected: set[str] = set()

        ttk.Label(self, text="已保存的结果（拖动卡片调整位置；勾选多选后成组；勾选后可导出 PDF 对比图）").pack(
            anchor=tk.W
        )

        bar = ttk.Frame(self)
        bar.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(bar, text="保存当前结果到此处", command=self._emit_save).pack(side=tk.LEFT)
        ttk.Button(bar, text="合并选中为同一组", command=self._merge_selected).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(bar, text="选中项解散分组", command=self._ungroup_selected).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(bar, text="选中项绘制折线散点图", command=self._export_plot_pdf).pack(
            side=tk.LEFT, padx=(8, 0)
        )

        self._on_save: Callable[[], dict] | None = None

        canvas_frame = ttk.Frame(self)
        canvas_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self._canvas = tk.Canvas(canvas_frame, background="#f5f5f5", highlightthickness=0)
        scroll_y = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self._canvas.yview)
        scroll_x = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self._canvas.xview)
        self._canvas.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self._canvas.grid(row=0, column=0, sticky=tk.NSEW)
        scroll_y.grid(row=0, column=1, sticky=tk.NS)
        scroll_x.grid(row=1, column=0, sticky=tk.EW)
        canvas_frame.rowconfigure(0, weight=1)
        canvas_frame.columnconfigure(0, weight=1)

        self._canvas.bind("<Configure>", self._on_canvas_configure)

    def set_save_callback(self, cb: Callable[[], dict] | None) -> None:
        self._on_save = cb

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _emit_save(self) -> None:
        if not self._on_save:
            return
        try:
            data = self._on_save()
        except Exception as e:
            messagebox.showerror("保存失败", str(e), parent=self.winfo_toplevel())
            return
        self.add_snapshot(**data)

    def add_snapshot(
        self,
        *,
        expression: str,
        variables_text: str,
        value_text: str,
        group_id: int = 0,
    ) -> None:
        sid = str(uuid.uuid4())[:8]
        x, y = 20 + (len(self._snapshots) % 3) * 260, 20 + (len(self._snapshots) // 3) * 200

        def on_toggle(snap_id: str, selected: bool) -> None:
            if selected:
                self._selected.add(snap_id)
            else:
                self._selected.discard(snap_id)

        card = _ResultCard(
            self._canvas,
            snapshot_id=sid,
            expression=expression,
            variables_text=variables_text,
            value_text=value_text,
            group_id=group_id,
            on_select_toggle=on_toggle,
        )
        win = self._canvas.create_window(x, y, window=card, anchor=tk.NW)
        self._canvas_ids[sid] = win
        self._snapshots[sid] = {
            "expression": expression,
            "variables_text": variables_text,
            "value_text": value_text,
            "group_id": group_id,
            "frame": card,
        }

        card.bind("<ButtonPress-1>", lambda e, s=sid: self._start_drag(s, e))
        card.bind("<B1-Motion>", lambda e, s=sid: self._drag(s, e))
        card.bind("<ButtonRelease-1>", lambda e, s=sid: self._end_drag(s, e))

        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _start_drag(self, sid: str, event: tk.Event) -> None:
        w: tk.Misc | None = event.widget
        while w is not None:
            if isinstance(w, (ttk.Checkbutton, tk.Checkbutton)):
                return
            w = getattr(w, "master", None)

        win = self._canvas_ids.get(sid)
        if not win:
            return
        mx = self._canvas.canvasx(event.x_root - self._canvas.winfo_rootx())
        my = self._canvas.canvasy(event.y_root - self._canvas.winfo_rooty())
        bx, by = self._canvas.coords(win)
        self._drag_data[sid] = (mx - bx, my - by, win)

    def _drag(self, sid: str, event: tk.Event) -> None:
        if sid not in self._drag_data:
            return
        dx, dy, win = self._drag_data[sid]  # type: ignore[misc]
        mx = self._canvas.canvasx(event.x_root - self._canvas.winfo_rootx())
        my = self._canvas.canvasy(event.y_root - self._canvas.winfo_rooty())
        self._canvas.coords(win, mx - dx, my - dy)
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _end_drag(self, sid: str, event: tk.Event) -> None:
        self._drag_data.pop(sid, None)

    def _export_plot_pdf(self) -> None:
        if len(self._selected) < 2:
            messagebox.showwarning(
                "未选择",
                "请至少选中 2 条已保存的结果来绘制折线散点图。",
                parent=self.winfo_toplevel(),
            )
            return

        sids = sorted(self._selected, key=lambda sid: (self._snapshots[sid].get("group_id", 0), sid))
        rows = [
            {
                "expression": self._snapshots[sid]["expression"],
                "variables_text": self._snapshots[sid]["variables_text"],
                "value_text": self._snapshots[sid]["value_text"],
            }
            for sid in sids
        ]

        dialog = PlotDialog(self.winfo_toplevel(), rows)
        result = dialog.get_result()
        if result is None:
            return

        path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            defaultextension=".pdf",
            filetypes=[("PDF 文件", "*.pdf"), ("所有文件", "*.*")],
            title="导出 PDF",
        )
        if not path:
            return
        try:
            export_scatter_plot_pdf(
                x_values=result["x_values"],
                y_values=result["y_values"],
                x_label=result["x_label"],
                y_label=result["y_label"],
                filepath=path,
            )
        except Exception as e:
            messagebox.showerror("导出失败", str(e), parent=self.winfo_toplevel())
            return
        messagebox.showinfo("导出完成", f"已保存到:\n{path}", parent=self.winfo_toplevel())

    def _merge_selected(self) -> None:
        if len(self._selected) < 2:
            return
        gid = self._next_group
        self._next_group += 1
        for sid in self._selected:
            if sid in self._snapshots:
                self._snapshots[sid]["group_id"] = gid
        self._refresh_cards()

    def _ungroup_selected(self) -> None:
        for sid in list(self._selected):
            if sid in self._snapshots:
                self._snapshots[sid]["group_id"] = 0
        self._refresh_cards()

    def _refresh_cards(self) -> None:
        positions: dict[str, tuple[float, float]] = {}
        for sid, wid in list(self._canvas_ids.items()):
            positions[sid] = tuple(self._canvas.coords(wid))  # type: ignore[assignment]
            self._canvas.delete(wid)
        self._canvas_ids.clear()

        preserved: dict[str, dict] = {}
        for sid, snap in self._snapshots.items():
            preserved[sid] = {
                "expression": snap["expression"],
                "variables_text": snap["variables_text"],
                "value_text": snap["value_text"],
                "group_id": snap["group_id"],
            }
        self._snapshots.clear()
        for sid, snap in preserved.items():
            x, y = positions.get(sid, (20.0, 20.0))
            self._snapshots[sid] = {**snap, "frame": None}
            self._recreate_card_at(sid, x, y)

    def _recreate_card_at(self, sid: str, x: float, y: float) -> None:
        snap = self._snapshots[sid]

        def on_toggle(snap_id: str, selected: bool) -> None:
            if selected:
                self._selected.add(snap_id)
            else:
                self._selected.discard(snap_id)

        card = _ResultCard(
            self._canvas,
            snapshot_id=sid,
            expression=snap["expression"],
            variables_text=snap["variables_text"],
            value_text=snap["value_text"],
            group_id=snap["group_id"],
            on_select_toggle=on_toggle,
        )
        snap["frame"] = card
        win = self._canvas.create_window(x, y, window=card, anchor=tk.NW)
        self._canvas_ids[sid] = win
        card.bind("<ButtonPress-1>", lambda e, s=sid: self._start_drag(s, e))
        card.bind("<B1-Motion>", lambda e, s=sid: self._drag(s, e))
        card.bind("<ButtonRelease-1>", lambda e, s=sid: self._end_drag(s, e))
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))
