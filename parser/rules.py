"""颜色/粗体/字号/符号到重点等级的映射规则。

集中放一处，便于校准。只依赖标准库。
"""
from __future__ import annotations

DEFAULT_COLORS = {0x000000, 0xFFFFFF}
# 低强调基准：出现频次低于 5% span 的强调色才算标记
EMPHASIS_RATIO = 0.05
RED_HINTS = ("FF0000", "E24B4A", "FF3333", "D0021B")
BOLD_HINTS = ("bold", "Bold", "BOLD", "黑体", "BoldMT")
SYMBOLS = ("★", "※", "△", "☆", "●", "◆")

# 主题色示例（频次高，不判标记）——来自真实文件校准
THEME_COLORS = {0x12414A: 530, 0x1C6B73: 499}


def is_default_color(rgb: int) -> bool:
    return rgb in DEFAULT_COLORS


def is_emphasis_color(rgb: int, freq: int, total: int) -> bool:
    """非默认色且出现频次低于 5% 才算强调。主题色不判。"""
    if rgb in DEFAULT_COLORS or rgb in THEME_COLORS:
        return False
    if total <= 0:
        return False
    return freq / total < EMPHASIS_RATIO


def color_is_red(rgb: int) -> bool:
    hexs = f"{rgb:06X}"
    return any(h in hexs for h in RED_HINTS)


def is_bold(font_name: str) -> bool:
    return any(h in (font_name or "") for h in BOLD_HINTS)


def is_symbol(text: str) -> bool:
    return any(s in (text or "") for s in SYMBOLS)


def fold_level(*, emphasis_color: bool = False, bold: bool = False,
               large_font: bool = False, has_symbol: bool = False,
               is_heading: bool = False) -> str:
    """四级识别折叠成内核三档。绝不让一级/二级等字样外泄。"""
    if emphasis_color or bold or has_symbol or (large_font and not is_heading):
        return "老师视觉标记"
    if is_heading or large_font:
        return "标题层级"
    return "无标记"


def double_emphasis(emphasis_color: bool, bold: bool) -> bool:
    return emphasis_color and bold
