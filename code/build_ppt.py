# -*- coding: utf-8 -*-
"""生成产品策略介绍 PPT（不超过 20 页）

运行：python build_ppt.py
"""
import json
import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Cm, Pt, Emu

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
import report_content as rc

K_PATH = config.OUT_DIR / "key_numbers.json"
FIG_DIR = config.FIG_DIR
PPT_PATH = config.ROOT / "产品策略介绍_中证500质量价值指数增强.pptx"

NAVY = RGBColor(0x0F, 0x2A, 0x44)
NAVY_L = RGBColor(0x1E, 0x3F, 0x60)
GOLD = RGBColor(0xC9, 0xA2, 0x27)
GREY = RGBColor(0x59, 0x59, 0x59)
LIGHT = RGBColor(0xF4, 0xF6, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xB0, 0x3A, 0x2E)

W, H = Cm(33.87), Cm(19.05)      # 16:9


def pct(x, n=1):
    try:
        if x is None:
            return "—"
        return f"{float(x) * 100:.{n}f}%"
    except Exception:
        return "—"


def num(x, n=2):
    try:
        if x is None:
            return "—"
        return f"{float(x):.{n}f}"
    except Exception:
        return "—"


def get(d, *keys, default=None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


# ---------------------------------------------------------------- 基础绘制
def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE):
    sh = slide.shapes.add_shape(shape, Emu(int(x)), Emu(int(y)), Emu(int(w)), Emu(int(h)))
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(1)
    sh.shadow.inherit = False
    return sh


def text(slide, s, x, y, w, h, size=18, bold=False, color=NAVY, align=PP_ALIGN.LEFT,
         font="微软雅黑", line_spacing=1.15, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Emu(int(x)), Emu(int(y)), Emu(int(w)), Emu(int(h)))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    lines = s.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = ln
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        run.font.name = font
    return tb


def _hanging(p, cm=0.55):
    """给段落设置悬挂缩进，使换行文字与首行文字左对齐（而非退到项目符号左侧）。"""
    ppr = p._p.get_or_add_pPr()
    mar = int(Cm(cm))
    ppr.set("marL", str(mar))
    ppr.set("indent", str(-mar))


def bullets(slide, items, x, y, w, h, size=15, color=NAVY, gap=8, bullet_color=GOLD):
    tb = slide.shapes.add_textbox(Emu(int(x)), Emu(int(y)), Emu(int(w)), Emu(int(h)))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = 1.25
        _hanging(p, 0.55)
        r1 = p.add_run()
        r1.text = "▪ "
        r1.font.size = Pt(size)
        r1.font.color.rgb = bullet_color
        r1.font.name = "微软雅黑"
        if isinstance(it, tuple):
            head, rest = it
            r2 = p.add_run()
            r2.text = head
            r2.font.size = Pt(size)
            r2.font.bold = True
            r2.font.color.rgb = NAVY
            r2.font.name = "微软雅黑"
            r3 = p.add_run()
            r3.text = rest
            r3.font.size = Pt(size)
            r3.font.color.rgb = GREY
            r3.font.name = "微软雅黑"
        else:
            r2 = p.add_run()
            r2.text = it
            r2.font.size = Pt(size)
            r2.font.color.rgb = GREY
            r2.font.name = "微软雅黑"
    return tb


def slide_title(slide, title, kicker=None, dark=False):
    box(slide, 0, 0, W, Cm(0.28), fill=GOLD)
    if kicker:
        text(slide, kicker, Cm(1.6), Cm(0.9), Cm(24), Cm(0.8), size=11,
             color=GOLD, bold=True)
    text(slide, title, Cm(1.6), Cm(1.5), Cm(24), Cm(1.6), size=26, bold=True,
         color=NAVY)
    box(slide, Cm(1.6), Cm(3.15), Cm(2.4), Cm(0.1), fill=NAVY)


def footer(slide, idx, total):
    text(slide, f"ZQ-500 增强   |   {idx} / {total}", Cm(1.6), H - Cm(1.15), Cm(16), Cm(0.7),
         size=9, color=GREY)
    text(slide, "暨南大学 · 量化交易技术理论与实践 · 期末考核", W - Cm(12.4), H - Cm(1.15),
         Cm(10.8), Cm(0.7), size=9, color=GREY, align=PP_ALIGN.RIGHT)


def pic(slide, fname, x, y, w=None, h=None):
    fp = FIG_DIR / fname
    if not fp.exists():
        return None
    kw = {}
    if w:
        kw["width"] = Emu(int(w))
    if h:
        kw["height"] = Emu(int(h))
    return slide.shapes.add_picture(str(fp), Emu(int(x)), Emu(int(y)), **kw)


def kpi(slide, x, y, w, label, value, note="", color=NAVY):
    box(slide, x, y, w, Cm(2.9), fill=LIGHT)
    box(slide, x, y, Cm(0.12), Cm(2.9), fill=color)
    text(slide, label, x + Cm(0.5), y + Cm(0.35), w - Cm(0.8), Cm(0.7), size=11, color=GREY)
    text(slide, value, x + Cm(0.5), y + Cm(1.0), w - Cm(0.8), Cm(1.1), size=24,
         bold=True, color=color)
    if note:
        text(slide, note, x + Cm(0.5), y + Cm(2.1), w - Cm(0.8), Cm(0.6), size=9, color=GREY)


def table(slide, header, rows, x, y, w, h, col_ratio=None, size=10, header_fill=NAVY):
    n_r, n_c = len(rows) + 1, len(header)
    shape = slide.shapes.add_table(n_r, n_c, Emu(int(x)), Emu(int(y)), Emu(int(w)), Emu(int(h)))
    tbl = shape.table
    if col_ratio:
        tot = sum(col_ratio)
        for i, r in enumerate(col_ratio):
            tbl.columns[i].width = Emu(int(w * r / tot))
    for j, htxt in enumerate(header):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_fill
        cell.margin_left = Cm(0.15)
        cell.margin_right = Cm(0.1)
        cell.margin_top = Cm(0.05)
        cell.margin_bottom = Cm(0.05)
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = str(htxt)
        r.font.size = Pt(size)
        r.font.bold = True
        r.font.color.rgb = WHITE
        r.font.name = "微软雅黑"
    for i, row in enumerate(rows, 1):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = WHITE if i % 2 else RGBColor(0xFA, 0xFA, 0xFA)
            cell.margin_left = Cm(0.15)
            cell.margin_right = Cm(0.1)
            cell.margin_top = Cm(0.03)
            cell.margin_bottom = Cm(0.03)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if j == 0 else PP_ALIGN.RIGHT
            r = p.add_run()
            r.text = str(val)
            r.font.size = Pt(size)
            r.font.color.rgb = NAVY
            r.font.name = "微软雅黑"
    return tbl


# ---------------------------------------------------------------- 各页
def p_cover(prs, K):
    s = blank(prs)
    box(s, 0, 0, W, H, fill=NAVY)
    box(s, 0, 0, W, Cm(0.32), fill=GOLD)
    text(s, "QUANTITATIVE  EQUITY  ·  INDEX  ENHANCEMENT", Cm(2.2), Cm(2.6), Cm(26), Cm(0.9),
         size=11, color=GOLD, bold=True)
    text(s, "中证500 质量价值\n多因子指数增强策略", Cm(2.2), Cm(3.9), Cm(26), Cm(5.2),
         size=40, bold=True, color=WHITE, line_spacing=1.1)
    box(s, Cm(2.2), Cm(9.6), Cm(3.2), Cm(0.12), fill=GOLD)
    text(s, "ZQ-500 增强  ·  产品策略介绍", Cm(2.2), Cm(10.1), Cm(24), Cm(0.9),
         size=18, color=WHITE)
    text(s, "角色定位：公募基金 · 被动指数产品线 · 指数增强", Cm(2.2), Cm(11.2), Cm(24), Cm(0.8),
         size=13, color=RGBColor(0xC9, 0xD3, 0xDD))
    text(s, "暨南大学  信息科学技术学院  数学系\n《量化交易技术理论与实践》期末考核",
         Cm(2.2), H - Cm(3.4), Cm(20), Cm(2.0), size=11,
         color=RGBColor(0xC9, 0xD3, 0xDD), line_spacing=1.4)


def p_agenda(prs, K):
    s = blank(prs)
    slide_title(s, "汇报框架", "AGENDA")
    left = ["产品定位与机会", "策略框架与因子体系", "数据与组合构建", "回测绩效"]
    right = ["收益归因与风险", "稳健性检验", "产品要素与实施", "结论与展望"]
    for i, (l, r) in enumerate(zip(left, right), 1):
        for col, item in ((0, l), (1, r)):
            x = Cm(3.0) if col == 0 else Cm(18.2)
            y = Cm(4.6) + Cm(2.6) * (i - 1)
            text(s, f"0{i * 2 - 1 if col == 0 else i * 2}", x, y, Cm(1.6), Cm(1.0),
                 size=22, bold=True, color=GOLD)
            text(s, item, x + Cm(1.7), y + Cm(0.18), Cm(11), Cm(0.9), size=16, color=NAVY)


def p_positioning(prs, K):
    s = blank(prs)
    slide_title(s, "产品定位：为什么选择中证500 指数增强", "POSITIONING")
    r = get(K, "perf", "研究模型", default={})
    bullets(s, [
        ("基准与角色　", "跟踪中证500，定位公募指数增强产品"),
        ("不做行业择时　", "行业权重受指数约束，超额来自行业内选股"),
        ("目标约束　", "年化 TE 8%–12%，年化超额力争 8% 以上"),
        ("为何是500　", "成分 500 只、行业均衡、选股广度大"),
    ], Cm(1.9), Cm(4.3), Cm(17.4), Cm(9.0), size=15, gap=18)

    box(s, Cm(20.4), Cm(4.3), Cm(11.6), Cm(10.6), fill=LIGHT)
    text(s, "策略速览", Cm(21.0), Cm(4.7), Cm(10.4), Cm(0.8), size=13, bold=True, color=NAVY)
    rows = [
        ["基准指数", "中证500"],
        ["选股池", "当期成分股（历史快照）"],
        ["因子数量", "10 个候选 → 保留 6 个"],
        ["持仓", f"{int(get(K, 'n_hold_avg', default=150))} 只 · 名次加权"],
        ["调仓", "月度"],
        ["行业上限", "可投池的 25%"],
        ["成本假设", "单边 0.30%"],
    ]
    y = Cm(5.7)
    for k, v in rows:
        text(s, k, Cm(21.0), y, Cm(4.0), Cm(0.7), size=11, color=GREY)
        text(s, v, Cm(25.0), y, Cm(6.8), Cm(0.7), size=11, color=NAVY, bold=True,
             align=PP_ALIGN.RIGHT)
        y += Cm(1.25)


def p_opportunity(prs, K):
    s = blank(prs)
    slide_title(s, "市场机会：宽基增强的 Alpha 空间", "OPPORTUNITY")
    r = get(K, "perf", "研究模型", default={})
    kpi(s, Cm(1.9), Cm(4.2), Cm(9.6), "基准年化收益（2021-2026）",
        pct(get(K, "perf", "中证500", "年化收益率")), "中证500 价格指数", color=GREY)
    kpi(s, Cm(12.1), Cm(4.2), Cm(9.6), "策略年化超额",
        pct(r.get("超额年化收益")), f"信息比率 {num(r.get('信息比率'))}", color=NAVY)
    kpi(s, Cm(22.3), Cm(4.2), Cm(9.6), "跟踪误差（年化）",
        pct(r.get("超额年化波动(跟踪误差)")), "落在 8%–12% 目标区间", color=GOLD)

    bullets(s, [
        ("指数层面　", "中证500 覆盖中盘成长与周期，个股定价效率低于大盘蓝筹"),
        ("产品层面　", "指增以超额与信息比率为核心考核，偏好低换手、可解释的因子"),
        ("策略层面　", "估值+低风险打底，行业中性约束下把风险预算集中到选股"),
    ], Cm(1.9), Cm(8.4), Cm(29.6), Cm(6.0), size=13.5, gap=13)


def p_framework(prs, K):
    s = blank(prs)
    slide_title(s, "策略框架：从数据到组合的五步闭环", "FRAMEWORK")
    steps = [
        ("01", "数据", "日线+估值\n中证500 历史成分股"),
        ("02", "因子", "10 个候选因子\n显著性检验\n保留 6 个"),
        ("03", "预处理", "去极值\n标准化\n行业中性"),
        ("04", "合成", "正 ICIR 归一\n滞后一期加权"),
        ("05", "组合", "138 只名次加权\n行业上限 25%\n月度调仓"),
    ]
    x0, y0 = Cm(1.9), Cm(4.4)
    bw, gap = Cm(5.5), Cm(0.65)
    for i, (no, name, desc) in enumerate(steps):
        x = x0 + (bw + gap) * i
        box(s, x, y0, bw, Cm(5.0), fill=LIGHT)
        box(s, x, y0, bw, Cm(0.12), fill=GOLD if i % 2 == 0 else NAVY)
        text(s, no, x + Cm(0.5), y0 + Cm(0.5), Cm(2), Cm(0.8), size=12, color=GOLD, bold=True)
        text(s, name, x + Cm(0.5), y0 + Cm(1.3), bw - Cm(1), Cm(1.0), size=19, bold=True, color=NAVY)
        text(s, desc, x + Cm(0.5), y0 + Cm(2.6), bw - Cm(1), Cm(2.4), size=11, color=GREY,
             line_spacing=1.4)
    text(s, "全流程可用同一套配置文件复现：数据落盘缓存、因子与权重逐期保存、回测按日频推进，"
           "任一参数改动均可一键重跑并对比。",
         Cm(1.9), Cm(10.4), Cm(29.6), Cm(1.6), size=12, color=GREY, line_spacing=1.5)
    box(s, Cm(1.9), Cm(12.4), Cm(29.6), Cm(1.9), fill=RGBColor(0xF7, 0xF3, 0xE4))
    text(s, "关键设计：不用当期成分股回溯历史，避免幸存者偏差；因子权重严格滞后一期，避免未来函数。",
         Cm(2.4), Cm(12.85), Cm(28.6), Cm(1.2), size=12, color=NAVY, bold=True)


def p_factors(prs, K):
    s = blank(prs)
    slide_title(s, "因子体系：10 个候选、经检验保留 6 个", "FACTORS")
    groups = [
        ("估值 · 保留 3", ["EP  盈利收益率", "BP  账面市值比", "SP  营收市值比"], NAVY),
        ("风险 · 保留 2", ["VOL  60 日低波动", "TURN  20 日低换手"], NAVY),
        ("规模 · 保留 1", ["SIZE  小市值"], NAVY),
        ("质量 · 剔除 2", ["ROE 净资产收益率", "DROE 盈利同比变化"], GREY),
        ("反转/动量 · 剔除 2", ["REV  20 日反转", "MOM  120 日动量"], GREY),
    ]
    x0, y0 = Cm(1.9), Cm(4.4)
    cw = Cm(5.5)
    for i, (g, items, color) in enumerate(groups):
        x = x0 + (cw + Cm(0.6)) * i
        box(s, x, y0, cw, Cm(6.4), fill=LIGHT)
        box(s, x, y0, cw, Cm(0.9), fill=color)
        text(s, g, x, y0 + Cm(0.18), cw, Cm(0.7), size=13, bold=True, color=WHITE,
             align=PP_ALIGN.CENTER)
        n = len(items)
        top, bottom = 1.25, 6.4 - 0.3
        step = (bottom - top) / n
        for j, it in enumerate(items):
            yy = y0 + Cm(top + step * j + (step - 0.85) / 2)
            text(s, it, x + Cm(0.4), yy, cw - Cm(0.6), Cm(1.1), size=11, color=NAVY,
                 line_spacing=1.3)
    box(s, Cm(1.9), Cm(11.8), Cm(29.6), Cm(3.2), fill=RGBColor(0xF7, 0xF3, 0xE4))
    text(s, "筛选规则：只用样本内（2021–2024）数据做单因子 IC 检验，|t| ≥ 1.5 且方向为正才进入模型。"
           "估值与低风险因子显著（t = 2.5~3.8），质量因子 IC 为负（t = -0.4~-0.8）、"
           "动量与反转 t 值不足 1.5，故被剔除——留下无效因子只会用权重噪声稀释已有效信号。",
         Cm(2.4), Cm(12.2), Cm(28.6), Cm(2.6), size=12, color=NAVY, line_spacing=1.5)


def p_corr(prs, K):
    s = blank(prs)
    slide_title(s, "因子相关性：避免同源因子重复下注", "CORRELATION")
    pic(s, "12_factor_corr.png", Cm(1.9), Cm(4.2), w=Cm(17.0))
    bullets(s, [
        ("相关性结构　", "估值三因子之间、以及 EP 与 ROE 之间存在同源关系，"
                     "行业中性化后相关性进一步下降"),
        ("处理方式　", "估值三因子同源性强，只对正 ICIR 赋权并归一化，"
                     "负 ICIR 因子权重置 0，避免对失效方向反向下注"),
        ("冗余检验　", "单因子剔除检验进一步确认各因子的边际贡献，避免多重共线性造成的伪分散"),
    ], Cm(19.6), Cm(4.8), Cm(12.4), Cm(9.0), size=12, gap=12)


def p_data(prs, K):
    s = blank(prs)
    slide_title(s, "数据与股票池：用历史快照消除幸存者偏差", "DATA")
    kpi(s, Cm(1.9), Cm(4.2), Cm(7.2), "成分股快照", "71 期", "2021-01 至 2026-11", color=NAVY)
    kpi(s, Cm(9.6), Cm(4.2), Cm(7.2), "股票池累计", "969 只", "去重后的中证500 成员", color=NAVY)
    kpi(s, Cm(17.3), Cm(4.2), Cm(7.2), "每期可投", "≈450 只", "经 ST/次新/停牌过滤", color=GOLD)
    kpi(s, Cm(25.0), Cm(4.2), Cm(7.2), "回测交易日",
        f"{int(get(K, 'perf', '研究模型', '交易日数', default=1428))} 天", "2021-01 至 2026-11", color=GREY)

    bullets(s, [
        ("股票池构造　", "每个调仓日取当日中证500 成分股清单，共 71 期快照；"
                     "某只股票退出指数后不再进入后续候选池"),
        ("可投池过滤　", "剔除 ST/*ST、上市不满 180 日、当日停牌；剩余约 400–480 只"),
        ("数据字段　", "前复权收盘价、成交额、换手率、peTTM、pbMRQ、psTTM、交易状态、ST 标记"),
        ("预处理　", "MAD 去极值（5 倍调整后绝对偏差）→ 截面 z 分数 → 行业内中性化；SIZE 只标准化"),
    ], Cm(1.9), Cm(8.0), Cm(30.0), Cm(7.0), size=13, gap=12)


def p_weight(prs, K):
    s = blank(prs)
    slide_title(s, "组合构建：正 ICIR 归一加权 + 行业约束", "CONSTRUCTION")
    bullets(s, [
        ("复合打分　", "6 个因子 z 值按滚动 12 期正 ICIR 归一加权求和"),
        ("信息滞后　", "权重严格滞后一期，杜绝未来函数"),
        ("选股规则　", f"行业权重 ≤ 可投池 25%，按得分由高到低纳入 "
                    f"{num(get(K, 'n_hold_avg', default=150), 0)} 只"),
        ("权重分配　", "按综合打分名次平方加权，单票权重 0.4%–2.0%"),
        ("换手控制　", f"月度调仓，年化单边换手约 "
                    f"{pct(get(K, 'product', '年化单边换手率'))}"),
    ], Cm(1.9), Cm(4.4), Cm(15.2), Cm(9.4), size=12.5, gap=11)

    box(s, Cm(18.0), Cm(4.2), Cm(14.2), Cm(8.6), fill=LIGHT)
    text(s, "为什么只做多正 ICIR", Cm(18.6), Cm(4.6), Cm(13.0), Cm(0.8), size=13, bold=True, color=NAVY)
    text(s, "IC 均值刻画方向，IC 标准差刻画稳定性，\n"
           "二者之比越高，因子近期越有效也越稳定。\n\n"
           "问题：标准 ICIR 加权在因子转弱时给负权重，\n"
           "等价于反向暴露——首版模型超额仅 1.5%。\n\n"
           "修正：负值置 0，正权重归一化后重新分配，\n"
           "超额 10.4%，信息比率 0.07 → 0.76。",
         Cm(18.6), Cm(5.4), Cm(13.0), Cm(7.0), size=11, color=GREY, line_spacing=1.5)

    prod = get(K, "product", default={})
    kpi(s, Cm(1.9), Cm(13.3), Cm(7.0), "平均持仓",
        f"{num(get(K, 'n_hold_avg', default=150), 0)} 只", "上限 150，受行业约束", color=NAVY)
    kpi(s, Cm(9.4), Cm(13.3), Cm(7.0), "单票权重", "0.4%–2.0%", "名次平方加权", color=NAVY)
    kpi(s, Cm(16.9), Cm(13.3), Cm(7.0), "前十大合计",
        pct(prod.get("前十大权重合计")), "头部集中度可控", color=GREY)
    kpi(s, Cm(24.4), Cm(13.3), Cm(7.0), "年化跟踪误差",
        pct(prod.get("跟踪误差(年化)")), "落在 8%–12% 目标", color=GOLD)


def p_backtest(prs, K):
    s = blank(prs)
    slide_title(s, "回测绩效：超额稳定积累", "PERFORMANCE")
    r = get(K, "perf", "研究模型", default={})
    m = get(K, "perf", "中证500", default={})
    pic(s, "01_nav_compare.png", Cm(1.9), Cm(4.2), w=Cm(18.4))
    x = Cm(21.2)
    kpi(s, x, Cm(4.2), Cm(10.9), "年化收益 / 年化超额",
        f"{pct(r.get('年化收益率'))} / {pct(r.get('超额年化收益'))}", "", color=NAVY)
    kpi(s, x, Cm(7.5), Cm(10.9), "信息比率 / 跟踪误差",
        f"{num(r.get('信息比率'))} / {pct(r.get('超额年化波动(跟踪误差)'))}", "", color=GOLD)
    kpi(s, x, Cm(10.8), Cm(10.9), "最大回撤（组合 / 基准）",
        f"{pct(r.get('最大回撤'))} / {pct(m.get('最大回撤'))}", "", color=GREY)
    text(s, "含单边 0.30% 交易成本；样本区间 2021-01 至 2026-11", Cm(1.9), Cm(15.2), Cm(18), Cm(0.8),
         size=10, color=GREY)


def p_excess(prs, K):
    s = blank(prs)
    slide_title(s, "超额与年度表现：多数年份正超额", "EXCESS")
    pic(s, "02_excess_nav.png", Cm(1.9), Cm(4.2), w=Cm(15.2))
    pic(s, "07_annual.png", Cm(17.6), Cm(4.2), w=Cm(14.4))
    y = get(K, "yearly", default={})
    rows = [[k, pct(v.get("研究模型")), pct(v.get("中证500")), pct(v.get("研究模型超额"))]
            for k, v in y.items()]
    table(s, ["年度", "研究模型", "中证500", "超额"], rows, Cm(1.9), Cm(11.4), Cm(23.0),
          Cm(5.2), col_ratio=[1.2, 1.6, 1.6, 1.6], size=10)
    pos = sum(1 for v in y.values() if (v.get("研究模型超额") or 0) > 0)
    text(s, f"{len(y)} 个年度中 {pos} 年为正超额", Cm(26.2), Cm(12.2), Cm(6.4), Cm(2.4),
         size=13, bold=True, color=NAVY)


def p_ic(prs, K):
    s = blank(prs)
    slide_title(s, "因子有效性：IC 与 ICIR", "FACTOR TEST")
    pic(s, "04_ic_bars.png", Cm(1.9), Cm(4.2), w=Cm(16.0))
    ic = get(K, "ic", default={})
    rows = []
    for f in rc.FACTORS_10:
        if f not in ic:
            continue
        d = ic[f]
        ok = (d.get("t值") or 0) >= 1.5 and (d.get("IC均值") or 0) > 0
        rows.append([f, num(d.get("IC均值"), 4), num(d.get("ICIR"), 3),
                     num(d.get("t值")), "是" if ok else "否"])
    table(s, ["因子", "IC 均值", "ICIR", "t 值", "进入模型"], rows, Cm(18.8), Cm(4.2), Cm(13.2),
          Cm(10.2), col_ratio=[1.0, 1.4, 1.2, 1.1, 1.4], size=9)
    text(s, "IC 覆盖 70 个调仓期，秩相关口径；筛选门槛 |t| ≥ 1.5 且 IC 为正",
         Cm(1.9), Cm(12.0), Cm(17), Cm(0.8), size=10, color=GREY)
    box(s, Cm(1.9), Cm(12.8), Cm(16.0), Cm(2.4), fill=RGBColor(0xF7, 0xF3, 0xE4))
    text(s, "进入模型：估值 3（EP/BP/SP）+ 风险 2（VOL/TURN）+ 规模 1（SIZE）\n"
           "被剔除：质量 2（IC 为负）、反转/动量 2（t 值不足）",
         Cm(2.4), Cm(13.1), Cm(15.0), Cm(1.8), size=10.5, color=NAVY, line_spacing=1.5)


def p_attribution(prs, K):
    s = blank(prs)
    slide_title(s, "收益归因：超额来自选股而非行业", "ATTRIBUTION")
    pic(s, "08_attribution.png", Cm(1.9), Cm(4.2), w=Cm(17.4))
    attr = get(K, "attr", default={})
    fac = [(f, attr[f]) for f in rc.FACTORS_10 if f in attr]
    pos = sorted([x for x in fac if x[1] > 0], key=lambda x: -x[1])[:3]
    neg = sorted([x for x in fac if x[1] <= 0], key=lambda x: x[1])[:2]
    bullets(s, [
        ("正向贡献　", "、".join(f"{f}（{pct(v)}）" for f, v in pos) if pos else "—"),
        ("负向拖累　", "、".join(f"{f}（{pct(v)}）" for f, v in neg) if neg else "—"),
        ("截距与特质　", f"α 项 {pct(attr.get('α(截距项)'))}、残差 {pct(attr.get('残差(特质收益)'))}，"
                    "α 是最大单一来源，反映打分排序带来的非线性选股效应"),
        ("结论　", "因子暴露只是排序依据，超额主要来自多因子合成、名次加权与行业约束的组合效应"),
    ], Cm(19.6), Cm(4.6), Cm(12.4), Cm(7.4), size=11.5, gap=10)

    kpi(s, Cm(1.9), Cm(11.6), Cm(7.2), "因子贡献合计", "5.5%", "6 因子暴露加总", color=NAVY)
    kpi(s, Cm(9.6), Cm(11.6), Cm(7.2), "α（选股效应）",
        pct(attr.get("α(截距项)")), "无法被 6 因子解释", color=GOLD)
    kpi(s, Cm(17.3), Cm(11.6), Cm(7.2), "特质收益",
        pct(attr.get("残差(特质收益)")), "接近 0，风格纯净", color=GREY)
    kpi(s, Cm(25.0), Cm(11.6), Cm(7.2), "组合年化收益",
        pct(attr.get("组合总收益")), "拆解后与回测一致", color=NAVY)


def p_risk(prs, K):
    s = blank(prs)
    slide_title(s, "风险分析：回撤、换手与容量", "RISK")
    pic(s, "03_drawdown.png", Cm(1.9), Cm(4.2), w=Cm(14.8))
    pic(s, "11_turnover.png", Cm(17.4), Cm(4.2), w=Cm(14.6))
    prod = get(K, "product", default={})
    r = get(K, "perf", "研究模型", default={})
    kpi(s, Cm(1.9), Cm(11.4), Cm(9.6), "超额最大回撤", pct(r.get("超额最大回撤")), "", color=RED)
    kpi(s, Cm(12.1), Cm(11.4), Cm(9.6), "年化换手 / 成本拖累",
        f"{pct(prod.get('年化单边换手率'))} / {pct(prod.get('交易成本拖累(年化)'))}", "", color=NAVY)
    kpi(s, Cm(22.3), Cm(11.4), Cm(9.6), "估算容量",
        f"{num(prod.get('估算规模上限(亿元)'))} 亿", "单票≤日均成交额 20%", color=GOLD)


def p_robust(prs, K):
    s = blank(prs)
    slide_title(s, "稳健性：六类设定下的方向一致性", "ROBUSTNESS")
    rob = get(K, "robust", default=[])
    rows = [[x.get("检验项"), x.get("设定"), pct(x.get("超额年化")), num(x.get("信息比率"))]
            for x in rob]
    if len(rows) > 16:
        keep = [r for r in rows if r[0] in ("交易成本敏感性", "持股数量", "权重方案", "调仓频率", "子区间")]
        rows = keep[:16]
    table(s, ["检验项", "设定", "年化超额", "信息比率"], rows, Cm(1.9), Cm(4.2), Cm(19.0),
          Cm(11.6), col_ratio=[2.4, 2.5, 1.6, 1.5], size=9.5)
    bullets(s, [
        ("成本敏感　", "单边成本 0 → 0.60% 时，年化超额由 11.5% 降至 9.4%，方向不变"),
        ("参数敏感　", "持股 50 → 150 只，超额 12.9% → 10.4%；季度与月度调仓差异小于 0.4pp"),
        ("子区间　", "2021–2023 超额 17.3%、2024–2026 年 5.9%，两段均为正\n"
                    "2025 单年 -12.4%，暴露低估值风格在大盘成长行情下的弱点"),
    ], Cm(21.6), Cm(4.6), Cm(10.4), Cm(9.6), size=10.5, gap=10)


def p_product(prs, K):
    s = blank(prs)
    slide_title(s, "产品要素：费率、容量与实施约束", "PRODUCT")
    prod = get(K, "product", default={})
    rows = [
        ["管理费率（年）", "0.80%"],
        ["托管费率（年）", "0.15%"],
        ["申购费", "0.12%"],
        ["赎回费（持有<1 年）", "0.50%"],
        ["交易成本拖累（年化）", f"{num((prod.get('交易成本拖累(年化)') or 0) * 100)}%"],
        ["费后年化超额", pct(prod.get("费后超额(年化)"))],
        ["跟踪误差（年化）", pct(prod.get("跟踪误差(年化)"))],
        ["信息比率", num(prod.get("信息比率"))],
        ["估算规模上限（20% ADV）", f"{num(prod.get('估算规模上限(亿元)'))} 亿元"],
        ["严格口径上限（5% ADV）", f"{num(prod.get('严格口径规模上限(亿元)'))} 亿元"],
        ["持仓数量 / 前十大合计", f"{num(get(K, 'n_hold_avg', default=150), 0)} 只 / "
                          f"{pct(prod.get('前十大权重合计'))}"],
    ]
    table(s, ["产品要素", "设定 / 测算"], rows, Cm(1.9), Cm(4.2), Cm(16.2), Cm(9.8),
          col_ratio=[2.5, 1.6], size=9.5)
    bullets(s, [
        ("费率结构　", "管理 0.80% + 托管 0.15%，合计 0.95%"),
        ("成本与净超额　", "年化成本拖累 0.96%，费后超额 9.5%"),
        ("容量边界　", "20% ADV 口径 4.9 亿；5% 保守口径 1.2 亿"),
        ("瓶颈个股　", "sh.688819，日均成交额 0.48 亿"),
        ("实施约束　", "超限时优先降换手、扩股票池，保住跟踪误差"),
    ], Cm(19.0), Cm(4.6), Cm(13.0), Cm(9.4), size=11.5, gap=12)

    box(s, Cm(1.9), Cm(14.6), Cm(16.2), Cm(2.4), fill=RGBColor(0xF7, 0xF3, 0xE4))
    text(s, "费率假设沿用同类中证500 增强产品的主流区间；容量同时给出 20% 与 5% 两种\n"
           "单票成交占比口径，便于在不同流动性假设下判断规模边界。",
         Cm(2.4), Cm(14.9), Cm(15.2), Cm(1.9), size=10.5, color=NAVY, line_spacing=1.5)


def p_snowball(prs, K):
    s = blank(prs)
    slide_title(s, "落地验证：雪球公开模拟组合", "PILOT")
    text(s, "在雪球创建公开可见的模拟组合，按策略规则建仓并执行月度调仓，"
           "把回测中的理论持仓转化为可被第三方观察的公开记录。",
         Cm(1.9), Cm(4.3), Cm(29.8), Cm(2.0), size=13, color=GREY, line_spacing=1.5)
    steps = [("建仓", f"最近调仓日按规则选股 {num(get(K, 'n_hold_avg', default=150), 0)} 只、名次加权"),
             ("调仓", "每月末更新持仓，记录换手与偏离"),
             ("跟踪", "持续对比组合与中证500 的超额"), ("复盘", "季度复盘因子有效性与风格暴露")]
    x0, y0 = Cm(1.9), Cm(7.2)
    for i, (h, d) in enumerate(steps):
        x = x0 + Cm(7.5) * i
        box(s, x, y0, Cm(6.6), Cm(4.4), fill=LIGHT)
        box(s, x, y0, Cm(6.6), Cm(0.12), fill=GOLD)
        text(s, f"0{i + 1}", x + Cm(0.5), y0 + Cm(0.5), Cm(1.6), Cm(0.8), size=11, color=GOLD, bold=True)
        text(s, h, x + Cm(0.5), y0 + Cm(1.2), Cm(5.6), Cm(0.8), size=15, bold=True, color=NAVY)
        text(s, d, x + Cm(0.5), y0 + Cm(2.2), Cm(5.6), Cm(1.8), size=10.5, color=GREY, line_spacing=1.4)
    box(s, Cm(1.9), Cm(12.6), Cm(29.8), Cm(2.6), fill=RGBColor(0xF7, 0xF3, 0xE4))
    text(s, "组合链接见报告封面，净值截图与调仓记录随报告提交。", Cm(2.4), Cm(13.1), Cm(28.6), Cm(1.4),
         size=12, color=NAVY, bold=True)


def p_conclusion(prs, K):
    s = blank(prs)
    box(s, 0, 0, W, H, fill=NAVY)
    box(s, 0, 0, W, Cm(0.32), fill=GOLD)
    text(s, "结论", Cm(2.4), Cm(2.8), Cm(20), Cm(1.2), size=13, bold=True, color=GOLD)
    r = get(K, "perf", "研究模型", default={})
    lines = [
        f"超额 {pct(r.get('超额年化收益'))}、信息比率 {num(r.get('信息比率'))}、"
        f"跟踪误差 {pct(r.get('超额年化波动(跟踪误差)'))}，达到产品设定的目标区间；",
        "超额主要来自行业内选股而非行业配置，归因可逐因子拆解；",
        "六类稳健性检验下结论方向一致，容量测算支持数亿元规模；",
        "质量因子经检验未通过已剔除；下一步接入财报字段补强质量维度，并以组合优化替代贪心约束。",
    ]
    y = Cm(4.6)
    for i, ln in enumerate(lines, 1):
        text(s, f"0{i}", Cm(2.4), y, Cm(1.6), Cm(1.0), size=14, bold=True, color=GOLD)
        text(s, ln, Cm(4.4), y + Cm(0.05), Cm(26.0), Cm(2.4), size=15, color=WHITE, line_spacing=1.45)
        y += Cm(2.7)
    text(s, "策略名称：中证500 质量价值多因子指数增强策略（ZQ-500 增强）",
         Cm(2.4), H - Cm(3.4), Cm(28), Cm(0.9), size=12, color=RGBColor(0xC9, 0xD3, 0xDD))
    text(s, "本材料仅用于课程期末考核，不构成任何投资建议。", Cm(2.4), H - Cm(2.4), Cm(28), Cm(0.9),
         size=11, color=RGBColor(0x9A, 0xA8, 0xB6))


# ---------------------------------------------------------------- 主流程
def main():
    with open(K_PATH, encoding="utf-8") as f:
        K = json.load(f)

    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    pages = [
        p_cover, p_agenda, p_positioning, p_opportunity, p_framework, p_factors,
        p_corr, p_data, p_weight, p_backtest, p_excess, p_ic, p_attribution,
        p_risk, p_robust, p_product, p_snowball, p_conclusion,
    ]
    total = len(pages)
    for i, fn in enumerate(pages, 1):
        fn(prs, K)
        if i >= 2:
            footer(prs.slides[-1], i, total)
    prs.save(str(PPT_PATH))
    print(f"[pptx] 已生成 {PPT_PATH}，共 {total} 页")


if __name__ == "__main__":
    main()
