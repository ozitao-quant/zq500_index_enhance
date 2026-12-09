# -*- coding: utf-8 -*-
"""生成书面技术报告 DOCX（12 号字、1.5 倍行距、页边距 2.55cm，正文不含代码片段）

运行：python build_docx.py
"""
import json
import os
import sys
from datetime import date

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Emu

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
import report_content as rc

OUT_DIR = config.OUT_DIR
FIG_DIR = config.FIG_DIR
TAB_DIR = config.TAB_DIR
DOC_PATH = config.ROOT / "书面技术报告_中证500质量价值指数增强策略.docx"

BODY_PT = 12          # 小四
CAPTION_PT = 10.5     # 五号
TABLE_PT = 10.5
H1_PT, H2_PT, H3_PT = 16, 14, 12

MEMBERS = [
    ("【姓名】", "【学号】"),
]
GITHUB_URL = "https://github.com/ozitao-quant/zq500_index_enhance"
XUEQIU_URL = "https://xueqiu.com/P/ZH3693122"


# ------------------------------------------------------------------ 基础设置
def set_run_font(run, size_pt, bold=False, cn="宋体", en="Times New Roman"):
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.font.name = en
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)


def para_format(p, line=1.5, before=0, after=0, first_indent_chars=2,
                align=WD_ALIGN_PARAGRAPH.JUSTIFY, keep_next=False):
    pf = p.paragraph_format
    pf.line_spacing = line
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.alignment = align
    if first_indent_chars:
        pf.first_line_indent = Pt(BODY_PT * first_indent_chars)
    else:
        pf.first_line_indent = Pt(0)
    pf.keep_with_next = keep_next


def add_body(doc, text, indent=2, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=BODY_PT,
             bold=False):
    p = doc.add_paragraph()
    para_format(p, line=1.5, first_indent_chars=indent, align=align)
    run = p.add_run(text)
    set_run_font(run, size, bold)
    return p


def add_heading(doc, text, level):
    p = doc.add_paragraph()
    size = {1: H1_PT, 2: H2_PT, 3: H3_PT}[level]
    before = {1: 12, 2: 6, 3: 4}[level]
    after = {1: 6, 2: 3, 3: 2}[level]
    para_format(p, line=1.5, before=before, after=after, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.LEFT, keep_next=True)
    p.style = doc.styles[f"Heading {level}"]
    run = p.add_run(text)
    set_run_font(run, size, bold=True, cn="黑体")
    return p


def add_caption(doc, text, before=0, after=6):
    p = doc.add_paragraph()
    para_format(p, line=1.0, before=before, after=after, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run(text)
    set_run_font(run, CAPTION_PT, bold=False, cn="宋体")
    return p


def add_figure(doc, fname, caption, width_cm=14.6):
    fp = FIG_DIR / fname
    if not fp.exists():
        add_body(doc, f"（缺图 {fname}）")
        return
    p = doc.add_paragraph()
    para_format(p, line=1.0, before=6, after=2, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER, keep_next=True)
    run = p.add_run()
    run.add_picture(str(fp), width=Cm(width_cm))
    add_caption(doc, caption, before=0, after=8)


# ------------------------------------------------------------------ 表格
def set_cell_border(cell, sz=4):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tc_pr.append(borders)


def shade_cell(cell, color="F2F2F2"):
    tc_pr = cell._tc.get_or_add_tcPr()
    fill = OxmlElement("w:shd")
    fill.set(qn("w:val"), "clear")
    fill.set(qn("w:fill"), color)
    tc_pr.append(fill)


def mark_row(row, header=False):
    tr_pr = row._tr.get_or_add_trPr()
    cant = OxmlElement("w:cantSplit")
    tr_pr.append(cant)
    if header:
        hdr = OxmlElement("w:tblHeader")
        tr_pr.append(hdr)


def add_table(doc, caption, header, rows, widths=None):
    cap = add_caption(doc, caption, before=8, after=3)
    cap.paragraph_format.keep_with_next = True
    n_col = len(header)
    table = doc.add_table(rows=1, cols=n_col)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    hdr = table.rows[0]
    mark_row(hdr, header=True)
    for i, h in enumerate(header):
        c = hdr.cells[i]
        c.text = ""
        p = c.paragraphs[0]
        para_format(p, line=1.0, first_indent_chars=0,
                    align=WD_ALIGN_PARAGRAPH.CENTER)
        run = p.add_run(str(h))
        set_run_font(run, TABLE_PT, bold=True)
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade_cell(c, "F2F2F2")
        set_cell_border(c)
    for r in rows:
        row = table.add_row()
        mark_row(row)
        for i, v in enumerate(r[:n_col]):
            c = row.cells[i]
            c.text = ""
            p = c.paragraphs[0]
            is_num = isinstance(v, str) and any(ch.isdigit() for ch in v) \
                and not any(ch.isalpha() and ord(ch) < 128 for ch in v)
            align = (WD_ALIGN_PARAGRAPH.CENTER if i == 0
                     else (WD_ALIGN_PARAGRAPH.RIGHT if is_num
                           else WD_ALIGN_PARAGRAPH.CENTER))
            para_format(p, line=1.0, first_indent_chars=0, align=align)
            run = p.add_run("" if v is None else str(v))
            set_run_font(run, TABLE_PT, bold=False)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_border(c)
    if widths:
        total = sum(widths)
        usable = 15.9
        for i, w in enumerate(widths[:n_col]):
            cm = usable * w / total
            for row in table.rows:
                row.cells[i].width = Cm(cm)
    return table


# ------------------------------------------------------------------ 页面
def setup_page(section):
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    for attr in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, attr, Cm(2.55))


def add_page_number_field(paragraph):
    para_format(paragraph, line=1.0, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    set_run_font(run, 10.5)


def set_page_start(section, start=1):
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:start"), str(start))
    section._sectPr.append(pg)


# ------------------------------------------------------------------ 封面
def build_cover(doc, K):
    for _ in range(2):
        p = doc.add_paragraph()
        para_format(p, line=1.5, first_indent_chars=0)

    p = doc.add_paragraph()
    para_format(p, line=1.5, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run("暨南大学")
    set_run_font(run, 18, bold=True, cn="黑体")

    p = doc.add_paragraph()
    para_format(p, line=1.5, before=0, after=18, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run(f"{rc.COLLEGE}  {rc.DEPT}")
    set_run_font(run, 12, bold=False, cn="宋体")

    p = doc.add_paragraph()
    para_format(p, line=1.5, before=6, after=6, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run("期末考核书面技术报告")
    set_run_font(run, 22, bold=True, cn="黑体")

    p = doc.add_paragraph()
    para_format(p, line=1.5, before=0, after=24, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run(rc.TITLE)
    set_run_font(run, 16, bold=True, cn="黑体")

    items = [
        ("课程名称", rc.COURSE),
        ("角色定位", rc.ROLE),
        ("策略名称", rc.STRATEGY),
    ]
    for i, (name, sid) in enumerate(MEMBERS, 1):
        label = "姓　　名" if len(MEMBERS) == 1 else f"小组成员{i}"
        items.append((label, f"{name}    {sid}"))
    items += [
        ("指导教师", f"{rc.ADVISOR}（{rc.DEPT}）"),
        ("GitHub 仓库", GITHUB_URL),
        ("雪球模拟组合", XUEQIU_URL),
        ("完成日期", f"{date.today():%Y 年 %m 月}"),
    ]
    for k, v in items:
        p = doc.add_paragraph()
        para_format(p, line=1.5, before=2, after=2, first_indent_chars=0,
                    align=WD_ALIGN_PARAGRAPH.CENTER)
        run1 = p.add_run(f"{k}：")
        set_run_font(run1, 12, bold=True, cn="黑体")
        run2 = p.add_run(v)
        set_run_font(run2, 12, bold=False, cn="宋体")


# ------------------------------------------------------------------ 目录
def build_toc(doc):
    p = doc.add_paragraph()
    para_format(p, line=1.5, before=0, after=12, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run("目  录")
    set_run_font(run, 16, bold=True, cn="黑体")

    p = doc.add_paragraph()
    para_format(p, line=1.0, first_indent_chars=0)
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_code = OxmlElement("w:fldChar")
    fld_code.set(qn("w:fldCharType"), "separate")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_code)
    run._r.append(fld_end)
    set_run_font(run, 12)


# ------------------------------------------------------------------ 主体
def build_body(doc, K):
    for block in rc.abstract(K):
        emit(doc, block)
    for block in rc.sec_intro(K):
        emit(doc, block)
    for block in rc.sec_factors(K):
        emit(doc, block)
    for block in rc.sec_data(K):
        emit(doc, block)
    for block in rc.sec_model(K):
        emit(doc, block)
    for block in rc.sec_results(K):
        emit(doc, block)
    for block in rc.sec_attribution(K):
        emit(doc, block)
    for block in rc.sec_robust(K):
        emit(doc, block)
    for block in rc.sec_product(K):
        emit(doc, block)
    for block in rc.sec_discussion(K):
        emit(doc, block)
    for block in rc.references():
        emit(doc, block)
    for block in rc.appendix(K):
        emit(doc, block)


def emit(doc, block):
    kind = block[0]
    if kind == "h1":
        add_heading(doc, block[1], 1)
    elif kind == "h2":
        add_heading(doc, block[1], 2)
    elif kind == "p":
        if block[1].strip():
            add_body(doc, block[1])
    elif kind == "li":
        p = add_body(doc, block[1], indent=0)
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.first_line_indent = Pt(0)
    elif kind == "fig":
        add_figure(doc, block[1], block[2])
    elif kind == "tab":
        add_table(doc, block[1], block[2], block[3],
                  block[4] if len(block) > 4 else None)
    else:
        raise ValueError(f"未知块类型 {kind}")


def build_abstract_head(doc):
    p = doc.add_paragraph()
    para_format(p, line=1.5, before=0, after=6, first_indent_chars=0,
                align=WD_ALIGN_PARAGRAPH.CENTER)
    run = p.add_run("摘  要")
    set_run_font(run, 14, bold=True, cn="黑体")


def main():
    with open(OUT_DIR / "key_numbers.json", encoding="utf-8") as f:
        K = json.load(f)

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(BODY_PT)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    sec1 = doc.sections[0]
    setup_page(sec1)

    build_cover(doc, K)

    # 目录页单独一节
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_page(sec2)
    sec2.footer.is_linked_to_previous = False
    build_toc(doc)

    # 正文单独一节，页码从 1 开始
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_page(sec3)
    sec3.footer.is_linked_to_previous = False
    set_page_start(sec3, 1)
    f = sec3.footer.paragraphs[0]
    add_page_number_field(f)

    # 封面与目录页不显示页码
    for s in (sec1, sec2):
        s.footer.is_linked_to_previous = False

    build_abstract_head(doc)
    build_body(doc, K)

    doc.save(str(DOC_PATH))
    print(f"[docx] 已生成 {DOC_PATH}")


if __name__ == "__main__":
    main()
