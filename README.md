# 一户一表生成器市场

> 银行合作营销明白纸（一户一表）单页 A4 竖向 PDF 生成器，数据驱动，可换银行复用。

## 收录技能

### 一户一表生成器（`一户一表生成器`）

将银行合作营销明白纸 Excel 文件（通常含 5 个 Sheet）转换为**一张 A4 竖向（portrait）PDF 页面**（210mm × 297mm），所有内容容纳在单页内。采用现代卡片式「一户一表」：信息完整、字号清晰、图表大而清楚、留白合理。

- 管线：新 Excel → `extract_excel.py` 导出单元格 → 按 `references/briefing_schema.md` 映射成 `briefing.json`（唯一数据契约）→ `build_pdf.py` 用 matplotlib 预渲染图表、`base64` 嵌入 HTML、系统 Edge 无头打印成 PDF。
- 版式 / 配色 / 字号已锁定，换银行只换 `briefing.json`，外观完全不变。
- 触发词：营销明白纸、银行合作、生成pdf、制作明白纸、excel转pdf、明白纸pdf、单页pdf、一户一表。

## 如何使用（订阅本市场）

1. 打开 WorkBuddy，进入**技能中心 / 添加市场**。
2. 在输入框中填写：

```
maomaomao710/yihuyibiao-marketplace
```

3. 点击「提交」，即可订阅市场内的全部技能。
4. 订阅后在技能列表中找到「一户一表生成器」，按需调用。

## 更新同步

- 本市场为自定义（第三方）市场，**自动更新默认关闭**。订阅者如需自动获取最新版，请在市场设置中「启用自动更新」。
- 也可随时手动同步：技能中心 → 点击「立即同步」或 `/plugin marketplace update <市场名>`。
- 若订阅者对技能做了本地修改，系统不会自动覆盖其改动。

## 目录结构

```
yihuyibiao-marketplace/
├── .codebuddy-plugin/
│   └── marketplace.json        # 市场与技能清单配置
├── excel-briefing-generator/   # 技能本体（一户一表生成器）
│   ├── SKILL.md
│   ├── scripts/
│   ├── references/
│   └── assets/
├── README.md
└── .gitignore
```
