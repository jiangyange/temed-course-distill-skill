# Changelog

## 1.0.0 — 2026-12-07

首个公开发布版本。

- 内核：逐字收录 L1 课件蒸馏提示词 v2.1.12 复制块（第 20–253 行），七池题源编号、状态位、三档标记、M3 预比对基线、材料防注入规则全部保留。
- 新增：`parser/` 材料解析层，PyMuPDF span 级 / python-pptx run 级读取颜色、粗体、字号、页码；扫描件检测与 OCR/VLM 降级框架；颜色映射集中到 `rules.py`。
- 新增：`references/` 四份技术层与速查文档，按需加载。
- 文档：README 作品集、USER_GUIDE、EVIDENCE、SELFTEST。

内核与 L1 v2.1.12 逐字一致是本次最高优先级约束；技术层只备料，不改写内核。
