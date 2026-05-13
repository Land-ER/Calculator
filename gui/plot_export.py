"""将选中的多组结果绘制为折线散点图并导出 PDF（使用 reportlab）。"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas

# ── 字体 ──────────────────────────────────────────────

_CJK_FONT: str | None = None


def _register_cjk_font() -> str:
    """注册可显示中文的 TrueType 字体；失败则退回 Helvetica。"""
    global _CJK_FONT
    if _CJK_FONT is not None:
        return _CJK_FONT

    windir = os.environ.get("WINDIR", r"C:\Windows")
    candidates: list[tuple[str, int | None]] = [
        (os.path.join(windir, "Fonts", "msyh.ttc"), 0),
        (os.path.join(windir, "Fonts", "msyhbd.ttc"), 0),
        (os.path.join(windir, "Fonts", "simhei.ttf"), None),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
    ]
    for path, sub in candidates:
        if not os.path.isfile(path):
            continue
        try:
            if path.lower().endswith(".ttc") and sub is not None:
                pdfmetrics.registerFont(TTFont("CalcCJK", path, subfontIndex=sub))
            else:
                pdfmetrics.registerFont(TTFont("CalcCJK", path))
            _CJK_FONT = "CalcCJK"
            return _CJK_FONT
        except Exception:
            continue
    _CJK_FONT = "Helvetica"
    return _CJK_FONT


# ── 坐标轴刻度自动选择 ────────────────────────────────


def _nice_step(range_size: float, target_ticks: int = 5) -> float:
    """根据数据范围选择一个「美观」的刻度步长。"""
    if range_size <= 0:
        return 1.0
    rough = range_size / target_ticks
    magnitude = 10.0 ** math.floor(math.log10(rough))
    norm = rough / magnitude
    if norm <= 1.5:
        nice = 1
    elif norm <= 3.5:
        nice = 2
    elif norm <= 7.5:
        nice = 5
    else:
        nice = 10
    return nice * magnitude


def _nice_scale(
    values: Sequence[float],
    target_ticks: int = 5,
) -> tuple[float, float, float]:
    """返回 (nice_min, nice_max, step) 用于坐标轴刻度。"""
    lo = min(values)
    hi = max(values)
    if hi - lo < 1e-15:
        lo -= 0.5
        hi += 0.5
    # 外扩 8% 留白
    pad = (hi - lo) * 0.08
    lo -= pad
    hi += pad
    step = _nice_step(hi - lo, target_ticks)
    nice_min = math.floor(lo / step) * step
    nice_max = math.ceil(hi / step) * step
    return nice_min, nice_max, step


# ── 绘图核心 ──────────────────────────────────────────


def export_scatter_plot_pdf(
    x_values: list[float],
    y_values: list[float],
    x_label: str,
    y_label: str,
    filepath: str | Path,
) -> None:
    """将 (x, y) 数据绘制为折线散点图并写入 PDF。"""
    if len(x_values) < 2:
        raise ValueError("至少需要 2 个数据点")

    # 按 X 排序
    pairs = sorted(zip(x_values, y_values), key=lambda p: p[0])
    xs, ys = [p[0] for p in pairs], [p[1] for p in pairs]

    # 自动刻度
    x_min, x_max, x_step = _nice_scale(xs)
    y_min, y_max, y_step = _nice_scale(ys)

    # ── 页面 ──
    path = Path(filepath)
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)

    w_pt, h_pt = landscape(A4)
    c = pdfcanvas.Canvas(str(path), pagesize=(w_pt, h_pt))
    cjk = _register_cjk_font()
    dot_r = 2.0 * mm  # 数据点半径

    # ── 布局 ──
    margin_l = 28 * mm
    margin_r = 16 * mm
    margin_t = 20 * mm
    margin_b = 34 * mm

    plot_w = w_pt - margin_l - margin_r
    plot_h = h_pt - margin_t - margin_b

    def map_x(x: float) -> float:
        return margin_l + (x - x_min) / (x_max - x_min) * plot_w

    def map_y(y: float) -> float:
        return h_pt - margin_t - (y - y_min) / (y_max - y_min) * plot_h

    c.setStrokeColor(colors.black)

    # ── 网格 + 刻度 ──
    c.setStrokeColor(colors.Color(0.85, 0.85, 0.85))
    c.setLineWidth(0.5)

    # X 方向网格 / 刻度
    x_tick = x_min
    while x_tick <= x_max + 1e-10:
        cx = map_x(x_tick)
        c.line(cx, h_pt - margin_t - plot_h, cx, h_pt - margin_t)
        x_tick = round(x_tick + x_step, 12)

    # Y 方向网格 / 刻度
    y_tick = y_min
    while y_tick <= y_max + 1e-10:
        cy = map_y(y_tick)
        c.line(margin_l, cy, margin_l + plot_w, cy)
        y_tick = round(y_tick + y_step, 12)

    # ── 坐标轴（实线覆盖网格） ──
    c.setStrokeColor(colors.black)
    c.setLineWidth(1.2)
    # X 轴
    c.line(margin_l, map_y(0) if y_min <= 0 <= y_max else map_y(min(0, y_min)),
           margin_l + plot_w, map_y(0) if y_min <= 0 <= y_max else map_y(min(0, y_min)))
    # Y 轴
    c.line(map_x(0) if x_min <= 0 <= x_max else map_x(max(0, x_min)),
           h_pt - margin_t - plot_h,
           map_x(0) if x_min <= 0 <= x_max else map_x(max(0, x_min)),
           h_pt - margin_t)

    # ── 刻度标签 ──
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.black)

    tick_len = 2.5 * mm
    # X 轴刻度标记和标签
    x_tick = x_min
    while x_tick <= x_max + 1e-10:
        cx = map_x(x_tick)
        zero_y = map_y(0) if y_min <= 0 <= y_max else map_y(min(0, y_min))
        c.line(cx, zero_y - tick_len / 2, cx, zero_y + tick_len / 2)
        label = f"{x_tick:.6g}".rstrip(".") if abs(x_tick) < 1e10 else f"{x_tick:.6e}"
        c.drawCentredString(cx, zero_y - tick_len - 3 * mm, label)
        x_tick = round(x_tick + x_step, 12)

    # Y 轴刻度标记和标签
    y_tick = y_min
    while y_tick <= y_max + 1e-10:
        cy = map_y(y_tick)
        zero_x = map_x(0) if x_min <= 0 <= x_max else map_x(max(0, x_min))
        c.line(zero_x - tick_len / 2, cy, zero_x + tick_len / 2, cy)
        label = f"{y_tick:.6g}".rstrip(".") if abs(y_tick) < 1e10 else f"{y_tick:.6e}"
        c.drawRightString(zero_x - tick_len - 2 * mm, cy - 2.5 * mm, label)
        y_tick = round(y_tick + y_step, 12)

    # ── 坐标轴标签 ──
    c.setFont(cjk, 11)
    # X 轴标签
    zero_y = map_y(0) if y_min <= 0 <= y_max else map_y(min(0, y_min))
    c.drawCentredString(margin_l + plot_w / 2, zero_y - 12 * mm, x_label)
    # Y 轴标签（旋转 90 度）
    zero_x = map_x(0) if x_min <= 0 <= x_max else map_x(max(0, x_min))
    c.saveState()
    c.translate(zero_x - 14 * mm, h_pt - margin_t - plot_h / 2)
    c.rotate(90)
    c.drawCentredString(0, 0, y_label)
    c.restoreState()

    # ── 数据连线（折线） ──
    c.setStrokeColor(colors.HexColor("#1976d2"))
    c.setLineWidth(1.0)
    pts = [(map_x(x), map_y(y)) for x, y in zip(xs, ys)]
    for i in range(1, len(pts)):
        c.line(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1])

    # ── 数据点（散点） ──
    c.setFillColor(colors.HexColor("#1976d2"))
    c.setStrokeColor(colors.HexColor("#0d47a1"))
    c.setLineWidth(0.6)
    for px, py in pts:
        c.ellipse(px - dot_r, py - dot_r, px + dot_r, py + dot_r, fill=1, stroke=1)

    c.save()
