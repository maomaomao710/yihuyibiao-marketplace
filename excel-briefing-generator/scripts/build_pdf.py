# -*- coding: utf-8 -*-
"""
通用版：银行合作营销明白纸 单页 A4 竖向 PDF 生成器（数据驱动）。

读取一份「数据契约」briefing.json（schema 见 references/briefing_schema.md），
渲染成一张 210mm×297mm 的 A4 竖向 PDF。所有内容（含银行名称、评级、授信、
业务表、策略文本、图表数据）均来自 briefing.json，脚本本身不写死任何银行数据。

用法：
  python build_pdf.py --data briefing.example.json
  python build_pdf.py --data briefing.json --out 招商银行银银合作营销明白纸

特性：
- 图表由 matplotlib 预渲染为 PNG（base64 嵌入），避免 Edge --print-to-pdf 压扁 canvas 的 bug。
- 自动版本号：目标 PDF 被占用时输出 _vN.pdf。
- 同时输出一份 _A4.html 便于肉眼检查排版。
"""
import json, os, subprocess, sys, base64, io, argparse

# Keep matplotlib cache inside the script dir so it never touches blocked global paths
os.environ.setdefault('MPLCONFIGDIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), '.mpl_cache'))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EDGE_PATH = r'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
VENV_PYTHON = r'C:/Users/13919/.workbuddy/binaries/python/envs/default/Scripts/python.exe'

# Auto-switch to venv if matplotlib is not available in current interpreter
if sys.executable.lower() != VENV_PYTHON.lower():
    try:
        import matplotlib
    except ImportError:
        print(f"Switching to venv python: {VENV_PYTHON}")
        os.execv(VENV_PYTHON, [VENV_PYTHON, __file__] + sys.argv[1:])

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
plt.rcParams['axes.unicode_minus'] = False


# ---------- formatting helpers ----------
def yi_yi(v):
    try:
        return f"{float(v):,.2f}"
    except Exception:
        return "—"

def yi_wan(v):
    try:
        return f"{float(v) / 10000:,.2f}"
    except Exception:
        return "—"

def pp(v):
    try:
        v = float(v)
    except Exception:
        return "持平"
    if abs(v) < 1e-9:
        return "持平"
    return ("+" if v > 0 else "") + f"{v:.2f}"

def core_cell(y):
    try:
        y = float(y)
    except Exception:
        return '—'
    if abs(y) < 0.005:
        return '<span class="down">持平</span>'
    arr = "+" if y > 0 else ""
    cls = "up" if y > 0 else "down"
    return f'<span class="{cls}">{arr}{y:.2f}%</span>'

def reg_cell(p):
    try:
        p = float(p)
    except Exception:
        return '—'
    if abs(p) < 1e-9:
        return '持平'
    cls = "up" if p > 0 else "down"
    return f'<span class="{cls}">{pp(p)}pp</span>'

def bus_cell(y):
    try:
        y = float(y)
    except Exception:
        return '<td class="nr">—</td>'
    if abs(y) < 0.005:
        return '<td class="nr">持平</td>'
    arr = "↑" if y > 0 else "↓"
    cls = "up" if y > 0 else "down"
    return f'<td class="nr"><span class="{cls}">{arr}{abs(y):.2f}%</span></td>'


def fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=200, bbox_inches='tight', pad_inches=0.15)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def to_li(text, tag='li'):
    text = (text or '').strip()
    if text and len(text) > 2 and text[0].isdigit() and text[1] in ('.', '、', ')'):
        text = text[2:].strip()
    return f'<{tag}>{text}</{tag}>'


# ---------- load data contract ----------
def load_briefing(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


# ---------- charts ----------
def make_rank_radar(ranks):
    nb = ranks.get('nb', 12)
    nb_total = ranks.get('nb_total', nb)
    pool = ranks.get('pool', '股份制银行')
    missing = ranks.get('missing', [])
    labels = ['总资产', '营业收入', '净利润', '不良贷款率', '拨备覆盖率', '资本充足率']
    keys = ['R_TA', 'R_REV', 'R_NET', 'R_NPL', 'R_PROV', 'R_CAR']
    values = [ranks.get(k, nb) for k in keys]
    plot_vals = [nb + 1 - v for v in values]
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    plot_vals = plot_vals + plot_vals[:1]
    angles += angles[:1]
    fig, ax = plt.subplots(figsize=(4.0, 4.0), subplot_kw=dict(polar=True))
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.plot(angles, plot_vals, 'o-', linewidth=2.2, color='#1e88e5', markersize=7,
            markerfacecolor='#1e88e5', markeredgecolor='white', markeredgewidth=1)
    ax.fill(angles, plot_vals, alpha=0.2, color='#1e88e5')
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels([f'{l}\n第{v}位' for l, v in zip(labels, values)], fontsize=15)
    ax.set_ylim(1, nb)
    ax.set_yticklabels([])
    fig.tight_layout()
    return fig_to_base64(fig), nb, pool, nb_total, missing


def make_pie(comp):
    labels = comp.get('labels', [])
    values = comp.get('values', [])
    note = comp.get('note', '')
    fig, ax = plt.subplots(figsize=(3.3, 3.3))
    wedges, texts, autotexts = ax.pie(
        values,
        colors=['#1e88e5', '#ff7043', '#66bb6a', '#ffca28', '#a78bfa', '#f472b6'],
        startangle=90, radius=0.95,
        autopct='%1.0f%%', pctdistance=0.72,
        wedgeprops=dict(linewidth=1.5, edgecolor='white'),
        textprops=dict(fontsize=11, color='white', fontweight='bold'))
    for autotext in autotexts:
        autotext.set_fontsize(11)
        autotext.set_color('white')
        autotext.set_fontweight('bold')
    ax.legend(wedges, labels, loc='center left', bbox_to_anchor=(0.98, 0.5),
              fontsize=11, frameon=False, handlelength=1.5, labelspacing=0.5)
    plt.subplots_adjust(bottom=0.08, right=0.78)
    return fig_to_base64(fig), note


def make_share_radar(shares):
    items = sorted(shares.items(), key=lambda x: -float(x[1]))
    labels = [k for k, v in items]
    values = [round(float(v), 2) for k, v in items]
    share_max = (int(max(values) // 5) + 1) * 5 if values else 5
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    values_plot = values + values[:1]
    angles += angles[:1]
    fig, ax = plt.subplots(figsize=(2.6, 2.6), subplot_kw=dict(polar=True))
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.plot(angles, values_plot, 'o-', linewidth=2, color='#e8610a', markersize=5,
            markerfacecolor='#e8610a', markeredgecolor='white', markeredgewidth=1)
    ax.fill(angles, values_plot, alpha=0.2, color='#e8610a')
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(0, share_max)
    ax.set_yticklabels([])
    return fig_to_base64(fig)


# ---------- business table ----------
def biz_table(items, section_name, base_label, current_label):
    groups = []
    for line, sub, cw, bw, y in items:
        if not groups or groups[-1][0] != line:
            groups.append([line, []])
        groups[-1][1].append((sub, bw, cw, y))
    body = ""
    for line, rows in groups:
        line_span = len(rows)
        for i, (sub, bw, cw, y) in enumerate(rows):
            body += "<tr>"
            if i == 0:
                body += f'<td class="cat" rowspan="{line_span}">{line}</td>'
            body += (f'<td class="sub">{sub}</td><td class="nr">{yi_wan(bw)}</td>'
                     f'<td class="nr">{yi_wan(cw)}</td>{bus_cell(y)}</tr>\n')
    return f'''<table class="biz-tbl">
<thead><tr><th colspan="5" class="section-head">{section_name}</th></tr>
<tr><th>业务条线</th><th>业务小类</th><th>{base_label}<br><span class="unit">(亿元)</span></th><th>{current_label}<br><span class="unit">(亿元)</span></th><th>同比增减</th></tr></thead>
<tbody>{body}</tbody>
</table>'''


# ---------- build ----------
def build(data, out_html, out_pdf):
    bank = data.get('bank', {})
    period = data.get('period', {})
    core = data.get('core', {})
    reg = data.get('regulatory', {})
    ranks = data.get('ranks', {})
    business = data.get('business', {})
    other_products = data.get('other_products', [])
    shares = data.get('shares', {})
    comp = data.get('comp', {})
    credit = data.get('credit', {})
    coop = data.get('coop', [])
    appeal = data.get('appeal', [])
    progress = data.get('progress', [])
    risk = data.get('risk', [])

    core_label = period.get('core_label', '2025年末')
    base_label = period.get('business_base', '2025年6月末')
    current_label = period.get('business_current', '2026年6月末')

    b64_rank, nb, pool, nb_total, missing = make_rank_radar(ranks)
    b64_pie, comp_note = make_pie(comp)
    b64_share = make_share_radar(shares)

    if missing:
        missing_str = '、'.join(missing)
        rank_note = f'注：同业排名共 {nb_total} 家{pool}（其中 {nb} 家有数据，{missing_str} 暂无数据），排名越靠前表现越优。'
    else:
        rank_note = f'注：同业排名共 {nb_total} 家{pool}，排名越靠前表现越优。'

    # ---------- business tables ----------
    asset_html = biz_table(business.get('asset', []), '资产业务', base_label, current_label)
    lia_html = biz_table(business.get('lia', []), '负债业务', base_label, current_label)
    inter_html = biz_table(business.get('inter', []), '中间业务', base_label, current_label)

    other_body = ""
    last_cat = None
    for cat, prod, status in other_products:
        other_body += "<tr>"
        if cat != last_cat:
            count = sum(1 for c, p, s in other_products if c == cat)
            other_body += f'<td class="cat" rowspan="{count}">{cat}</td>'
            last_cat = cat
        other_body += f'<td class="sub">{prod}</td><td class="nr">{status}</td></tr>\n'
    other_html = f'''<table class="biz-tbl other-tbl">
<thead><tr><th colspan="3" class="section-head">其他重点产品</th></tr>
<tr><th>业务条线</th><th>产品名称</th><th>状态/说明</th></tr></thead>
<tbody>{other_body}</tbody>
</table>'''

    # ---------- header ----------
    header = f'''<header class="header">
  <div class="header-left">
    <div class="main-title">{bank.get('name', '')}</div>
    <div class="sub-title">{bank.get('subtitle', '银银合作营销明白纸')}</div>
  </div>
  <div class="header-right">
    <span>客户简称：{bank.get('short', '')}</span>
    <span>类型：{bank.get('type', '')}</span>
    <span>层级：{bank.get('level', '')}</span>
    <span>主办：{bank.get('host', '')}</span>
  </div>
</header>'''

    # ---------- core ----------
    core_section = f'''<section class="sec core">
  <div class="sec-title">核心经营指标与同业对比</div>
  <div class="core-body">
    <div class="core-left">
      <div class="core-tables">
        <table class="data-tbl">
          <thead><tr><th class="title-cell" colspan="3">主要经营指标</th></tr><tr><th>指标</th><th>{core_label}（亿）</th><th>同比增减</th></tr></thead>
          <tbody>
            <tr><td>总资产</td><td class="nr">{yi_yi(core.get('TA'))}</td><td class="nr">{core_cell(core.get('TA_y'))}</td></tr>
            <tr><td>总负债</td><td class="nr">{yi_yi(core.get('TL'))}</td><td class="nr">{core_cell(core.get('TL_y'))}</td></tr>
            <tr><td>营业收入</td><td class="nr">{yi_yi(core.get('REV'))}</td><td class="nr">{core_cell(core.get('REV_y'))}</td></tr>
            <tr><td>归母净利润</td><td class="nr">{yi_yi(core.get('NET'))}</td><td class="nr">{core_cell(core.get('NET_y'))}</td></tr>
          </tbody>
        </table>
        <table class="data-tbl">
          <thead><tr><th class="title-cell" colspan="3">主要监管指标</th></tr><tr><th>指标</th><th>{core_label}（%）</th><th>同比增减</th></tr></thead>
          <tbody>
            <tr><td>资本充足率</td><td class="nr">{float(reg.get('CAR',0)):.2f}</td><td class="nr">{reg_cell(reg.get('CAR_ch'))}</td></tr>
            <tr><td>核心一级资本充足率</td><td class="nr">{float(reg.get('CCAR',0)):.2f}</td><td class="nr">{reg_cell(reg.get('CCAR_ch'))}</td></tr>
            <tr><td>不良贷款率</td><td class="nr">{float(reg.get('NPL',0)):.2f}</td><td class="nr">{reg_cell(reg.get('NPL_ch'))}</td></tr>
            <tr><td>拨备覆盖率</td><td class="nr">{float(reg.get('PROV',0)):.2f}</td><td class="nr">{reg_cell(reg.get('PROV_ch'))}</td></tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="core-chart">
      <div class="chart-title">行业地位排名雷达图</div>
      <div class="chart-wrap"><img src="data:image/png;base64,{b64_rank}" alt="rank" /></div>
      <div class="rank-note">{rank_note}</div>
    </div>
  </div>
</section>'''

    # ---------- credit ----------
    limit_total = float(credit.get('limit_total', 0) or 0)
    limit_available = float(credit.get('limit_available', 0) or 0)
    limit_used = float(credit.get('limit_used', 0) or 0)
    limit_remaining = limit_available - limit_used
    limit_usage_pct = (limit_used / limit_available * 100) if limit_available else 0
    rating = credit.get('rating', '—')
    rating_class = credit.get('rating_class', 'a')
    evalv = credit.get('eval', '—')
    eval_class = credit.get('eval_class', 'a')
    limit_strategy = credit.get('limit_strategy', '')
    rev_income = float(credit.get('rev_income', 0) or 0)
    rev_rank = credit.get('rev_rank', 0)

    credit_section = f'''<section class="sec credit">
  <div class="sec-title">评级授信与收入贡献</div>
  <div class="credit-body">
    <div class="credit-left">
      <div class="limit-block">
        <div class="limit-title">授信额度使用情况</div>
        <div class="limit-track"><div class="limit-fill" style="width:{limit_usage_pct:.2f}%"></div></div>
        <div class="limit-meta">
          <span>实际可用 <strong>{limit_available:,.2f} 亿</strong></span>
          <span>已占用 <strong class="up">{limit_used:,.2f} 亿</strong></span>
          <span>剩余 <strong>{limit_remaining:,.2f} 亿</strong></span>
          <span>使用率 <strong class="up">{limit_usage_pct:.2f}%</strong></span>
        </div>
      </div>
      <div class="credit-quick">
        <div class="cq-item"><span>信用评级</span><span class="tag {rating_class}">{rating}</span></div>
        <div class="cq-item"><span>综合评价</span><span class="tag {eval_class}">{evalv}</span></div>
        <div class="cq-item"><span>总额度</span><strong>{limit_total:,.2f} 亿</strong></div>
        <div class="cq-item"><span>最新策略</span><span class="up">{limit_strategy}</span></div>
        <div class="cq-item"><span>营业贡献</span><strong>{rev_income:,.2f} 亿 · 第{rev_rank}位</strong></div>
      </div>
    </div>
    <div class="credit-right">
      <div class="credit-chart-box credit-chart-left">
        <div class="chart-title">贡献构成情况</div>
        <div class="chart-wrap"><img src="data:image/png;base64,{b64_pie}" alt="pie" /></div>
        {('<div class="chart-note">' + comp_note + '</div>') if comp_note else ''}
      </div>
      <div class="credit-chart-box credit-chart-right">
        <div class="chart-title">业务合作情况</div>
        <div class="chart-wrap"><img src="data:image/png;base64,{b64_share}" alt="share" /></div>
      </div>
    </div>
  </div>
</section>'''

    # ---------- business ----------
    business_section = f'''<section class="sec business">
  <div class="sec-title">业务合作全景</div>
  <div class="business-body">
    <div class="biz-left">
      <div class="biz-table-wrap asset-wrap">{asset_html}</div>
      <div class="biz-table-wrap lia-wrap">{lia_html}</div>
    </div>
    <div class="biz-right">
      <div class="biz-table-wrap inter-wrap">{inter_html}</div>
      <div class="biz-table-wrap other-wrap">{other_html}</div>
    </div>
  </div>
</section>'''

    # ---------- strategy ----------
    COLORS = ['#1e88e5', '#ff7043', '#66bb6a', '#7e22ce', '#0288d1', '#ef4444']
    coop_cards = []
    for i, card in enumerate(coop[:6]):
        head, body = (card + ['', ''])[:2] if isinstance(card, list) else [card, '']
        color = COLORS[i % len(COLORS)]
        coop_cards.append(
            f'<div class="st-card"><div class="st-head" style="border-left-color:{color}">{head or "合作策略"}</div>'
            f'<div class="st-text">{body or ""}</div></div>')
    coop_row = ''.join(coop_cards) or '<div class="st-card"><div class="st-text">—</div></div>'

    appeal_items = ''.join(to_li(l, 'li') for l in appeal)
    progress_items = ''.join(to_li(l, 'li') for l in progress)
    risk_items = ''.join(to_li(l, 'li') for l in risk)

    strategy_section = f'''<section class="sec strategy">
  <div class="sec-title">下一步合作策略、客户合作诉求与风险管理</div>
  <div class="strategy-body">
    <div class="strategy-col left">
      {coop_row}
    </div>
    <div class="strategy-col right">
      <div class="st-card">
        <div class="st-head" style="border-left-color:#7e22ce">客户合作诉求</div>
        <div class="st-text"><ol class="st-list">{appeal_items}</ol></div>
      </div>
      <div class="st-card">
        <div class="st-head" style="border-left-color:#0288d1">目前推进情况</div>
        <div class="st-text"><ul class="st-list">{progress_items}</ul></div>
      </div>
      <div class="st-card risk">
        <div class="st-head" style="border-left-color:#ef4444">风险管理情况</div>
        <div class="st-text"><ol class="st-list">{risk_items}</ol></div>
      </div>
    </div>
  </div>
</section>'''

    # ---------- CSS (locked v22 layout) ----------
    css = '''
@page { size: A4 portrait; margin: 0; }
* { margin:0; padding:0; box-sizing:border-box; }
html, body { width:210mm; height:297mm; font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei","Segoe UI",sans-serif; color:#1e293b; background:#fff; font-size:9pt; }
.page { width:210mm; height:297mm; padding:2mm; display:flex; flex-direction:column; gap:2.0mm; overflow:hidden; }

.up { color:#c00000; font-weight:700; }
.down { color:#00b050; font-weight:700; }
.nr { text-align:right; font-variant-numeric:tabular-nums; }

/* header */
.header { background:linear-gradient(135deg,#002b5c 0%,#004a99 50%,#0066cc 100%); color:#fff; border-radius:4px; padding:1.5mm 3mm; display:flex; justify-content:space-between; align-items:center; flex:0 0 8mm; }
.header .main-title { font-size:13pt; font-weight:700; letter-spacing:1px; }
.header .sub-title { font-size:8.5pt; font-weight:600; margin-top:0.3mm; letter-spacing:2px; opacity:.95; }
.header-right { display:flex; gap:2.5mm; font-size:7.5pt; opacity:.95; flex-wrap:wrap; justify-content:flex-end; }

/* section common */
.sec { background:#fff; border:1px solid #d0d7de; border-radius:4px; overflow:hidden; display:flex; flex-direction:column; }
.sec-title { background:linear-gradient(135deg,#1a3a7a 0%,#2c5aa0 100%); color:#fff; font-size:9pt; font-weight:700; padding:1mm 2.5mm; flex:0 0 4mm; display:flex; align-items:center; }

/* tables */
.data-tbl { width:100%; border-collapse:collapse; font-size:7.3pt; table-layout:fixed; }
.data-tbl th, .data-tbl td { border:1px solid #d0d7de; padding:0.35mm 0.45mm; text-align:center; vertical-align:middle; }
.data-tbl .title-cell { background:#e8f0fe; color:#0d47a1; font-size:8pt; font-weight:700; }
.data-tbl thead tr:nth-child(2) th { background:#f1f5f9; font-size:6pt; color:#475569; }
.data-tbl tbody tr { height:5.6mm; }
.data-tbl th:nth-child(1), .data-tbl td:nth-child(1) { width:44%; }
.data-tbl th:nth-child(2), .data-tbl td:nth-child(2) { width:34%; }
.data-tbl th:nth-child(3), .data-tbl td:nth-child(3) { width:22%; }

.biz-tbl { width:100%; border-collapse:collapse; font-size:6.8pt; table-layout:fixed; }
.biz-tbl th, .biz-tbl td { border:1px solid #d0d7de; padding:0.15mm 0.2mm; text-align:center; line-height:1.05; vertical-align:middle; overflow:hidden; }
.biz-tbl .section-head { background:#e8f0fe; color:#0d47a1; font-size:7.5pt; font-weight:700; text-align:left; padding:0.25mm 0.5mm; }
.biz-tbl thead tr:nth-child(2) th { background:#f1f5f9; font-size:6pt; color:#475569; padding:0.05mm 0.1mm; }
.biz-tbl tbody tr { height:4.2mm; }
.biz-tbl .cat { background:#fff8e1; font-weight:700; }
.biz-tbl .sub { text-align:left; padding-left:0.4mm; white-space:normal; word-break:break-all; line-height:1.15; }
.biz-tbl .unit { font-size:5pt; color:#64748b; font-weight:normal; }

.other-tbl { font-size:6.0pt; border-collapse:collapse; }
.other-tbl th, .other-tbl td { border:1px solid #d0d7de; line-height:1.0; padding:0.05mm 0.1mm; }
.other-tbl .sub { font-size:6.0pt; }
.other-tbl .nr { text-align:left; padding-left:0.25mm; white-space:normal; word-break:break-all; }
.other-tbl tbody tr { height:3.4mm; }

/* column widths for business tables: wider subclass column */
.biz-tbl th:nth-child(1), .biz-tbl td:nth-child(1) { width:15%; }
.biz-tbl th:nth-child(2), .biz-tbl td:nth-child(2) { width:40%; }
.biz-tbl th:nth-child(3), .biz-tbl td:nth-child(3) { width:15%; }
.biz-tbl th:nth-child(4), .biz-tbl td:nth-child(4) { width:15%; }
.biz-tbl th:nth-child(5), .biz-tbl td:nth-child(5) { width:15%; }

.other-tbl th:nth-child(1), .other-tbl td:nth-child(1) { width:14%; }
.other-tbl th:nth-child(2), .other-tbl td:nth-child(2) { width:30%; }
.other-tbl th:nth-child(3), .other-tbl td:nth-child(3) { width:56%; }

/* core */
.core { flex:0 0 50mm; }
.core-body { flex:0 0 45mm; padding:0.8mm 1.2mm; display:flex; gap:1.2mm; min-height:0; }
.core-left { flex:0 0 54%; display:flex; flex-direction:column; gap:1mm; min-height:0; }
.core-tables { flex:1; display:flex; gap:2mm; min-height:0; align-items:stretch; }
.core-tables .data-tbl { flex:1; min-height:0; height:100%; }
.rank-note { font-size:5.5pt; color:#64748b; line-height:1.1; margin-top:0.1mm; }
.core-chart { flex:1; border:1px solid #d0d7de; border-radius:3px; padding:0.3mm; display:flex; flex-direction:column; min-height:0; }
.chart-title { font-size:8pt; font-weight:700; color:#0d47a1; margin-bottom:0.2mm; flex:0 0 auto; text-align:left; width:100%; }
.chart-wrap { width:100%; flex:1; display:flex; align-items:center; justify-content:center; min-height:0; }
.chart-wrap img { max-width:100%; max-height:100%; object-fit:contain; }
.chart-note { font-size:6pt; color:#64748b; margin-top:0.4mm; flex:0 0 auto; text-align:left; width:100%; }

/* credit */
.credit { flex:0 0 50mm; }
.credit-body { flex:0 0 45mm; padding:0.8mm 1.2mm; display:flex; gap:2.0mm; min-height:0; }
.credit-left { flex:0 0 30%; display:flex; flex-direction:column; gap:1.0mm; min-height:0; }
.limit-block { flex:0 0 30%; background:#f8fafc; border:1px solid #d0d7de; border-radius:3px; padding:0.15mm 0.3mm; display:flex; flex-direction:column; justify-content:flex-start; gap:0.1mm; min-height:0; }
.limit-title { font-size:8pt; font-weight:700; color:#0d47a1; }
.limit-track { height:2.8mm; background:#e2e8f0; border-radius:3px; overflow:hidden; }
.limit-fill { height:100%; background:linear-gradient(90deg,#dc2626,#ef4444); border-radius:3px; }
.limit-meta { display:flex; gap:0.35mm; font-size:5.5pt; color:#475569; flex-wrap:wrap; }
.limit-meta strong { color:#1e293b; }
.credit-quick { flex:1; display:flex; flex-direction:column; justify-content:space-between; gap:0.6mm; min-height:0; }
.cq-item { background:#f8fafc; border:1px solid #d0d7de; border-radius:3px; padding:0.4mm 0.6mm; display:flex; justify-content:space-between; align-items:center; font-size:6.8pt; min-height:0; }
.cq-item span:first-child { color:#64748b; }
.cq-item strong { color:#1e293b; }
.tag { display:inline-block; padding:1px 3px; border-radius:3px; font-weight:700; font-size:6.3pt; }
.tag.aaa { background:#dbeafe; color:#1d4ed8; }
.tag.a { background:#f3e8ff; color:#7e22ce; }
.credit-right { flex:1; display:flex; gap:0.8mm; min-height:0; }
.credit-chart-box { flex:1; border:1px solid #d0d7de; border-radius:3px; padding:0.3mm 0.3mm 0.6mm 0.3mm; display:flex; flex-direction:column; min-height:0; }

/* business */
.business { flex:0 0 118mm; }
.business-body { flex:0 0 112mm; padding:0.8mm 1.2mm; display:flex; gap:1.2mm; min-height:0; }
.biz-left { flex:1; display:flex; flex-direction:column; gap:0.6mm; min-height:0; }
.biz-right { flex:1; display:flex; flex-direction:column; gap:0.6mm; min-height:0; }
.biz-table-wrap { flex:1; min-height:0; overflow:hidden; display:flex; flex-direction:column; }
.biz-table-wrap .biz-tbl { height:100%; }
.biz-table-wrap.asset-wrap { flex:1.45; min-height:0; }
.biz-table-wrap.lia-wrap { flex:1; min-height:0; }
.biz-table-wrap.inter-wrap { flex:1; min-height:0; }
.biz-table-wrap.other-wrap { flex:0 0 33%; min-height:0; }

/* strategy */
.strategy { flex:0 0 51mm; }
.strategy-body { flex:0 0 46mm; padding:0.5mm; display:flex; gap:0.6mm; min-height:0; }
.strategy-col { flex:1; display:flex; flex-direction:column; gap:0.4mm; min-height:0; }
.strategy-col.left { flex:0 0 30%; }
.strategy-col.right { flex:1; }
.st-card { background:#f8fafc; border:1px solid #d0d7de; border-radius:3px; padding:0.3mm; display:flex; flex-direction:column; gap:0.1mm; overflow:hidden; min-height:0; flex:1; }
.st-card.risk { flex:1.6; }
.st-head { font-size:6.8pt; font-weight:700; color:#0d47a1; background:#e8f0fe; border-left:3px solid #1e88e5; border-radius:0 2px 2px 0; padding:0.2mm 0.5mm; flex:0 0 auto; }
.st-text { font-size:6.3pt; line-height:1.08; color:#334155; flex:1; overflow:hidden; }
.st-list { padding-left:3mm; margin:0; }
.st-list li { margin-bottom:0.1mm; }
.st-list li:last-child { margin-bottom:0; }
'''

    body = f'''<body>
<div class="page">
{header}
{core_section}
{credit_section}
{business_section}
{strategy_section}
</div>
</div>
</body>
</html>'''

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{bank.get('short', '')} · 银银合作营销明白纸</title>
<style>{css}</style>
</head>
{body}'''

    open(out_html, 'w', encoding='utf-8').write(html)
    print(f"HTML written: {out_html} ({len(html)} bytes)")

    # ---------- PDF via Edge headless ----------
    tmp_html = os.path.join(BASE_DIR, 'render_tmp.html')
    tmp_pdf = os.path.join(BASE_DIR, 'render_tmp.pdf')
    open(tmp_html, 'w', encoding='utf-8').write(html)
    file_url = 'file:///' + tmp_html.replace('\\', '/')
    cmd = [
        EDGE_PATH, '--headless', '--disable-gpu',
        '--run-all-compositor-stages-before-draw',
        '--print-to-pdf-no-header', f'--print-to-pdf={tmp_pdf}', file_url
    ]
    print('Running Edge headless print-to-pdf...')
    subprocess.run(cmd, check=True)

    if os.path.exists(tmp_pdf):
        target = out_pdf
        try:
            if os.path.exists(target):
                os.remove(target)
            os.rename(tmp_pdf, target)
        except PermissionError:
            version = 2
            while True:
                alt = out_pdf.replace('.pdf', f'_v{version}.pdf')
                try:
                    if os.path.exists(alt):
                        os.remove(alt)
                    os.rename(tmp_pdf, alt)
                    target = alt
                    print(f"原文件被占用，已输出到: {alt}")
                    break
                except PermissionError:
                    version += 1
                    if version > 20:
                        raise
        if os.path.exists(tmp_html):
            os.remove(tmp_html)
        print(f"Done. PDF: {target}")
        return target
    raise RuntimeError("PDF not generated")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=os.path.join(BASE_DIR, 'briefing.example.json'),
                    help='path to briefing.json data contract')
    ap.add_argument('--out', default=None,
                    help='output base name without .pdf (default: <bank.short>银银合作营销明白纸)')
    args = ap.parse_args()

    data = load_briefing(args.data)
    short = data.get('bank', {}).get('short', '银行')
    out_base = args.out or f"{short}银银合作营销明白纸"
    out_pdf = os.path.join(BASE_DIR, out_base + '.pdf')
    out_html = os.path.join(BASE_DIR, out_base + '_A4.html')
    build(data, out_html, out_pdf)


if __name__ == '__main__':
    main()
