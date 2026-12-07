"""文字版 PDF：PyMuPDF span 级解析，输出 M0 材料契约字段。

用法：
    python pdf_parser.py <input.pdf> [--out <result.json>] [--emit-injection-warning]

依赖：pymupdf（pip install pymupdf）。依赖缺失时以退出码 2 退出并打印安装提示，不猜字。
只读输入文件；输出仅写 --out 指定路径（默认 stdout）。不联网、不起子进程。
"""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

import rules


def is_scan_page(page) -> bool:
    return len(page.get_text().strip()) == 0 and len(page.get_images()) > 0


def analyze(path: str) -> dict:
    if fitz is None:
        raise RuntimeError("MISSING_DEP:pymupdf — 请 pip install pymupdf 后重试")
    doc = fitz.open(path)
    spans = []
    for pno, page in enumerate(doc, 1):
        if is_scan_page(page):
            continue
        data = page.get_text("dict")
        for block in data.get("blocks", []):
            for line in block.get("lines", []):
                for sp in line.get("spans", []):
                    text = sp.get("text", "")
                    if not text.strip():
                        continue
                    color = sp.get("color", 0)
                    font = sp.get("font", "")
                    size = sp.get("size", 0)
                    spans.append({
                        "text": text, "color": color, "font": font,
                        "size": size, "bbox": sp.get("bbox"),
                        "flags": sp.get("flags", 0),
                        "page": pno,
                    })
    total = len(spans)
    freq = Counter(s["color"] for s in spans)
    dominant = rules.dominant_color(freq, total)
    base_size = sorted(s["size"] for s in spans)[total // 2] if total else 0
    out = []
    for s in spans:
        emph = rules.is_emphasis_color(s["color"], freq[s["color"]], total, dominant)
        bold = rules.is_bold(s["font"], s.get("flags", 0))
        sym = rules.is_symbol(s["text"])
        large = s["size"] > base_size * 1.25 if base_size else False
        heading = s["text"].strip().startswith(("第", "Chapter"))
        level = rules.fold_level(emphasis_color=emph, bold=bold,
                                 has_symbol=sym, large_font=large,
                                 underline=False, highlight=False,
                                 is_heading=heading)
        out.append({
            "原文": s["text"],
            "重点等级": level,
            "页码": f"课件 p.{s['page']}",
            "重点信号": rules.emphasis_signals(
                emphasis_color=emph, bold=bold, has_symbol=sym,
                large_font=large, is_heading=heading),
            "多重强调": rules.double_emphasis(emph, bold),
            "纯红": rules.color_is_red(s["color"]),
            "颜色": f"#{s['color']:06X}",
        })
    return {"file": Path(path).name, "span_count": total, "material": out}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out")
    ap.add_argument("--emit-injection-warning", action="store_true")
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
