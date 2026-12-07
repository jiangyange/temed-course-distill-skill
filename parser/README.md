# parser/ — 材料解析层

只做一件事：把课件文件读成 M0 能用的结构化材料。不联网、不判题、不写状态。

## 安装依赖

```bash
pip install pymupdf python-pptx
# 扫描件 OCR 降级另需：pip install pillow pytesseract（还需系统 tesseract）
```

Python 3.10+。依赖全部缺失时脚本以退出码 2 退出并打印安装提示，不猜字。

## 运行

```bash
python parser/pdf_parser.py  课件.pdf --out material.json
python parser/pptx_parser.py 课件.pptx --out material.json
python parser/scan_fallback.py detect 课件.pdf
python parser/scan_fallback.py ocr 课件.pdf --out ocr.json
python parser/split_batches.py material.json --out-dir ./batches   # 大体量课件输入侧分批
```

## 大体量课件：输入侧分批

内核的【体量预判／分批协议】管输出侧；模型若在读完材料前就被截断，属于输入侧问题，用 `split_batches.py` 解决：

```bash
python parser/split_batches.py material.json --out-dir ./batches \
  --max-chars 3000 --max-items 25
```

- 按条目顺序切批，任一上限将超即切，**不切开一条完整原文**；单条超上限时独占一批。
- 每批输出 `batch-01.json`…，带 `batch / total_batches / item_count / char_count / hint`。
- 学生一次只交一批给内核，回【加载下一批材料】再交下一批；各批共用同一 S 编号池与七类题源游标（内核【编号游标】跨批连续）。
- 默认阈值对齐内核单批上限（≤3500 字）留余量。实测 120 页/840 条 → 34 批，见 `EVIDENCE.md` E7。

## 输出字段

每条材料含 `原文 / 重点等级（三档）/ 页码`，附 `双重强调 / 纯红 / 颜色` 供核对。**重点等级只取 `老师视觉标记 / 标题层级 / 无标记`**，四级识别（红/粗/字号/符号）在 `rules.py` 里折叠成三档。

## 降级

| 情况 | 行为 |
|---|---|
| 解析依赖未装 | 退出码 2 + 安装提示；窗口自身能读样式时直接把文件交内核 |
| 扫描件无文字层 | `scan_fallback.py` 判 scan；全部内容 ⚠️需核对；内核走【扫描件 M5 降级口径】 |
| OCR/VLM 未配置 | `status: needs_setup`，只提示不猜字 |
| 页码缺失 | 无页码按页序标 `课件 p.N`，仍无则 `课件 p.?`，严禁编造 |

## 校准与实测状态

颜色/重点等级判据在 `rules.py`，对齐内核 L38 的四类标记：

1. **异色**：任何跟正文主色不一样、且属少数派的颜色都算——标红、标蓝、标绿、标紫都判；不写死 hex、不只认红。正文主色（占比 ≥40%）与大宗色（≥25%）不判，其余非默认色占比 <20% 即判重点。红系仍直通。
2. **加粗**：字体名含 Bold/黑体，或 PDF flags 加粗位。
3. **符号**：★ ※ △ ☆ ● ◆ ▲ ■ 等。
4. **下划线 / 高亮**：PPTX 读 run 下划线；高亮底色字段按窗口能力降级。

四类任一命中即 `老师视觉标记`，输出 `重点信号`（命中的信号列表）与 `多重强调` 字段供核对。"是不是真重点"由内核按规则判定，解析层只穷尽提取信号、不自行扩写补标。

2026-12-07 已装 pymupdf 2.2 / python-pptx 1.0.2 / pillow 13.0.0，用真实生成的 PPTX/PDF 跑通解析层、四类信号识别与输入侧分批，结果与回归见 `EVIDENCE.md` E6/E7/E8。扫描件 OCR 质量仍需系统 tesseract，未做真实扫描件验证。
