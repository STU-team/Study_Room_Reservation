# -*- coding: utf-8 -*-
"""把 docs/reports 下的实验报告 Markdown 转成汕头大学实验报告体例的 Word。

用法：python tools/md2docx.py docs/reports/实验1-系统目标及功能简述.md
"""
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HEI = "黑体"
SONG = "宋体"


def set_font(run, name=SONG, size=12, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), name)
    if color:
        run.font.color.rgb = color


def add_runs(par, text, name=SONG, size=12, bold=False):
    """处理 **加粗** 与 `代码`，其余原样。"""
    text = text.replace("`", "")
    tokens = re.split(r"(\*\*[^*]+\*\*)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = par.add_run(tok[2:-2])
            set_font(r, name, size, True)
        else:
            r = par.add_run(tok)
            set_font(r, name, size, bold)


def para(doc, text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=12, name=SONG,
         bold=False, indent=True, spacing=1.5, before=0, after=0):
    p = doc.add_paragraph()
    p.alignment = align
    fmt = p.paragraph_format
    fmt.line_spacing = spacing
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    if indent:
        fmt.first_line_indent = Pt(size * 2)
    add_runs(p, text, name, size, bold)
    return p


def read_md(path):
    with open(path, encoding="utf-8") as f:
        return f.read().split("\n")


def parse_info(lines):
    """从 实验基本信息 表格中取出字段（只读该节，避免误吃附录里的同名表头）。"""
    info = {}
    start = None
    for idx, ln in enumerate(lines):
        if ln.strip().startswith("## 实验基本信息"):
            start = idx
            break
    if start is None:
        return info
    for ln in lines[start + 1:]:
        if ln.strip().startswith("## "):
            break
        m = re.match(r"\| *(学院|系|专业|姓名|实验时间|实验题目|成绩|教师签字) *\|(.*)\|", ln)
        if m:
            info[m.group(1)] = m.group(2).strip()
    return info


def add_header(doc, info, title):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    set_font(p.add_run("汕头大学实验报告"), HEI, 18, True)

    left = "学院：{}　　系：{}".format(info.get("学院", ""), info.get("系", ""))
    right = "专业：{}　　成绩：{}".format(info.get("专业", ""), info.get("成绩", "") or "　　")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    set_font(p.add_run(left + "　　" + right), SONG, 9)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    sign = info.get("教师签字", "") or ""
    line3 = "姓名：{}　　实验时间：{}　　教师签字：{}".format(
        info.get("姓名", ""), info.get("实验时间", ""), sign)
    set_font(p.add_run(line3), SONG, 9)
    # 表头下方的横线
    pPr = p._p.get_or_add_pPr()
    border = pPr.makeelement(qn("w:pBdr"), {})
    bottom = border.makeelement(qn("w:bottom"), {
        qn("w:val"): "single", qn("w:sz"): "6", qn("w:space"): "1", qn("w:color"): "000000"})
    border.append(bottom)
    pPr.append(border)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(10)
    set_font(p.add_run(title or info.get("实验题目", "")), HEI, 14, True)


def cell_text(cell, text, size, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    parts = [x.strip() for x in re.split(r"<br\s*/?>", text)]
    for i, part in enumerate(parts):
        if i:
            p = cell.add_paragraph()
            p.alignment = align
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
        add_runs(p, part, SONG, size, bold)


def col_widths(rows, total_cm=16.0):
    ncol = max(len(r) for r in rows)
    maxlen = []
    for j in range(ncol):
        longest = 0
        for r in rows:
            txt = r[j] if j < len(r) else ""
            txt = re.sub(r"<br\s*/?>", " ", txt).replace("**", "").replace("`", "")
            longest = max(longest, min(sum(1 if ord(ch) > 127 else 0.55 for ch in txt), 30))
        maxlen.append(longest)

    # 每列先给一个能放下两三个字的最小宽度，余量再按内容长度分配
    base = [min(max(2.2, 0.35 * m + 0.9), 5.0) for m in maxlen]
    if sum(base) > total_cm:
        scale = total_cm / sum(base)
        return [b * scale for b in base]
    extra = total_cm - sum(base)
    weights = [max(m - 4, 1) for m in maxlen]
    wsum = sum(weights)
    return [base[j] + extra * weights[j] / wsum for j in range(ncol)]


def add_table(doc, rows, size):
    ncol = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=ncol)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = col_widths(rows)
    for row in table.rows:
        for j, c in enumerate(row.cells):
            c.width = Cm(widths[j])
    # 表头跨页重复，行内不拆分
    trPr = table.rows[0]._tr.get_or_add_trPr()
    trPr.append(trPr.makeelement(qn("w:tblHeader"), {}))
    for row in table.rows:
        rp = row._tr.get_or_add_trPr()
        rp.append(rp.makeelement(qn("w:cantSplit"), {}))
    for i, row in enumerate(rows):
        head = i == 0
        for j in range(ncol):
            txt = row[j] if j < len(row) else ""
            if head or (ncol <= 2 and j == 0):
                align = WD_ALIGN_PARAGRAPH.CENTER
            else:
                align = WD_ALIGN_PARAGRAPH.LEFT
            cell_text(table.rows[i].cells[j], txt, size, bold=head, align=align)
    return table


def is_caption(line, prefix):
    return re.match(r"^%s\s*\d+" % prefix, line.strip()) is not None


def convert(md_path, out_path):
    lines = read_md(md_path)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.top_margin = sec.bottom_margin = Cm(2.5)

    style = doc.styles["Normal"]
    style.font.name = SONG
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

    info = parse_info(lines)
    title = ""
    for ln in lines:
        if ln.startswith("# "):
            title = ln[2:].strip()
            break
    add_header(doc, info, title)

    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        s = ln.strip()

        if not s:
            i += 1
            continue

        # 跳过 实验基本信息 表格与一级标题
        if s.startswith("## 实验基本信息"):
            i += 1
            while i < n and not lines[i].startswith("## "):
                i += 1
            continue
        if s.startswith("# "):
            i += 1
            continue

        if s.startswith("## "):
            txt = s[3:].strip()
            para(doc, txt, WD_ALIGN_PARAGRAPH.LEFT, 14, HEI, True, indent=False,
                 before=12, after=6, spacing=1.3)
            i += 1
            continue

        if s.startswith("### "):
            txt = s[4:].strip()
            para(doc, txt, WD_ALIGN_PARAGRAPH.LEFT, 12, HEI, True, indent=False,
                 before=8, after=4, spacing=1.3)
            i += 1
            continue

        if s.startswith("#### ") or s.startswith("##### "):
            txt = s.lstrip("#").strip()
            para(doc, txt, WD_ALIGN_PARAGRAPH.LEFT, 10.5, HEI, True, indent=False,
                 before=6, after=2, spacing=1.3)
            i += 1
            continue

        # 图片
        m = re.match(r"!\[[^\]]*\]\(([^)]+)\)", s)
        if m:
            rel = m.group(1)
            img = os.path.normpath(os.path.join(os.path.dirname(md_path), rel))
            if os.path.exists(img):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(2)
                p.add_run().add_picture(img, width=Cm(15.0))
            else:
                para(doc, "[缺图] " + rel, WD_ALIGN_PARAGRAPH.CENTER, 9, indent=False)
            i += 1
            continue

        # 表格
        if s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not re.match(r"^[-: ]+$", cells[0]):
                    rows.append(cells)
                i += 1
            size = 10.5 if max(len(r) for r in rows) <= 6 else 9
            add_table(doc, rows, size)
            doc.add_paragraph().paragraph_format.space_after = Pt(0)
            continue

        # 引用块（元信息）
        if s.startswith(">"):
            txt = s.lstrip("> ").strip()
            para(doc, txt, WD_ALIGN_PARAGRAPH.LEFT, 9, SONG, indent=False,
                 spacing=1.2, after=2)
            i += 1
            continue

        # 表格标题 / 图题
        if is_caption(s, "表"):
            para(doc, s, WD_ALIGN_PARAGRAPH.CENTER, 9, SONG, True, indent=False,
                 before=6, after=2, spacing=1.0)
            i += 1
            continue
        if is_caption(s, "图"):
            para(doc, s, WD_ALIGN_PARAGRAPH.CENTER, 9, SONG, False, indent=False,
                 before=2, after=8, spacing=1.0)
            i += 1
            continue

        # 列表
        if s.startswith("- "):
            p = para(doc, "•　" + s[2:].strip(), WD_ALIGN_PARAGRAPH.JUSTIFY, 12, SONG,
                     indent=False, before=0, after=0)
            p.paragraph_format.left_indent = Pt(36)
            p.paragraph_format.first_line_indent = Pt(-18)
            i += 1
            continue

        para(doc, s, WD_ALIGN_PARAGRAPH.JUSTIFY, 12, SONG)
        i += 1

    doc.save(out_path)
    print("saved:", out_path)


def main():
    targets = sys.argv[1:]
    out_dir = os.environ.get("MD2DOCX_OUT")
    if not targets:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        targets = [os.path.join(root, "docs", "reports", f)
                   for f in os.listdir(os.path.join(root, "docs", "reports"))
                   if f.endswith(".md")]
    for md in targets:
        if os.path.basename(md).startswith("05_"):
            continue
        name = os.path.splitext(os.path.basename(md))[0] + ".docx"
        out = os.path.join(out_dir, name) if out_dir else os.path.splitext(md)[0] + ".docx"
        convert(md, out)


if __name__ == "__main__":
    main()
