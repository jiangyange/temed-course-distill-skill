#!/usr/bin/env python3
"""把 M0 复习稿 Markdown 转成 .docx。

只用 Python 标准库，不依赖 python-docx / pandoc / 网络。
支持：标题 h1-h4、段落、加粗、斜体、行内代码、无序/有序列表、
引用块、水平线、Markdown 表格、全角竖线分隔的锚点清单行、代码块。

用法：
    python export_docx.py 复习包.md --out 复习包.docx
"""
from __future__ import annotations

import argparse
import datetime
import html
import re
import sys
import zipfile
from pathlib import Path

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")
HEADING = re.compile(r"^(#{1,4})\s+(.*)$")
LIST = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
FULLWIDTH_SEP = "｜"


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def run(text: str, *, bold: bool = False, italic: bool = False,
        mono: bool = False) -> str:
    props = []
    if bold:
        props.append("<w:b/>")
    if italic:
        props.append("<w:i/>")
    if mono:
        props.append('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:eastAsia="DengXian"/>')
    rpr = "<w:rPr>" + "".join(props) + "</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'


def inline_runs(text: str) -> str:
    parts = [p for p in INLINE.split(text) if p != ""]
    if not parts:
        return run("")
    out = []
    for part in parts:
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append(run(part[2:-2], bold=True))
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append(run(part[1:-1], mono=True))
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(run(part[1:-1], italic=True))
        else:
            out.append(run(part))
    return "".join(out)


def para(text: str, *, style: str | None = None, indent: int = 0) -> str:
    bits = []
    if style:
        bits.append(f'<w:pStyle w:val="{style}"/>')
    if indent:
        bits.append(f'<w:ind w:left="{int(indent) * 360}"/>')
    ppr = "<w:pPr>" + "".join(bits) + "</w:pPr>" if bits else ""
    return f"<w:p>{ppr}{inline_runs(text)}</w:p>"


def table(rows: list[list[str]]) -> str:
    widths = [max(1, min(9000, int(9000 / max(1, len(rows[0]))))) for _ in rows[0]]
    out = [
        '<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/>'
        '<w:tblW w:w="0" w:type="auto"/>'
        '<w:tblLayout w:type="fixed"/></w:tblPr>'
    ]
    for row in rows:
        out.append("<w:tr>")
        for idx, cell in enumerate(row):
            width = widths[idx] if idx < len(widths) else widths[-1]
            out.append(f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>'
                       + para(cell) + "</w:tc>")
        out.append("</w:tr>")
    out.append("</w:tbl>")
    return "".join(out)


def split_cells(line: str, sep: str) -> list[str]:
    return [c.strip() for c in line.strip().strip(sep).split(sep)]


def is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c) for c in cells)


def md_to_body(md: str) -> str:
    lines = md.splitlines()
    body: list[str] = []
    i = 0
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if not s:
            i += 1
            continue

        if s.startswith("```"):
            i += 1
            block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            for line in block:
                body.append('<w:p><w:r><w:rPr>'
                            '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:eastAsia="DengXian"/>'
                            '</w:rPr><w:t xml:space="preserve">' + esc(line) + "</w:t></w:r></w:p>")
            continue

        m = HEADING.match(s)
        if m:
            level = min(4, len(m.group(1)))
            body.append(para(m.group(2), style=f"Heading{level}"))
            i += 1
            continue

        if s in ("---", "***", "___"):
            body.append('<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" '
                        'w:space="1" w:color="auto"/></w:pBdr></w:pPr></w:p>')
            i += 1
            continue

        if s.startswith("> "):
            body.append(para(s[2:], style="Quote"))
            i += 1
            continue

        if s.startswith("|") and s.endswith("|") and len(s) > 2:
            rows = []
            while i < len(lines):
                cur = lines[i].strip()
                if not (cur.startswith("|") and cur.endswith("|") and len(cur) > 2):
                    break
                cells = split_cells(cur, "|")
                if not is_separator_row(cells):
                    rows.append(cells)
                i += 1
            if rows:
                body.append(table(rows))
            continue

        # 全角竖线行：锚点清单 / 冲突清单才做表格。
        # 守卫一：加粗标题行（**S01｜…｜课件 p.1**）是段落，不是表格。
        # 守卫二：清单行至少 2 个分隔符，避免把普通句子里的一个 ｜ 切成两格。
        if (FULLWIDTH_SEP in s
                and not (s.startswith("**") and s.endswith("**"))
                and s.count(FULLWIDTH_SEP) >= 2):
            rows = []
            while i < len(lines):
                cur = lines[i].strip()
                if (FULLWIDTH_SEP not in cur
                        or (cur.startswith("**") and cur.endswith("**"))
                        or cur.count(FULLWIDTH_SEP) < 2):
                    break
                rows.append([c.strip() for c in cur.split(FULLWIDTH_SEP)])
                i += 1
            body.append(table(rows))
            continue

        m = LIST.match(raw)
        if m:
            indent = len(m.group(1)) // 2
            marker = m.group(2)
            style = "ListBullet" if marker in ("-", "*", "+") else "ListNumber"
            body.append(para(m.group(3), style=style, indent=indent))
            i += 1
            continue

        body.append(para(s))
        i += 1

    return "".join(body)


def content_types() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        "</Types>"
    )


def root_rels() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
        "</Relationships>"
    )


def doc_rels() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )


def styles_xml() -> str:
    base_fonts = (
        '<w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="SimSun" w:cs="Calibri"/>'
        '<w:sz w:val="21"/><w:szCs w:val="21"/>'
        "</w:rPr></w:rPrDefault></w:docDefaults>"
    )

    def style(sid: str, name: str, *, size: int = 21, bold: bool = False,
              color: str | None = None, before: int = 0, after: int = 120) -> str:
        rpr = "<w:rPr>" + ("<w:b/>" if bold else "")
        if color:
            rpr += f'<w:color w:val="{color}"/>'
        rpr += f'<w:sz w:val="{size}"/></w:rPr>'
        ppr = (f'<w:pPr><w:spacing w:before="{before}" w:after="{after}"/>'
               '<w:keepNext/></w:pPr>')
        return (f'<w:style w:type="paragraph" w:styleId="{sid}">'
                f'<w:name w:val="{name}"/><w:basedOn w:val="Normal"/>'
                f"{ppr}{rpr}</w:style>")

    headings = "".join(
        style(f"Heading{n}", f"heading {n}", size=size, bold=True,
              color=color, before=240, after=120)
        for n, size, color in ((1, 36, "1F3864"), (2, 30, "2E5496"),
                               (3, 26, "2E5496"), (4, 22, "404040"))
    )
    other = (
        style("Quote", "Quote", size=21, color="595959")
        + style("ListBullet", "List Bullet", size=21)
        + style("ListNumber", "List Number", size=21)
        + '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
          '<w:name w:val="Normal"/>'
          '<w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr>'
          '</w:style>'
    )
    borders = "".join(
        f'<w:{edge} w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>'
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV")
    )
    table_style = (
        '<w:style w:type="table" w:styleId="TableGrid">'
        '<w:name w:val="Table Grid"/>'
        '<w:tblPr><w:tblBorders>' + borders + "</w:tblBorders></w:tblPr>"
        "</w:style>"
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:styles xmlns:w="{W}">{base_fonts}{other}{headings}{table_style}</w:styles>'
    )


def document_xml(body: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W}"><w:body>{body}'
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
        'w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
        "</w:body></w:document>"
    )


def core_xml(title: str) -> str:
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties '
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{esc(title)}</dc:title>"
        "<dc:creator>课件蒸馏 Skill</dc:creator>"
        "<cp:lastModifiedBy>课件蒸馏 Skill</cp:lastModifiedBy>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{esc(now)}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{esc(now)}</dcterms:modified>'
        "</cp:coreProperties>"
    )


def app_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        "<Application>课件蒸馏 Skill (stdlib docx writer)</Application>"
        "</Properties>"
    )


def build(src: Path, out: Path, title: str) -> int:
    if not src.is_file():
        raise FileNotFoundError(f"输入文件不存在：{src}")
    if out.suffix.lower() != ".docx":
        raise ValueError("输出文件名必须以 .docx 结尾")
    md = src.read_text(encoding="utf-8")
    if not md.strip():
        raise ValueError("输入文件为空，拒绝生成空白 docx")
    body = md_to_body(md)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types())
        z.writestr("_rels/.rels", root_rels())
        z.writestr("docProps/core.xml", core_xml(title))
        z.writestr("docProps/app.xml", app_xml())
        z.writestr("word/_rels/document.xml.rels", doc_rels())
        z.writestr("word/styles.xml", styles_xml())
        z.writestr("word/document.xml", document_xml(body))
    with zipfile.ZipFile(out) as z:
        bad = z.testzip()
        if bad:
            raise OSError(f"zip 校验失败：{bad}")
        names = set(z.namelist())
        required = {"[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml"}
        if not required.issubset(names):
            raise OSError("docx 包结构不完整")
    return len(body)


def main() -> int:
    ap = argparse.ArgumentParser(description="M0 复习稿 Markdown → .docx（零依赖）")
    ap.add_argument("input", help="复习稿 Markdown 文件路径")
    ap.add_argument("--out", required=True, help="输出 .docx 路径")
    ap.add_argument("--title", default=None, help="文档标题（写入文档属性）")
    args = ap.parse_args()
    src = Path(args.input)
    out = Path(args.out)
    title = args.title or out.stem
    try:
        body_len = build(src, out, title)
    except Exception as exc:
        print(f"导出失败：{exc}", file=sys.stderr)
        return 1
    print(f"已生成：{out.resolve()}")
    print(f"文件大小：{out.stat().st_size} bytes；正文 XML：{body_len} chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
