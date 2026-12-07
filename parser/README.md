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
```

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

颜色/重点等级判据在 `rules.py`：主题青 `#12414A`/`#1C6B73` 不判标记，纯红 `#FF0000` 判标记。交稿环境的 Python 未安装上述第三方依赖，**解析脚本未做真实文件实测**，仅完成静态预检与语法自检；真实输出示例见 EVIDENCE.md 的作者自测记录。
