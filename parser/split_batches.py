"""输入侧分批：把大课件的解析材料按字数/条数切成多批，逐批喂给模型。

解决的问题：内核已有输出侧分批（体量预判、切批、编号游标），但学生把
整份长 PPT 一次性上传时，模型可能在读完之前就被截断——这是输入侧问题，
内核规则管不到。本工具在解析之后、交给内核之前，把材料切成多份，
每份都带页码与重点等级，学生一次只交一批。

用法：
    python split_batches.py material.json --out-dir ./batches
    python split_batches.py material.json --out-dir ./batches --max-chars 3000 --max-items 25

参数：
    --max-chars   每批正文估算上限（默认 3000，对齐内核单批 3500 留余量）
    --max-items   每批条目上限（默认 25，对齐内核单批上限）
    --out-dir     输出目录，逐个写 batch-01.json、batch-02.json …

切批只按条目边界切，不切开一条完整原文；每批独立带文件来源与批号。
不联网、不起子进程、不判题、不写状态位。
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

DEFAULTS = {"max_chars": 3000, "max_items": 25}


def split(material: list, max_chars: int, max_items: int) -> list[list]:
    """按条目顺序切批：任一上限将超即在此切，绝不切开单条。"""
    batches, cur, chars = [], [], 0
    for item in material:
        n = len(item.get("原文", ""))
        if cur and (len(cur) >= max_items or chars + n > max_chars):
            batches.append(cur)
            cur, chars = [], 0
        cur.append(item)
        chars += n
    if cur:
        batches.append(cur)
    return batches


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="pdf_parser/pptx_parser 输出的 material JSON")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--max-chars", type=int, default=DEFAULTS["max_chars"])
    ap.add_argument("--max-items", type=int, default=DEFAULTS["max_items"])
    args = ap.parse_args()

    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"读取材料失败：{e}", file=sys.stderr)
        return 2

    material = data.get("material")
    if not isinstance(material, list):
        print("材料格式不对：缺少 material 数组", file=sys.stderr)
        return 2

    batches = split(material, args.max_chars, args.max_items)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for i, batch in enumerate(batches, 1):
        payload = {
            "file": data.get("file", ""),
            "batch": i,
            "total_batches": len(batches),
            "item_count": len(batch),
            "char_count": sum(len(m.get("原文", "")) for m in batch),
            "hint": (
                f"这是第 {i}/{len(batches)} 批材料。逐批交给内核，"
                "用【加载下一批材料】推进；各批共用同一 S 编号池与编号游标。"
            ),
            "material": batch,
        }
        (out_dir / f"batch-{i:02d}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(f"共 {len(material)} 条 → {len(batches)} 批，写入 {out_dir}")
    for i, b in enumerate(batches, 1):
        def page_num(p):
            digits = "".join(c for c in p if c.isdigit())
            return int(digits) if digits else 0
        pages = sorted({m.get("页码", "?") for m in b}, key=page_num)
        print(f"  batch-{i:02d}: {len(b)} 条 / "
              f"{sum(len(m.get('原文','')) for m in b)} 字 / 页码 {pages[0]}–{pages[-1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
