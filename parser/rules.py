"""颜色/粗体/符号/下划线/高亮/字号 → 重点等级的映射规则。

对齐内核 L38【视觉标记检索 · 输入协议】的四类老师标记：
  文字颜色（非默认色，标红/标蓝等）｜加粗｜★※△☆ 等符号｜下划线与高亮底色
四类任一命中即为「老师视觉标记」。集中放一处便于校准，只依赖标准库。
"""
from __future__ import annotations

from collections import Counter

DEFAULT_COLORS = {0x000000, 0xFFFFFF}
# 异色判定：相对主色（正文基色）的少数派。阈值放宽，宁可多标让下游核，
# 也不要漏掉老师只标一两处的重点。
EMPHASIS_RATIO = 0.20      # 某色占全文比例低于此值 → 少数派强调色
DOMINANT_MIN = 0.40        # 占比高于此值且为最多 → 正文主色，不判标记
BULK_RATIO = 0.25          # 占比高于此值的大宗色（模板色／正文变体）不判标记
RED_HINTS = ("FF0000", "E24B4A", "FF3333", "D0021B")
BOLD_HINTS = ("bold", "Bold", "BOLD", "黑体", "BoldMT", "Heiti", "SimHei")
SYMBOLS = ("★", "※", "△", "☆", "●", "◆", "▲", "■", "★", "✦", "✱")


def is_default_color(rgb: int) -> bool:
    return rgb in DEFAULT_COLORS


def color_is_red(rgb: int) -> bool:
    hexs = f"{rgb:06X}"
    return any(h in hexs for h in RED_HINTS)


def dominant_color(freq: Counter, total: int) -> int | None:
    """返回正文主色（出现最多的颜色，且占比够高）。"""
    if not freq or total <= 0:
        return None
    rgb, n = freq.most_common(1)[0]
    return rgb if n / total >= DOMINANT_MIN else None


def is_emphasis_color(rgb: int, freq: int, total: int,
                      dominant: int | None = None) -> bool:
    """异色判定：凡是"跟正文主色不一样、且属少数派"的颜色都算重点。

    不再写死主题色 hex，也不只认红色——老师用蓝、绿、紫标重点同样算。
    规则：① 默认黑白不判；② 已知红系直通；③ 正文主色不判；
    ④ 其余非默认色只要占全文比例低于 EMPHASIS_RATIO 即判强调。
    这样换任何模板、任何标记色都成立，高频主题色自动落在主色上被排除。
    """
    if rgb in DEFAULT_COLORS:
        return False
    if color_is_red(rgb):
        return True
    if total <= 0:
        return False
    if dominant is not None and rgb == dominant:
        return False
    ratio = freq / total
    if ratio >= BULK_RATIO:
        return False
    return ratio < EMPHASIS_RATIO


def is_bold(font_name: str, flags: int = 0) -> bool:
    """字体名含 bold/黑体，或 PyMuPDF flags 的加粗位（bit 4）。"""
    if any(h in (font_name or "") for h in BOLD_HINTS):
        return True
    return bool(flags & 16)


def is_symbol(text: str) -> bool:
    return any(s in (text or "") for s in SYMBOLS)


def emphasis_signals(*, emphasis_color: bool = False, bold: bool = False,
                     has_symbol: bool = False, underline: bool = False,
                     highlight: bool = False, large_font: bool = False,
                     is_heading: bool = False) -> list[str]:
    """列出命中的标记信号，供下游核对"到底是不是重点"。"""
    sig = []
    if emphasis_color:
        sig.append("异色")
    if bold:
        sig.append("加粗")
    if has_symbol:
        sig.append("符号")
    if underline:
        sig.append("下划线")
    if highlight:
        sig.append("高亮")
    if large_font and not is_heading:
        sig.append("大字号")
    return sig


def fold_level(*, emphasis_color: bool = False, bold: bool = False,
               large_font: bool = False, has_symbol: bool = False,
               underline: bool = False, highlight: bool = False,
               is_heading: bool = False) -> str:
    """四类信号任一命中即「老师视觉标记」，折叠成内核三档。"""
    if (emphasis_color or bold or has_symbol or underline or highlight
            or (large_font and not is_heading)):
        return "老师视觉标记"
    if is_heading or large_font:
        return "标题层级"
    return "无标记"


def double_emphasis(emphasis_color: bool, bold: bool,
                    underline: bool = False, highlight: bool = False) -> bool:
    """两种及以上标记同时命中即多重强调。"""
    return sum([emphasis_color, bold, underline, highlight]) >= 2
