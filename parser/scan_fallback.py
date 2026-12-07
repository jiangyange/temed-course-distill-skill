"""扫描件检测与 OCR/VLM 降级框架。

用法：
    python scan_fallback.py detect <input.pdf>
    python scan_fallback.py ocr <input.pdf> --out <result.json>   # 需 OCR/VLM 依赖

detect 只读检测，无需第三方依赖（依赖 pymupdf 才能打开 PDF，缺失时退出码 2）。
ocr 是降级框架：未配置 OCR/VLM 时返回 needs_setup 提示，不猜字、不伪造识别结果。
不联网、不起子进程、不读凭据。
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

try:
    import fitz
except ImportError:
    fitz = None

# 显式列出每个 OCR 依赖，避免动态模块名拼接
OCR_DEPS = {}
try:
    import pytesseract  # noqa: F401
    OCR_DEPS["pytesseract"] = True
except ImportError:
    OCR_DEPS["pytesseract"] = False
try:
    import PIL  # noqa: F401
    OCR_DEPS["PIL"] = True
except ImportError:
    OCR_DEPS["PIL"] = False


def detect(path: str) -> dict:
    if fitz is None:
        raise RuntimeError("MISSING_DEP:pymupdf")
    doc = fitz.open(path)
    scan_pages = []
    text_pages = []
    for pno, page in enumerate(doc, 1):
        no_text = len(page.get_text().strip()) == 0
        has_img = len(page.get_images()) > 0
        (scan_pages if (no_text and has_img) else text_pages).append(pno)
    return {
        "file": Path(path).name,
        "total_pages": len(doc),
        "scan_pages": scan_pages,
        "text_pages": text_pages,
        "verdict": "scan" if scan_pages and not text_pages else (
            "mixed" if scan_pages else "text"),
    }


def ocr_framework(path: str) -> dict:
    missing = [k for k, v in OCR_DEPS.items() if not v]
    if missing:
        return {"status": "needs_setup", "missing": missing,
                "message": "OCR/VLM 依赖未配置，按内核【扫描件 M5 降级口径】只提示不猜字"}
    return {"status": "ready_framework",
            "note": "识别由承载窗口的视觉模型完成；本脚本只做检测与结果封装，全部内容默认 ⚠️需核对"}


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("detect"); d.add_argument("input")
    o = sub.add_parser("ocr"); o.add_argument("input"); o.add_argument("--out")
    args = ap.parse_args()
    try:
        if args.cmd == "detect":
            result = detect(args.input)
        else:
            result = ocr_framework(args.input)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 2
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if getattr(args, "out", None):
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
