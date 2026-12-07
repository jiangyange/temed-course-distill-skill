"""PPTX：python-pptx run 级解析，输出 M0 材料契约字段。

用法：
    python pptx_parser.py <input.pptx> [--out <result.json>]

依赖：python-pptx（pip install python-pptx）。缺失时退出码 2，不猜字。
只读输入；输出仅写 --out（默认 stdout）。不联网、不起子进程。
"""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from pathlib import Path

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

import rules


def run_color(run):
    try:
        c = run.font.color
        if c is not None and c.type is not None and c.rgb is not None:
            return int(str(c.rgb), 16)
    except (AttributeError, ValueError, TypeError):
        pass
    return 0


def analyze(path: str) -> dict:
    if Presentation is None:
        raise RuntimeError("MISSING_DEP:python-pptx — 请 pip install python-pptx 后重试")
    prs = Presentation(path)
    cells = []
    for sno, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if not getattr(shape, "has_text_frame", False):
                continue
            for para in shape.text_frame.paragraphs:
                for run in para.runs:
                    t = run.text or ""
                    if not t.strip():
                        continue
                    bold = rules.is_bold(run.font.name or "",
                                         16 if run.font.bold else 0)
                    size_pt = run.font.size.pt if run.font.size else 0
                    # 标题档：PPT 标题占位符，或与 PDF 解析器一致的「第/Chapter」开头
                    try:
                        is_title = slide.shapes.title is shape
                    except (AttributeError, ValueError):
                        is_title = False
                    heading = is_title or t.strip().startswith(("第", "Chapter"))
                    cells.append({
                        "text": t, "color": run_color(run), "bold": bold,
                        "underline": bool(run.font.underline),
                        "size": size_pt, "page": sno,
                        "heading": heading,
                    })
    total = len(cells)
    freq = Counter(c["color"] for c in cells)
    dominant = rules.dominant_color(freq, total)
    sizes = sorted(c["size"] for c in cells if c["size"])
    base = sizes[len(sizes) // 2] if sizes else 0
    out = []
    for c in cells:
        emph = rules.is_emphasis_color(c["color"], freq[c["color"]], total, dominant)
        large = c["size"] > base * 1.25 if base else False
        sym = rules.is_symbol(c["text"])
        level = rules.fold_level(emphasis_color=emph, bold=c["bold"],
                                 has_symbol=sym, underline=c["underline"],
                                 large_font=large, is_heading=c["heading"])
        out.append({
            "原文": c["text"], "重点等级": level,
            "页码": f"课件 p.{c['page']}",
            "重点信号": rules.emphasis_signals(
                emphasis_color=emph, bold=c["bold"], has_symbol=sym,
                underline=c["underline"], large_font=large,
                is_heading=c["heading"]),
            "多重强调": rules.double_emphasis(emph, c["bold"], c["underline"]),
            "纯红": rules.color_is_red(c["color"]),
            "颜色": f"#{c['color']:06X}",
        })
    return {"file": Path(path).name, "run_count": total, "material": out}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out")
    args = ap.parse_args()
    try:
        result = analyze(args.input)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 2
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
