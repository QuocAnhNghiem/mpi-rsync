#!/usr/bin/env python3
"""Build a 14-slide Euclidean-styled presentation (PPTX + matching HTML->PDF) for Topic 7."""

import html as html_mod
import os
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.xmlchemy import OxmlElement

# ---------------------------------------------------------------------------
# Euclidean Palette & Typography
# ---------------------------------------------------------------------------
C_BG         = RGBColor(0xF9, 0xF7, 0xF2)  # Warm ivory canvas
C_CARD       = RGBColor(0xFF, 0xFF, 0xFF)  # Crisp elevated card
C_CARD_ALT   = RGBColor(0xF1, 0xEE, 0xE5)  # Subtle warm stone panel
C_INK        = RGBColor(0x17, 0x1A, 0x1F)  # Deep charcoal ink
C_MUTED      = RGBColor(0x57, 0x60, 0x6D)  # Muted slate body/caption
C_RULE       = RGBColor(0xD8, 0xD3, 0xC6)  # Structural hairline border
C_COBALT     = RGBColor(0x1E, 0x4D, 0x8C)  # Sender / Architecture accent
C_COBALT_BG  = RGBColor(0xEB, 0xF1, 0xF8)
C_TEAL       = RGBColor(0x0F, 0x6E, 0x66)  # Receiver / Verified / Savings
C_TEAL_BG    = RGBColor(0xE8, 0xF4, 0xF2)
C_TERRA      = RGBColor(0xB8, 0x5A, 0x2A)  # Delta / Edit / Caution
C_TERRA_BG   = RGBColor(0xFA, 0xEE, 0xE7)
C_DARK       = RGBColor(0x17, 0x1A, 0x1F)  # High-contrast mathematical card
C_DARK_TEXT  = RGBColor(0xF5, 0xF3, 0xEC)
C_DARK_MUTED = RGBColor(0xB3, 0xBA, 0xC4)
C_DARK_CARD  = RGBColor(0x21, 0x26, 0x2E)
C_DARK_LINE  = RGBColor(0x36, 0x3D, 0x49)
C_TEAL_SOFT   = RGBColor(0x8D, 0xD3, 0xCB)
C_COBALT_SOFT = RGBColor(0x7E, 0xB3, 0xFF)
C_TERRA_SOFT  = RGBColor(0xF2, 0xA3, 0x79)

F_SERIF = "Liberation Serif"
F_SANS  = "Lato"
F_MONO  = "Noto Sans Mono"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
ASSETS      = "/home/kali/mpi-rsync/presentation/assets"
SCREENSHOTS = "/home/kali/mpi-rsync/screenshot"
OUT_PPTX = "/home/kali/mpi-rsync/output/slides_euclidean.pptx"
OUT_HTML = "/home/kali/mpi-rsync/presentation/slides_euclidean.html"


def rgb_hex(c: RGBColor) -> str:
    return f"#{c[0]:02X}{c[1]:02X}{c[2]:02X}"


class SlidePair:
    """Renders identical geometry into both a PPTX slide and an HTML slide div."""

    def __init__(self, pptx_slide):
        self.s = pptx_slide
        self.bg_hex = rgb_hex(C_BG)
        self.html_elems = []

    def emit_html(self, snippet: str):
        self.html_elems.append(snippet)

    def render_html(self) -> str:
        inner = "\n".join(self.html_elems)
        return f'<section class="slide" style="background:{self.bg_hex};">\n{inner}\n</section>'


# ---------------------------------------------------------------------------
# Dual Primitives (PPTX + HTML)
# ---------------------------------------------------------------------------
def set_bg(sp: SlidePair, color=C_BG):
    fill = sp.s.background.fill
    fill.solid()
    fill.fore_color.rgb = color
    sp.bg_hex = rgb_hex(color)


def add_rect(sp: SlidePair, x, y, w, h, fill=None, line=None, line_pt=0.85, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = sp.s.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            shp.adjustments[0] = 0.04
        except Exception:
            pass
    if fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    else:
        shp.fill.background()
    if line is not None:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_pt)
    else:
        shp.line.fill.background()

    bg_css = rgb_hex(fill) if fill is not None else "transparent"
    bdr_css = f"{line_pt}pt solid {rgb_hex(line)}" if line is not None else "none"
    rad_css = f"{min(w, h) * 0.04:.3f}in" if rounded else "0"
    if rounded and min(w, h) >= 0.4:
        rad_css = "0.06in"
    sp.emit_html(
        f'<div class="box" style="left:{x:.4f}in;top:{y:.4f}in;width:{w:.4f}in;height:{h:.4f}in;'
        f'background:{bg_css};border:{bdr_css};border-radius:{rad_css};"></div>'
    )
    return shp


def add_hline(sp: SlidePair, x, y, w, color=C_RULE, pt=0.85):
    h_in = max(pt / 72.0, 0.012)
    return add_rect(sp, x, y, w, h_in, fill=color, line=None)


def add_vline(sp: SlidePair, x, y, h, color=C_RULE, pt=0.85):
    w_in = max(pt / 72.0, 0.012)
    return add_rect(sp, x, y, w_in, h, fill=color, line=None)


def add_crosshair(sp: SlidePair, cx, cy, size=0.14, color=C_MUTED, pt=0.9):
    add_hline(sp, cx - size / 2.0, cy, size, color=color, pt=pt)
    add_vline(sp, cx, cy - size / 2.0, size, color=color, pt=pt)


def add_arrow_h(sp: SlidePair, x1, x2, y, color=C_INK, pt=1.5):
    left = min(x1, x2)
    right = max(x1, x2)
    tip_w = 0.12
    tip_h = 0.11
    c_hex = rgb_hex(color)
    if x2 >= x1:
        line_w = max(0.05, right - left - tip_w + 0.02)
        add_hline(sp, left, y - pt / 144.0, line_w, color=color, pt=pt)
        tri = sp.s.shapes.add_shape(
            MSO_SHAPE.ISOSCELES_TRIANGLE,
            Inches(right - tip_w), Inches(y - tip_h / 2.0),
            Inches(tip_w), Inches(tip_h),
        )
        tri.rotation = 90.0
        pts = f"{right-tip_w:.4f},{y-tip_h/2:.4f} {right:.4f},{y:.4f} {right-tip_w:.4f},{y+tip_h/2:.4f}"
    else:
        line_w = max(0.05, right - left - tip_w + 0.02)
        add_hline(sp, left + tip_w - 0.02, y - pt / 144.0, line_w, color=color, pt=pt)
        tri = sp.s.shapes.add_shape(
            MSO_SHAPE.ISOSCELES_TRIANGLE,
            Inches(left), Inches(y - tip_h / 2.0),
            Inches(tip_w), Inches(tip_h),
        )
        tri.rotation = 270.0
        pts = f"{left+tip_w:.4f},{y-tip_h/2:.4f} {left:.4f},{y:.4f} {left+tip_w:.4f},{y+tip_h/2:.4f}"
    tri.fill.solid()
    tri.fill.fore_color.rgb = color
    tri.line.fill.background()

    # Exact SVG arrowhead polygon in slide coordinates
    sp.emit_html(
        f'<svg class="svg-overlay" viewBox="0 0 13.333 7.5" preserveAspectRatio="none">'
        f'<polygon points="{pts}" fill="{c_hex}"/></svg>'
    )


def add_barrier_bar(sp: SlidePair, x1, x2, y, color=C_INK, pt=1.6):
    """Symmetric double horizontal synchronization bar with endpoint markers on both ranks."""
    left = min(x1, x2)
    right = max(x1, x2)
    w = max(0.1, right - left)
    add_hline(sp, left, y - 0.032, w, color=color, pt=pt)
    add_hline(sp, left, y + 0.032, w, color=color, pt=pt)
    for cx in (left, right):
        add_rect(sp, cx - 0.055, y - 0.085, 0.11, 0.17, fill=color, rounded=False)


def add_text(sp: SlidePair, x, y, w, h, text, font=F_SANS, size=12, color=C_INK,
             bold=False, italic=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
             line_spacing=1.18):
    tb = sp.s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color

    align_css = {PP_ALIGN.LEFT: "left", PP_ALIGN.CENTER: "center", PP_ALIGN.RIGHT: "right"}.get(align, "left")
    jc_css = {MSO_ANCHOR.TOP: "flex-start", MSO_ANCHOR.MIDDLE: "center", MSO_ANCHOR.BOTTOM: "flex-end"}.get(anchor, "flex-start")
    fw = "700" if bold else "400"
    fs = "italic" if italic else "normal"
    esc_lines = "<br>".join(html_mod.escape(ln) if ln else "&nbsp;" for ln in lines)
    ws_css = "white-space:pre-wrap;" if font == F_MONO else ""
    sp.emit_html(
        f'<div class="tb" style="left:{x:.4f}in;top:{y:.4f}in;width:{w:.4f}in;height:{h:.4f}in;'
        f'justify-content:{jc_css};text-align:{align_css};font-family:\'{font}\',sans-serif;'
        f'font-size:{size}pt;font-weight:{fw};font-style:{fs};color:{rgb_hex(color)};line-height:{line_spacing};{ws_css}">'
        f'<div>{esc_lines}</div></div>'
    )
    return tb


def add_rich_lines(sp: SlidePair, x, y, w, h, items, anchor=MSO_ANCHOR.TOP, line_spacing=1.22, space_after=4):
    tb = sp.s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)

    html_paras = []
    for idx, segments in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        spans = []
        for txt, fnt, sz, clr, bld, itl in segments:
            r = p.add_run()
            r.text = txt
            r.font.name = fnt
            r.font.size = Pt(sz)
            r.font.color.rgb = clr
            r.font.bold = bld
            r.font.italic = itl
            fw = "700" if bld else "400"
            fs = "italic" if itl else "normal"
            spans.append(
                f'<span style="font-family:\'{fnt}\',sans-serif;font-size:{sz}pt;'
                f'color:{rgb_hex(clr)};font-weight:{fw};font-style:{fs};">{html_mod.escape(txt)}</span>'
            )
        mb = f"{space_after}pt" if idx < len(items) - 1 else "0"
        html_paras.append(f'<div style="line-height:{line_spacing};margin-bottom:{mb};">{"".join(spans)}</div>')

    jc_css = {MSO_ANCHOR.TOP: "flex-start", MSO_ANCHOR.MIDDLE: "center", MSO_ANCHOR.BOTTOM: "flex-end"}.get(anchor, "flex-start")
    sp.emit_html(
        f'<div class="tb" style="left:{x:.4f}in;top:{y:.4f}in;width:{w:.4f}in;height:{h:.4f}in;'
        f'justify-content:{jc_css};"><div>{"".join(html_paras)}</div></div>'
    )
    return tb


def add_pill(sp: SlidePair, x, y, text, fg=C_COBALT, bg=C_COBALT_BG, border=None,
             w=None, h=0.31, size=10.5, font=F_MONO):
    if w is None:
        w = max(0.85, len(text) * (0.092 * size / 8.5) + 0.30)
    shp = sp.s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    try:
        shp.adjustments[0] = 0.20
    except Exception:
        pass
    shp.fill.solid()
    shp.fill.fore_color.rgb = bg
    if border is not None:
        shp.line.color.rgb = border
        shp.line.width = Pt(0.7)
    else:
        shp.line.fill.background()

    tf = shp.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = fg

    bdr_css = f"0.7pt solid {rgb_hex(border)}" if border is not None else "none"
    sp.emit_html(
        f'<div class="pill" style="left:{x:.4f}in;top:{y:.4f}in;width:{w:.4f}in;height:{h:.4f}in;'
        f'background:{rgb_hex(bg)};color:{rgb_hex(fg)};border:{bdr_css};font-family:\'{font}\',monospace;'
        f'font-size:{size}pt;">{html_mod.escape(text)}</div>'
    )
    return w


def add_picture_fit(sp: SlidePair, img_path, x, y, max_w, max_h, center=True):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    w = max_w
    h = w / ratio
    if h > max_h:
        h = max_h
        w = h * ratio
    px = x + (max_w - w) / 2.0 if center else x
    py = y + (max_h - h) / 2.0 if center else y
    sp.s.shapes.add_picture(img_path, Inches(px), Inches(py), width=Inches(w), height=Inches(h))
    sp.emit_html(
        f'<img class="pic" src="file://{img_path}" style="left:{px:.4f}in;top:{py:.4f}in;'
        f'width:{w:.4f}in;height:{h:.4f}in;" />'
    )
    return px, py, w, h


def add_euclidean_frame(sp: SlidePair, slide_num, total_slides, kicker, title, accent=C_COBALT):
    set_bg(sp, C_BG)
    add_crosshair(sp, 0.42, 0.36, size=0.14, color=C_RULE, pt=0.9)
    add_crosshair(sp, 12.91, 0.36, size=0.14, color=C_RULE, pt=0.9)

    add_rect(sp, 0.65, 0.27, 0.17, 0.17, fill=accent)
    add_text(sp, 0.90, 0.21, 7.2, 0.30, kicker, font=F_MONO, size=10.5, color=accent, bold=True)
    add_text(sp, 10.6, 0.21, 2.08, 0.30, f"{slide_num:02d} / {total_slides:02d}",
             font=F_MONO, size=10.5, color=C_MUTED, align=PP_ALIGN.RIGHT)
    add_hline(sp, 0.65, 0.55, 12.03, color=C_RULE, pt=0.8)

    add_text(sp, 0.65, 0.61, 12.03, 0.60, title, font=F_SERIF, size=25.5, color=C_INK, bold=True)
    add_hline(sp, 0.65, 1.25, 1.25, color=accent, pt=2.2)

    add_hline(sp, 0.65, 7.03, 12.03, color=C_RULE, pt=0.8)
    add_text(sp, 0.65, 7.07, 7.8, 0.32,
             "USTH ICT · Distributed Systems Midterm · Topic 7 (mpi-rsync)",
             font=F_SANS, size=9.8, color=C_MUTED)
    add_text(sp, 8.6, 7.07, 4.08, 0.32,
             "Ref: rsync.samba.org · MPI-based sync",
             font=F_MONO, size=9.4, color=C_MUTED, align=PP_ALIGN.RIGHT)


def set_pptx_cell_border(cell, border_color="D8D3C6", width_emu="7620"):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        existing = tcPr.find(f"{{{tcPr.nsmap['a']}}}{tag.split(':')[1]}")
        if existing is not None:
            tcPr.remove(existing)
        ln = OxmlElement(tag)
        ln.set("w", width_emu)
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        ln.set("algn", "ctr")
        solidFill = OxmlElement("a:solidFill")
        srgbClr = OxmlElement("a:srgbClr")
        srgbClr.set("val", border_color)
        solidFill.append(srgbClr)
        ln.append(solidFill)
        prstDash = OxmlElement("a:prstDash")
        prstDash.set("val", "solid")
        ln.append(prstDash)
        tcPr.append(ln)


def add_styled_table(sp: SlidePair, x, y, w, h, col_widths, rows_data):
    """rows_data: list of row lists; each cell tuple = (text, font, size, color, bold, bg, align)."""
    nrows = len(rows_data)
    ncols = len(col_widths)
    tbl_shp = sp.s.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = tbl_shp.table
    # Remove PowerPoint default blue styleId so our Euclidean colors rule
    tblPr = tbl._tbl.tblPr
    if tblPr is not None:
        style_id = tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId")
        if style_id is not None:
            tblPr.remove(style_id)
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)

    row_h = h / nrows
    col_tags = "".join(f'<col style="width:{cw:.4f}in;">' for cw in col_widths)
    tr_html = []
    for ri, row in enumerate(rows_data):
        tbl.rows[ri].height = Inches(row_h)
        td_html = []
        for ci, (text, font, size, color, bold, bg, align) in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.09)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            set_pptx_cell_border(cell)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = align
            r = p.add_run()
            r.text = text
            r.font.name = font
            r.font.size = Pt(size)
            r.font.bold = bold
            r.font.color.rgb = color

            align_css = {PP_ALIGN.LEFT: "left", PP_ALIGN.CENTER: "center", PP_ALIGN.RIGHT: "right"}.get(align, "left")
            fw = "700" if bold else "400"
            td_html.append(
                f'<td style="background:{rgb_hex(bg)};color:{rgb_hex(color)};font-family:\'{font}\',sans-serif;'
                f'font-size:{size}pt;font-weight:{fw};text-align:{align_css};height:{row_h:.4f}in;">'
                f'{html_mod.escape(text)}</td>'
            )
        tr_html.append(f'<tr>{"".join(td_html)}</tr>')

    sp.emit_html(
        f'<table class="etbl" style="left:{x:.4f}in;top:{y:.4f}in;width:{w:.4f}in;height:{h:.4f}in;">'
        f'<colgroup>{col_tags}</colgroup>{"".join(tr_html)}</table>'
    )


# ---------------------------------------------------------------------------
# Slides 1..14
# ---------------------------------------------------------------------------
def build_slide_01(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    set_bg(sp, C_BG)

    add_rect(sp, 0.40, 0.38, 12.533, 6.74, fill=None, line=C_RULE, line_pt=0.8)
    for cx, cy in [(0.40, 0.38), (12.933, 0.38), (0.40, 7.12), (12.933, 7.12), (7.48, 0.38), (7.48, 7.12)]:
        add_crosshair(sp, cx, cy, size=0.18, color=C_INK, pt=1.0)
    add_vline(sp, 7.48, 0.38, 6.74, color=C_RULE, pt=0.8)

    x = 0.72
    x += add_pill(sp, x, 0.64, "USTH · ICT", fg=C_INK, bg=C_CARD_ALT, border=C_RULE, size=10.5, h=0.32) + 0.14
    x += add_pill(sp, x, 0.64, "DISTRIBUTED SYSTEMS", fg=C_COBALT, bg=C_COBALT_BG, size=10.5, h=0.32) + 0.14
    add_pill(sp, x, 0.64, "TOPIC 7", fg=C_TERRA, bg=C_TERRA_BG, size=10.5, h=0.32)

    add_text(sp, 0.72, 1.12, 6.50, 1.38,
             "File Synchronization\nSoftware over MPI",
             font=F_SERIF, size=36, color=C_INK, bold=True, line_spacing=1.08)
    add_hline(sp, 0.72, 2.52, 1.5, color=C_COBALT, pt=2.4)

    add_text(sp, 0.72, 2.68, 6.48, 0.80,
             "Instead of resending a whole file after a small edit, mpi-rsync copies\n"
             "only changed blocks in C over MPI — inspired by rsync.",
             font=F_SANS, size=13.5, color=C_MUTED, line_spacing=1.24)

    add_rect(sp, 0.72, 3.55, 6.46, 0.44, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_rich_lines(sp, 0.86, 3.56, 6.20, 0.42, [[
        ("Lecturer: ", F_MONO, 12.0, C_COBALT, True, False),
        ("Trần Giang Sơn", F_SANS, 13.5, C_INK, True, False),
        ("   ·   Ref: ", F_SANS, 12.0, C_MUTED, False, False),
        ("rsync.samba.org", F_MONO, 11.5, C_TEAL, True, False),
    ]], anchor=MSO_ANCHOR.MIDDLE)

    add_text(sp, 0.72, 4.10, 6.46, 0.26,
             "TEAM MEMBERS (6)", font=F_MONO, size=10.5, color=C_COBALT, bold=True)
    members = [
        ("Nghiêm Trọng Quốc Anh", "23BA14004 · Leader"),
        ("Nguyễn Trung Hiếu",     "22BA13138"),
        ("Dương Đình Phong",      "23BA14228"),
        ("Đặng Gia Phúc",         "23BA14231"),
        ("Nguyễn Minh Quang",     "23BA14243"),
        ("Nguyễn Tiến Đạt",       "22BA13066"),
    ]
    for i, (name, meta) in enumerate(members):
        col = i % 2
        row = i // 2
        mx = 0.72 + col * 3.28
        my = 4.42 + row * 0.84
        is_lead = (i == 0)
        add_rect(sp, mx, my, 3.16, 0.74,
                 fill=C_CARD if not is_lead else C_COBALT_BG,
                 line=C_COBALT if is_lead else C_RULE, line_pt=0.9, rounded=True)
        add_text(sp, mx + 0.12, my + 0.08, 2.94, 0.30, name,
                 font=F_SANS, size=13.0, color=C_INK, bold=True)
        add_text(sp, mx + 0.12, my + 0.40, 2.94, 0.26, meta,
                 font=F_MONO, size=11.0, color=C_COBALT if is_lead else C_MUTED, bold=is_lead)

    add_text(sp, 7.72, 0.64, 4.95, 0.28,
             "FIG 0.1 — TOPOLOGY & DELTA GEOMETRY",
             font=F_MONO, size=10.2, color=C_MUTED, bold=True)
    add_picture_fit(sp, os.path.join(ASSETS, "cover_sync_geometry.png"),
                    7.66, 1.00, 5.02, 4.12)

    add_rect(sp, 7.72, 5.22, 4.92, 1.66, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_rich_lines(sp, 7.88, 5.28, 4.64, 1.54, [
        [("Scope: ", F_MONO, 11.8, C_COBALT, True, False),
         ("1 Sender (Rank 0) -> N-1 Receivers", F_SANS, 12.6, C_INK, False, False)],
        [("Core:  ", F_MONO, 11.8, C_TEAL, True, False),
         ("O(1) Rolling Adler-32 + SHA-256 + Rename", F_SANS, 12.6, C_INK, False, False)],
        [("Proof: ", F_MONO, 11.8, C_TERRA, True, False),
         ("93.2–97.7% payload saved · 11/11 tests", F_SANS, 12.6, C_INK, False, False)],
    ], space_after=6, anchor=MSO_ANCHOR.MIDDLE)
    return sp


def build_slide_02(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 2, 14, "01 · THE PROBLEM",
                        "Why Copying Whole Files Wastes Network Bandwidth", accent=C_TERRA)

    add_rect(sp, 0.65, 1.40, 6.08, 1.72, fill=C_TERRA_BG, line=C_TERRA, line_pt=0.95, rounded=True)
    add_pill(sp, 0.85, 1.54, "NAIVE FULL COPY", fg=C_TERRA, bg=C_CARD, border=C_TERRA, w=1.95, h=0.31, size=10.5)
    add_text(sp, 0.85, 1.94, 5.70, 1.10,
             "Suppose you add just 4 bytes at the start of a 1 MB file.\n"
             "Full copy resends all 1,048,580 B — even though 99.99% is unchanged, only shifted 4 bytes forward.",
             font=F_SANS, size=13.2, color=C_INK, line_spacing=1.22)

    add_rect(sp, 0.65, 3.24, 6.08, 1.96, fill=C_TEAL_BG, line=C_TEAL, line_pt=0.95, rounded=True)
    add_pill(sp, 0.85, 3.38, "MPI-RSYNC DELTA APPROACH", fg=C_TEAL, bg=C_CARD, border=C_TEAL, w=2.68, h=0.31, size=10.5)
    add_text(sp, 0.85, 3.78, 5.70, 1.34,
             "Receiver splits its old file into 4 KB pieces and sends short IDs to Rank 0. Rank 0 matches reused pieces — even when shifted — and sends only new bytes + piece IDs (93–98% less data).",
             font=F_SANS, size=13.2, color=C_INK, line_spacing=1.22)

    add_rect(sp, 0.65, 5.32, 6.08, 1.58, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 0.85, 5.42, 5.70, 0.28,
             "HOW SYNC & TRANSMISSION WORK", font=F_MONO, size=10.2, color=C_COBALT, bold=True)
    add_rich_lines(sp, 0.85, 5.72, 5.70, 1.12, [
        [("• One-way: ", F_SANS, 12.6, C_INK, True, False),
         ("Sender (Rank 0) pushes to Receivers (Ranks 1..N-1).", F_SANS, 12.6, C_MUTED, False, False)],
        [("• Scope:   ", F_SANS, 12.6, C_INK, True, False),
         ("Single file or nested folders, keeping mode & times.", F_SANS, 12.6, C_MUTED, False, False)],
        [("• Stack:   ", F_SANS, 12.6, C_INK, True, False),
         ("100% C99 over MPI (no sockets or external crypto).", F_SANS, 12.6, C_MUTED, False, False)],
    ], space_after=4)

    add_rect(sp, 6.95, 1.40, 5.73, 5.50, fill=C_BG, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 7.15, 1.52, 5.34, 0.28,
             "FIG 1.1 — FULL COPY VS. ALIGNED BLOCK REUSE",
             font=F_MONO, size=10.0, color=C_MUTED, bold=True)
    px, py, pw, ph = add_picture_fit(sp, os.path.join(ASSETS, "delta_concept.png"),
                                     7.08, 1.86, 5.48, 3.85)
    # Direct diagram annotations anchored inside open ivory zones of delta_concept.png
    add_pill(sp, px + 0.33 * pw, py + 0.03 * ph, "Full copy (100%)",
             fg=C_INK, bg=C_CARD, border=C_RULE, w=1.56, h=0.27, size=10.2, font=F_SANS)
    add_pill(sp, px + 0.61 * pw, py + 0.14 * ph, "Only edited bytes",
             fg=C_TERRA, bg=C_TERRA_BG, border=C_TERRA, w=1.65, h=0.27, size=10.2, font=F_SANS)
    add_pill(sp, px + 0.03 * pw, py + 0.635 * ph, "Old file (basis)",
             fg=C_COBALT, bg=C_COBALT_BG, border=C_COBALT, w=1.44, h=0.25, size=10.0, font=F_SANS)
    add_pill(sp, px + 0.03 * pw, py + 0.800 * ph, "New file (shifted)",
             fg=C_TEAL, bg=C_TEAL_BG, border=C_TEAL, w=1.54, h=0.25, size=10.0, font=F_SANS)

    add_hline(sp, 7.15, 5.86, 5.34, color=C_RULE, pt=0.8)
    add_rich_lines(sp, 7.15, 5.96, 5.34, 0.84, [
        [("Teal blocks: ", F_MONO, 11.8, C_TEAL, True, False),
         ("unchanged pieces reused by ID, even shifted", F_SANS, 12.6, C_INK, False, False)],
        [("Terracotta:  ", F_MONO, 11.8, C_TERRA, True, False),
         ("only newly added or edited bytes sent via MPI", F_SANS, 12.6, C_INK, False, False)],
    ], space_after=5)
    return sp


def build_slide_03(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 3, 14, "02 · ARCHITECTURE",
                        "MPI Star Topology & Four Clean C99 Modules", accent=C_COBALT)

    add_rect(sp, 0.65, 1.40, 6.72, 3.38, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 0.85, 1.50, 6.30, 0.28,
             "STAR FAN-OUT OVER MPI_COMM_WORLD", font=F_MONO, size=10.2, color=C_COBALT, bold=True)

    add_rect(sp, 0.85, 2.22, 2.22, 1.88, fill=C_COBALT_BG, line=C_COBALT, line_pt=1.3, rounded=True)
    add_text(sp, 0.96, 2.34, 2.02, 0.30, "Rank 0 · Sender", font=F_SANS, size=13.5, color=C_COBALT, bold=True)
    add_text(sp, 0.96, 2.70, 2.02, 1.32,
             "• Scan source tree\n• Bcast manifest\n• Build SigTable\n• Encode & stream",
             font=F_SANS, size=12.4, color=C_INK, line_spacing=1.24)

    add_hline(sp, 3.07, 3.16, 0.62, color=C_INK, pt=1.5)
    add_vline(sp, 3.69, 2.32, 1.72, color=C_INK, pt=1.5)
    add_arrow_h(sp, 3.69, 4.35, 2.32, color=C_TEAL, pt=1.5)
    add_arrow_h(sp, 3.69, 4.35, 4.04, color=C_TEAL, pt=1.5)
    add_text(sp, 3.08, 1.82, 1.32, 0.44, "MPI_Bcast +\nTagged P2P", font=F_MONO, size=9.6,
             color=C_MUTED, align=PP_ALIGN.CENTER, line_spacing=1.12)

    for ry, title, sub in [
        (1.86, "Rank 1 · Receiver", "Own basis -> SKIP/FULL/DELTA\nRebuild & atomic rename()"),
        (3.46, "Rank N-1 · Receiver", "Independent basis (%r)\nVerify & stats report"),
    ]:
        add_rect(sp, 4.38, ry, 2.78, 1.14, fill=C_TEAL_BG, line=C_TEAL, line_pt=1.2, rounded=True)
        add_text(sp, 4.50, ry + 0.08, 2.56, 0.30, title, font=F_SANS, size=13.0, color=C_TEAL, bold=True)
        add_text(sp, 4.50, ry + 0.40, 2.56, 0.68, sub, font=F_SANS, size=11.8, color=C_INK, line_spacing=1.20)

    add_rect(sp, 7.56, 1.40, 5.12, 3.38, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 7.74, 1.50, 4.76, 0.28,
             "WHY MPI INSTEAD OF TCP SOCKETS OR RPC?", font=F_MONO, size=10.0, color=C_COBALT, bold=True)

    add_styled_table(sp, 7.72, 1.86, 4.80, 2.76, [1.38, 3.42], [
        [("Transport", F_SANS, 12.0, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT),
         ("Fit for Topic 7", F_SANS, 12.0, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT)],
        [("TCP Socket", F_SANS, 12.0, C_INK, True, C_BG, PP_ALIGN.LEFT),
         ("Raw stream: manual framing & multi-peer loops.", F_SANS, 11.8, C_INK, False, C_BG, PP_ALIGN.LEFT)],
        [("RPC", F_SANS, 12.0, C_INK, True, C_BG, PP_ALIGN.LEFT),
         ("Good for short calls; heavy for big file streams.", F_SANS, 11.8, C_INK, False, C_BG, PP_ALIGN.LEFT)],
        [("MPI (Chosen)", F_SANS, 12.0, C_COBALT, True, C_COBALT_BG, PP_ALIGN.LEFT),
         ("Ranked peers, tags per type, 1-shot MPI_Bcast.", F_SANS, 11.8, C_INK, False, C_COBALT_BG, PP_ALIGN.LEFT)],
    ])

    add_text(sp, 0.65, 4.88, 12.0, 0.26,
             "MODULAR CODE STRUCTURE (source/)", font=F_MONO, size=10.2, color=C_MUTED, bold=True)
    modules = [
        ("01 · source/app/", "main.c · protocol.h · sync.c",
         "CLI flags, %r rank dirs, contracts, 4-phase loop.", C_COBALT),
        ("02 · source/algo/", "hash.c · delta.c",
         "O(1) Adler-32, built-in SHA-256, streaming delta.", C_TERRA),
        ("03 · source/net/", "mpi_io.c",
         "Chunked MPI wrappers + exact byte counters.", C_TEAL),
        ("04 · source/fs/", "files.c",
         "Manifest walk, mkstemp(), fsync, atomic rename().", C_INK),
    ]
    for i, (m_title, m_files, m_desc, m_clr) in enumerate(modules):
        mx = 0.65 + i * 3.06
        add_rect(sp, mx, 5.18, 2.86, 1.70, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
        add_rect(sp, mx, 5.18, 2.86, 0.07, fill=m_clr)
        add_text(sp, mx + 0.14, 5.30, 2.58, 0.28, m_title, font=F_MONO, size=11.5, color=m_clr, bold=True)
        add_text(sp, mx + 0.14, 5.60, 2.58, 0.28, m_files, font=F_MONO, size=9.8, color=C_MUTED)
        add_text(sp, mx + 0.14, 5.92, 2.58, 0.88, m_desc, font=F_SANS, size=12.4, color=C_INK, line_spacing=1.20)
    return sp


def build_slide_04(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 4, 14, "03 · PROTOCOL",
                        "Four-Phase MPI Protocol & Deadlock-Free Tags", accent=C_COBALT)

    add_rect(sp, 0.65, 1.40, 7.60, 5.50, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 0.86, 1.50, 7.2, 0.26,
             "MESSAGE EXCHANGE SEQUENCE PER RECEIVER RANK", font=F_MONO, size=10.0, color=C_COBALT, bold=True)

    lx_s, lx_r = 1.85, 6.95
    add_rect(sp, lx_s - 1.00, 1.82, 2.00, 0.42, fill=C_COBALT, rounded=True)
    add_text(sp, lx_s - 1.00, 1.82, 2.00, 0.42, "Rank 0 (Sender)", font=F_SANS, size=12.5,
             color=C_DARK_TEXT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_rect(sp, lx_r - 1.00, 1.82, 2.00, 0.42, fill=C_TEAL, rounded=True)
    add_text(sp, lx_r - 1.00, 1.82, 2.00, 0.42, "Rank r (Receiver)", font=F_SANS, size=12.5,
             color=C_DARK_TEXT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_vline(sp, lx_s, 2.24, 4.46, color=C_RULE, pt=1.2)
    add_vline(sp, lx_r, 2.24, 4.46, color=C_RULE, pt=1.2)

    msgs = [
        (2.68, True,  C_COBALT, "Phase 1 · MPI_Bcast(SyncConfig + Manifest)"),
        (3.26, False, C_TEAL,   "Phase 2 · Decision: SKIP / FULL / DELTA (TAG 30)"),
        (3.84, False, C_TERRA,  "If DELTA · BlockSig[] of 4 KiB blocks (TAG 40)"),
        (4.42, True,  C_COBALT, "Phase 3 · Full 64 KiB stream or Delta ops (50/60)"),
        (5.00, False, C_TEAL,   "Phase 4 · SHA-256 status -> rename() (TAG 70)"),
    ]
    for my, s_to_r, clr, label in msgs:
        if s_to_r:
            add_arrow_h(sp, lx_s, lx_r, my, color=clr, pt=1.5)
        else:
            add_arrow_h(sp, lx_r, lx_s, my, color=clr, pt=1.5)
        add_rect(sp, 2.00, my - 0.31, 4.80, 0.25, fill=C_CARD)
        add_text(sp, 1.92, my - 0.32, 4.96, 0.26, label, font=F_SANS, size=11.6,
                 color=clr, bold=True, align=PP_ALIGN.CENTER)

    # Receiver runs optional --delete locally BEFORE collective MPI_Barrier
    add_pill(sp, lx_r - 1.25, 5.20, "Local on Rank r: --delete",
             fg=C_TERRA, bg=C_TERRA_BG, border=C_TERRA, w=2.28, h=0.26, size=10.2, font=F_SANS)

    # Symmetric horizontal barrier bar across both axes (NOT a 1-way arrow)
    my_bar = 5.84
    add_barrier_bar(sp, lx_s, lx_r, my_bar, color=C_INK, pt=1.6)
    add_rect(sp, 2.02, my_bar - 0.34, 4.76, 0.26, fill=C_CARD)
    add_text(sp, 1.92, my_bar - 0.35, 4.96, 0.28,
             "Collective · MPI_Barrier(MPI_COMM_WORLD)",
             font=F_SANS, size=11.6, color=C_INK, bold=True, align=PP_ALIGN.CENTER)

    # Phase Summary TAG_STATS
    my_end = 6.46
    add_arrow_h(sp, lx_r, lx_s, my_end, color=C_MUTED, pt=1.5)
    add_rect(sp, 2.02, my_end - 0.31, 4.76, 0.25, fill=C_CARD)
    add_text(sp, 1.92, my_end - 0.32, 4.96, 0.26,
             "Summary · SyncStats & elapsed ms (TAG_STATS)",
             font=F_SANS, size=11.6, color=C_MUTED, bold=True, align=PP_ALIGN.CENTER)

    add_text(sp, 8.44, 1.40, 4.24, 0.26,
             "MPI TAG CONTRACT (protocol.h)", font=F_MONO, size=10.0, color=C_COBALT, bold=True)

    tag_rows = [
        [("Tag", F_MONO, 10.5, C_DARK_TEXT, True, C_DARK, PP_ALIGN.CENTER),
         ("Identifier", F_MONO, 10.5, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT),
         ("Payload", F_SANS, 10.5, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT)],
    ]
    raw_tags = [
        ("10", "TAG_CONFIG", "Turn signal"),
        ("20", "TAG_MANIFEST", "Reserved (Bcast)"),
        ("30", "TAG_DECISION", "SKIP / FULL / DELTA"),
        ("40", "TAG_SIGNATURES", "Count + BlockSig[]"),
        ("50", "TAG_FULL_DATA", "Raw 64 KiB chunks"),
        ("60", "TAG_DELTA_DATA", "Ops + literal bytes"),
        ("70", "TAG_VERIFY", "SHA-256 OK / FAIL"),
        ("80", "TAG_STATS", "SyncStats struct"),
    ]
    for ri, (t_num, t_id, t_pay) in enumerate(raw_tags):
        bg = C_CARD if ri % 2 == 0 else C_CARD_ALT
        tag_rows.append([
            (t_num, F_MONO, 10.5, C_INK, False, bg, PP_ALIGN.CENTER),
            (t_id, F_MONO, 9.8, C_INK, True, bg, PP_ALIGN.LEFT),
            (t_pay, F_SANS, 10.8, C_MUTED, False, bg, PP_ALIGN.LEFT),
        ])
    add_styled_table(sp, 8.44, 1.72, 4.24, 3.36, [0.50, 2.02, 1.72], tag_rows)

    add_rect(sp, 8.44, 5.22, 4.24, 1.68, fill=C_DARK, rounded=True)
    add_text(sp, 8.62, 5.32, 3.88, 0.26,
             "KEY RULE: DO TAGS PREVENT DEADLOCK?", font=F_MONO, size=9.8, color=C_TERRA_SOFT, bold=True)
    add_text(sp, 8.62, 5.62, 3.88, 1.20,
             "No. Tags only label messages; mismatched send/recv branches still hang forever. Safety requires symmetric state transitions & collectives.",
             font=F_SANS, size=12.4, color=C_DARK_TEXT, line_spacing=1.22)
    return sp


def build_slide_05(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 5, 14, "04 · DECISION & HASHING",
                        "Smart Mode Selection & O(1) Rolling Checksum", accent=C_TEAL)

    add_text(sp, 0.65, 1.38, 5.65, 0.26,
             "PER-FILE RECEIVER LOGIC (choose_action)", font=F_MONO, size=10.0, color=C_TEAL, bold=True)
    decisions = [
        ("1. ACTION_SKIP", C_TEAL, C_TEAL_BG,
         "When: Size & mtime match (or SHA-256 via --checksum).\n"
         "Cost: 0 file bytes sent; fixes mode bits if needed."),
        ("2. ACTION_FULL", C_COBALT, C_COBALT_BG,
         "When: Missing dst, --full-only, or size < 2 * block_size.\n"
         "Cost: Streams entire file in 64 KiB chunks."),
        ("3. ACTION_DELTA", C_TERRA, C_TERRA_BG,
         "When: Old & new files >= 2 * block_size (8 KiB) & differ.\n"
         "Cost: Sends 44 B/block IDs -> streams delta only."),
    ]
    for i, (dt, clr, bg, desc) in enumerate(decisions):
        dy = 1.70 + i * 1.44
        add_rect(sp, 0.65, dy, 5.65, 1.32, fill=bg, line=clr, line_pt=0.95, rounded=True)
        add_text(sp, 0.83, dy + 0.09, 5.30, 0.30, dt, font=F_MONO, size=13.0, color=clr, bold=True)
        add_text(sp, 0.83, dy + 0.42, 5.30, 0.84, desc, font=F_SANS, size=12.6, color=C_INK, line_spacing=1.20)

    add_rect(sp, 0.65, 6.04, 5.65, 0.86, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_rich_lines(sp, 0.83, 6.08, 5.30, 0.78, [
        [("block_size ", F_MONO, 11.4, C_TERRA, True, False),
         ("(4 KiB def, -b): delta chunk size.", F_SANS, 12.2, C_INK, False, False)],
        [("CHUNK_SIZE ", F_MONO, 11.4, C_COBALT, True, False),
         ("(64 KiB fixed): I/O & MPI buffer.", F_SANS, 12.2, C_INK, False, False)],
    ], space_after=4, anchor=MSO_ANCHOR.MIDDLE)

    add_rect(sp, 6.50, 1.38, 6.18, 5.52, fill=C_DARK, rounded=True)
    add_crosshair(sp, 12.42, 1.62, size=0.14, color=C_DARK_MUTED, pt=0.9)
    add_text(sp, 6.76, 1.54, 5.55, 0.26,
             "TWO-LEVEL CHECKSUM ENGINE (algo/hash.c)", font=F_MONO, size=10.2, color=C_TEAL_SOFT, bold=True)

    add_rect(sp, 6.76, 1.88, 5.66, 2.86, fill=C_DARK_CARD, line=C_DARK_LINE, line_pt=0.85, rounded=True)
    add_text(sp, 6.96, 1.98, 5.26, 0.30,
             "Level 1 · Weak Rolling Checksum (32-bit, O(1))",
             font=F_SANS, size=13.5, color=C_DARK_TEXT, bold=True)
    add_text(sp, 6.96, 2.32, 5.26, 1.32,
             "• Fast 32-bit check sum per 4 KB window.\n"
             "• Slides 1 byte in O(1): drops old x_out, adds x_in without recounting all 4,096 bytes.\n"
             "• Recovers shifted blocks; filters for Level 2.",
             font=F_SANS, size=12.8, color=C_DARK_MUTED, line_spacing=1.22)
    add_rect(sp, 6.96, 3.70, 5.26, 0.90, fill=C_DARK, line=C_TEAL, line_pt=0.95, rounded=True)
    add_text(sp, 7.12, 3.74, 4.94, 0.82,
             "a' = (a - x_out + x_in) mod 2^16\n"
             "b' = (b - L·x_out + a') mod 2^16",
             font=F_MONO, size=13.4, color=C_TEAL_SOFT, bold=True, line_spacing=1.28, anchor=MSO_ANCHOR.MIDDLE)

    add_rect(sp, 6.76, 4.86, 5.66, 1.88, fill=C_DARK_CARD, line=C_DARK_LINE, line_pt=0.85, rounded=True)
    add_text(sp, 6.96, 4.96, 5.26, 0.30,
             "Level 2 · Strong Hash — Built-in SHA-256 (256-bit)",
             font=F_SANS, size=13.5, color=C_DARK_TEXT, bold=True)
    add_text(sp, 6.96, 5.30, 5.26, 1.36,
             "• Weak checksum only picks candidate buckets.\n"
             "• SHA-256 runs ONLY on weak hits (saves CPU).\n"
             "• Self-contained FIPS 180-4 (zero OpenSSL dep).",
             font=F_SANS, size=12.8, color=C_DARK_MUTED, line_spacing=1.24)
    return sp


def build_slide_06(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 6, 14, "05 · SLIDING WINDOW",
                        "How 1-Byte Sliding Recovers Shifted Blocks", accent=C_COBALT)

    add_rect(sp, 0.65, 1.38, 12.03, 5.52, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 0.88, 1.48, 11.5, 0.26,
             "EXAMPLE TRACE (4-LETTER PIECES SHOWN; REAL CODE USES 4,096 BYTES)",
             font=F_MONO, size=10.2, color=C_COBALT, bold=True)

    add_text(sp, 0.88, 1.86, 2.55, 0.56, "Old File\nat Receiver", font=F_SANS, size=13.0,
             color=C_TEAL, bold=True, line_spacing=1.12)
    basis_chars = list("ABCDEFGH")
    bw = 0.84
    bx0 = 3.68
    for idx, ch in enumerate(basis_chars):
        grp_clr = C_TEAL_BG if idx < 4 else C_COBALT_BG
        bdr_clr = C_TEAL if idx < 4 else C_COBALT
        gap = 0.16 if idx >= 4 else 0.0
        rx = bx0 + idx * bw + gap
        add_rect(sp, rx, 1.84, bw - 0.04, 0.52, fill=grp_clr, line=bdr_clr, line_pt=1.0)
        add_text(sp, rx, 1.84, bw - 0.04, 0.52, ch,
                 font=F_MONO, size=15.0, color=C_INK, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(sp, bx0, 2.38, 4 * bw - 0.04, 0.26, "Block 0 (ABCD)", font=F_MONO, size=11.0,
             color=C_TEAL, bold=True, align=PP_ALIGN.CENTER)
    add_text(sp, bx0 + 4 * bw + 0.16, 2.38, 4 * bw - 0.04, 0.26, "Block 1 (EFGH)", font=F_MONO, size=11.0,
             color=C_COBALT, bold=True, align=PP_ALIGN.CENTER)

    add_text(sp, 0.88, 2.86, 2.55, 0.56, "New File\nat Sender (+'xy')", font=F_SANS, size=13.0,
             color=C_INK, bold=True, line_spacing=1.12)
    src_chars = list("xyABCDEFGH")
    for idx, ch in enumerate(src_chars):
        if idx < 2:
            fg, bg, bdr = C_TERRA, C_TERRA_BG, C_TERRA
        elif idx < 6:
            fg, bg, bdr = C_TEAL, C_TEAL_BG, C_TEAL
        else:
            fg, bg, bdr = C_COBALT, C_COBALT_BG, C_COBALT
        rx = bx0 + idx * bw
        add_rect(sp, rx, 2.84, bw - 0.04, 0.52, fill=bg, line=bdr, line_pt=1.0)
        add_text(sp, rx, 2.84, bw - 0.04, 0.52, ch,
                 font=F_MONO, size=15.0, color=fg, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_rect(sp, bx0, 3.44, 2 * bw - 0.04, 0.36, fill=C_TERRA, rounded=True)
    add_text(sp, bx0, 3.44, 2 * bw - 0.04, 0.36, 'Send "xy"', font=F_MONO, size=10.8,
             color=C_DARK_TEXT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_rect(sp, bx0 + 2 * bw, 3.44, 4 * bw - 0.04, 0.36, fill=C_TEAL, rounded=True)
    add_text(sp, bx0 + 2 * bw, 3.44, 4 * bw - 0.04, 0.36, "Reuse Block 0 -> jump 4", font=F_MONO, size=11.0,
             color=C_DARK_TEXT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_rect(sp, bx0 + 6 * bw, 3.44, 4 * bw - 0.04, 0.36, fill=C_COBALT, rounded=True)
    add_text(sp, bx0 + 6 * bw, 3.44, 4 * bw - 0.04, 0.36, "Reuse Block 1 -> END", font=F_MONO, size=11.0,
             color=C_DARK_TEXT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_rect(sp, 0.88, 3.94, 11.57, 2.80, fill=C_CARD_ALT, line=C_RULE, line_pt=0.80, rounded=True)
    add_text(sp, 1.08, 4.02, 11.17, 0.24,
             "STEP-BY-STEP WALKTHROUGH — SLIDING 4-LETTER WINDOW LEFT TO RIGHT",
             font=F_MONO, size=10.2, color=C_COBALT, bold=True)
    add_rich_lines(sp, 1.08, 4.28, 11.17, 0.56, [
        [("• Old basis: ", F_SANS, 12.6, C_TEAL, True, False),
         ("ABCD (Block 0) + EFGH (Block 1)   |   ", F_MONO, 11.8, C_INK, True, False),
         ("• New source: ", F_SANS, 12.6, C_TERRA, True, False),
         ("xyABCDEFGH", F_MONO, 11.8, C_INK, True, False)],
    ], space_after=2)
    add_hline(sp, 1.08, 4.62, 11.17, color=C_RULE, pt=0.75)
    add_rich_lines(sp, 1.08, 4.68, 11.17, 1.44, [
        [("1. \"xyAB\": ", F_MONO, 12.2, C_TERRA, True, False),
         ("No match -> buffer 'x' as new byte, slide 1 byte right.", F_SANS, 12.8, C_INK, False, False)],
        [("2. \"yABC\": ", F_MONO, 12.2, C_TERRA, True, False),
         ("No match -> buffer 'y' as new byte, slide 1 byte right.", F_SANS, 12.8, C_INK, False, False)],
        [("3. \"ABCD\": ", F_MONO, 12.2, C_TEAL, True, False),
         ('Matches Block 0! Flush "xy" + emit MATCH(0), then jump 4 bytes.', F_SANS, 12.8, C_INK, False, False)],
        [("4. \"EFGH\": ", F_MONO, 12.2, C_COBALT, True, False),
         ("Matches Block 1! Emit MATCH(1) + END.", F_SANS, 12.8, C_INK, False, False)],
    ], line_spacing=1.18, space_after=4)

    add_rect(sp, 1.08, 6.20, 11.17, 0.44, fill=C_TEAL_BG, line=C_TEAL, line_pt=0.85, rounded=True)
    add_rich_lines(sp, 1.24, 6.20, 10.85, 0.44, [[
        ("Result: ", F_SANS, 12.8, C_TEAL, True, False),
        ('Receiver receives only "xy" + 2 tiny ops and stitches the full new file from old blocks.', F_SANS, 12.8, C_INK, False, False),
    ]], anchor=MSO_ANCHOR.MIDDLE)
    return sp


def build_slide_07(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 7, 14, "06 · RELIABILITY",
                        "Atomic Commit, SHA-256 Verification & Boundaries", accent=C_TEAL)

    add_rect(sp, 0.65, 1.38, 6.42, 0.68, fill=C_COBALT_BG, line=C_COBALT, line_pt=0.9, rounded=True)
    add_rich_lines(sp, 0.83, 1.40, 6.08, 0.64, [[
        ("Core rule: ", F_SANS, 12.2, C_COBALT, True, False),
        ("Never overwrite old files directly (crashes ruin them). Instead, Receiver follows 4 steps:", F_SANS, 12.2, C_INK, False, False),
    ]], anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.18)

    stages = [
        ("1 · Write to a Draft File", C_COBALT,
         "Writes incoming bytes into a temporary draft (.mpi_rsync_tmp_...) in the same folder."),
        ("2 · Flush & Check SHA-256", C_TEAL,
         "Forces data onto disk (fsync) and checks draft SHA-256 against the sender digest."),
        ("3 · Stay Safe on Error", C_TERRA,
         "If verification fails, deletes the temp draft — original file stays 100% untouched."),
        ("4 · Instant Swap (rename)", C_INK,
         "Restores mode/mtime and calls atomic rename() to replace destination cleanly."),
    ]
    for i, (st_title, clr, st_desc) in enumerate(stages):
        sy = 2.14 + i * 0.88
        add_rect(sp, 0.65, sy, 6.42, 0.80, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
        add_rect(sp, 0.65, sy, 0.08, 0.80, fill=clr)
        add_text(sp, 0.86, sy + 0.04, 6.05, 0.27, st_title, font=F_SANS, size=12.8, color=clr, bold=True)
        add_text(sp, 0.86, sy + 0.31, 6.05, 0.46, st_desc, font=F_SANS, size=11.8, color=C_INK, line_spacing=1.16)

    add_rect(sp, 0.65, 5.70, 6.42, 1.20, fill=C_TERRA_BG, line=C_TERRA, line_pt=0.9, rounded=True)
    add_text(sp, 0.83, 5.78, 6.08, 0.26, "TYPE CONFLICT & --delete SAFETY",
             font=F_MONO, size=10.2, color=C_TERRA, bold=True)
    add_text(sp, 0.83, 6.06, 6.08, 0.80,
             "File-vs-dir conflicts fail safely without --delete. Even with --delete, the new file is staged and SHA-256 verified BEFORE deleting old trees.",
             font=F_SANS, size=12.0, color=C_INK, line_spacing=1.18)

    add_rect(sp, 7.28, 1.38, 5.40, 3.74, fill=C_BG, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 7.46, 1.48, 5.04, 0.26,
             "FIG 6.1 — VERIFIED STAGING TO ATOMIC SWAP", font=F_MONO, size=10.0, color=C_MUTED, bold=True)
    px, py, pw, ph = add_picture_fit(sp, os.path.join(ASSETS, "atomic_commit.png"),
                                     7.42, 1.78, 5.12, 2.74)
    # Place clear direct labels inside all 3 squares (below shield & arrowhead)
    add_text(sp, px + 0.221 * pw - 0.65, py + 0.56 * ph - 0.16, 1.30, 0.32, "Draft tmp",
             font=F_SANS, size=13.0, color=C_INK, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(sp, px + 0.587 * pw - 0.65, py + 0.58 * ph - 0.16, 1.30, 0.32, "Target dst",
             font=F_SANS, size=13.0, color=C_COBALT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(sp, px + 0.857 * pw - 0.65, py + 0.545 * ph - 0.18, 1.30, 0.36, "Old copy",
             font=F_SANS, size=13.0, color=C_DARK_TEXT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_text(sp, 7.46, 4.58, 5.04, 0.48,
             "Draft passes SHA-256 check -> swaps into target slot while keeping old copy safe.",
             font=F_SANS, size=11.4, color=C_MUTED, align=PP_ALIGN.CENTER, line_spacing=1.18)

    add_rect(sp, 7.28, 5.24, 5.40, 1.66, fill=C_DARK, rounded=True)
    add_text(sp, 7.48, 5.34, 5.00, 0.26, "HONEST FAILURE BOUNDARIES",
             font=F_MONO, size=10.2, color=C_TEAL_SOFT, bold=True)
    add_text(sp, 7.48, 5.64, 5.00, 1.20,
             "• Atomicity is per-file (POSIX rename), not tree-wide.\n"
             "• Rank failure triggers fail-stop MPI_Abort (no silent hang).\n"
             "• Recovery = safe re-run: committed files SKIP automatically.",
             font=F_SANS, size=12.0, color=C_DARK_TEXT, line_spacing=1.22)
    return sp


def build_slide_08(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 8, 14, "07 · VERIFICATION",
                        "Strict C99 Build, CLI & 11 End-to-End Scenarios", accent=C_COBALT)

    add_rect(sp, 0.65, 1.38, 5.95, 1.34, fill=C_DARK, rounded=True)
    add_text(sp, 0.85, 1.46, 5.55, 0.26, "QUICK START & VERIFICATION COMMANDS",
             font=F_MONO, size=10.0, color=C_TEAL_SOFT, bold=True)
    add_text(sp, 0.85, 1.76, 5.55, 0.88,
             "cd source && make && make test-mpi\n"
             "mpirun -np 2 ./bin/mpi_rsync -v src/ dst/\n"
             "mpirun -np 3 ./bin/mpi_rsync src/ /tmp/dst_%r",
             font=F_MONO, size=11.2, color=C_DARK_TEXT, line_spacing=1.26)

    add_rect(sp, 6.80, 1.38, 5.88, 1.34, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 7.00, 1.46, 5.48, 0.26, "UNIT TESTS (test_unit) & CLI FLAGS",
             font=F_MONO, size=10.0, color=C_COBALT, bold=True)
    add_text(sp, 7.00, 1.76, 5.48, 0.88,
             "• Unit checks: FIPS SHA-256, 1-byte slide, 7 delta round-trips (up to 600 KiB), weak collision check, manifest sort.\n"
             "• Flags: -b N, --delete, --checksum, --full-only, --dry-run, -v",
             font=F_SANS, size=11.8, color=C_INK, line_spacing=1.22)

    add_text(sp, 0.65, 2.84, 12.03, 0.26,
             "11 INTEGRATION SCENARIOS GROUPED INTO 3 TEST CLUSTERS (OPEN MPI 5.0.11 & MOCK MPI)",
             font=F_MONO, size=10.2, color=C_TEAL, bold=True)

    clusters = [
        ("CLUSTER 1 · BASIC & IDEMPOTENT", "Scenarios 01 – 03", C_COBALT, C_COBALT_BG, [
            ("01 · Single file: ", "Creates missing destination file; cmp byte-equal."),
            ("02 · Nested tree: ", "Empty dir, 0 B file, 1 MiB binary, mode 751 kept."),
            ("03 · Idempotent re-sync: ", "Second run reports 3 SKIP, 0 FULL, 0 DELTA."),
        ]),
        ("CLUSTER 2 · DELTA & SHIFTED BLOCKS", "Scenarios 04 – 05, 09", C_TERRA, C_TERRA_BG, [
            ("04 · 1% middle edit: ", "2 MiB with --checksum runs 1 DELTA (>90% saved)."),
            ("05 · Shifted (200 B): ", "200 B prepended to 1 MiB -> rolling recovers all."),
            ("09 · Large prepend (300 KiB): ", "Literal run >64 KiB buffer streams cleanly."),
        ]),
        ("CLUSTER 3 · MULTI-RANK & SAFETY", "Scenarios 06–08, 10–11", C_TEAL, C_TEAL_BG, [
            ("06 · --delete cleanup: ", "Removes extra files & deep stale subtrees."),
            ("07–08 · 3 ranks (--dry-run/%r): ", "Rank 1 FULL while Rank 2 DELTA cleanly."),
            ("10–11 · Conflict & symlink: ", "SHA-256 verifies before replace; skips symlinks."),
        ]),
    ]
    for ci, (c_title, c_sub, c_clr, c_bg, items) in enumerate(clusters):
        cx = 0.65 + ci * 4.09
        add_rect(sp, cx, 3.16, 3.85, 3.04, fill=C_CARD, line=c_clr, line_pt=1.0, rounded=True)
        add_rect(sp, cx, 3.16, 3.85, 0.08, fill=c_clr)
        add_text(sp, cx + 0.16, 3.30, 3.53, 0.26, c_title, font=F_MONO, size=10.6, color=c_clr, bold=True)
        add_pill(sp, cx + 0.16, 3.60, c_sub, fg=c_clr, bg=c_bg, w=2.55, h=0.28, size=10.0, font=F_MONO)
        rich_items = [
            [(lbl, F_SANS, 12.6, c_clr, True, False),
             (desc, F_SANS, 12.6, C_INK, False, False)]
            for lbl, desc in items
        ]
        add_rich_lines(sp, cx + 0.16, 3.98, 3.53, 2.12, rich_items, line_spacing=1.22, space_after=8)

    add_rect(sp, 0.65, 6.32, 12.03, 0.56, fill=C_COBALT_BG, line=C_COBALT, line_pt=1.0, rounded=True)
    add_text(sp, 0.85, 6.32, 11.63, 0.56,
             "Result: 11/11 Integration Scenarios + Unit Tests Pass Byte-for-Byte (cmp / diff -r)",
             font=F_MONO, size=12.4, color=C_COBALT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    return sp


def build_slide_09(prs):
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 9, 14, "08 · BENCHMARK & ANALYSIS",
                        "93–98% Payload Reduction & Exact Byte Accounting", accent=C_TEAL)

    add_rect(sp, 0.65, 1.36, 12.03, 3.34, fill=C_BG, line=C_RULE, line_pt=0.85, rounded=True)
    add_picture_fit(sp, os.path.join(ASSETS, "benchmark_chart.png"),
                    0.78, 1.42, 11.77, 3.22)

    add_rect(sp, 0.65, 4.82, 6.18, 2.08, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 0.83, 4.90, 5.82, 0.26,
             "EXACT BYTE BUDGET (1 MiB · 1% EDIT -> 30,292 B vs 1,049,184 B)",
             font=F_MONO, size=9.8, color=C_TEAL, bold=True)
    add_rich_lines(sp, 0.83, 5.20, 5.82, 1.62, [
        [("• Metadata: ", F_SANS, 12.0, C_INK, True, False),
         ("SyncConfig (28) + Manifest (568) + 4 = 600 B", F_MONO, 10.6, C_MUTED, False, False)],
        [("• Sigs (256): ", F_SANS, 12.0, C_INK, True, False),
         ("4 B count + 256 × 44 B = 11,268 B", F_MONO, 10.6, C_MUTED, False, False)],
        [("• Delta ops: ", F_SANS, 12.0, C_INK, True, False),
         ("252 MATCH (2,016) + 4 LITERAL (16,392) + 16 B", F_MONO, 10.6, C_MUTED, False, False)],
        [("• Measured: ", F_SANS, 12.2, C_TEAL, True, False),
         ("30,292 B (-97.11% vs Full; exact bench.sh)", F_MONO, 11.0, C_TEAL, True, False)],
    ], space_after=5)

    add_rect(sp, 7.00, 4.82, 5.68, 2.08, fill=C_DARK, rounded=True)
    add_text(sp, 7.18, 4.90, 5.32, 0.26,
             "WHY IS DELTA ~2x SLOWER IN ms ON ONE LAPTOP?",
             font=F_MONO, size=9.8, color=C_TERRA_SOFT, bold=True)
    add_rich_lines(sp, 7.18, 5.20, 5.32, 1.62, [
        [("1. Local shared mem: ", F_SANS, 12.0, C_DARK_TEXT, True, False),
         ("Moves GB/s, so saving 32.8 MiB barely saves transfer time while hashing uses CPU.", F_SANS, 11.8, C_DARK_MUTED, False, False)],
        [("2. Over 100M LAN (est.): ", F_SANS, 12.0, C_TEAL_SOFT, True, False),
         ("33.6 MB full takes ~2.7 s vs ~0.06 s delta — network wins!", F_SANS, 11.8, C_DARK_TEXT, False, False)],
        [("3. 5% edit tested: ", F_SANS, 12.0, C_DARK_TEXT, True, False),
         ("1–32 MiB still saves 93.22%–93.73% bytes.", F_SANS, 11.8, C_DARK_MUTED, False, False)],
    ], space_after=5)
    return sp


def _build_demo_slide(prs, slide_num, kicker, title, accent, dark_accent,
                      fig_label, fig_tag, img_name, foot_left, foot_right,
                      callouts, m_actions, m_payload, m_result, takeaway):
    """Build one Live Demo slide with a framed screenshot and 1-2-3 callouts."""
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, slide_num, 14, kicker, title, accent=accent)

    # Left main frame (~8.12" wide): framed live terminal screenshot
    add_rect(sp, 0.65, 1.38, 8.12, 5.52, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
    add_text(sp, 0.83, 1.46, 5.50, 0.26, fig_label, font=F_MONO, size=9.8, color=accent, bold=True)
    add_text(sp, 6.35, 1.46, 2.26, 0.26, fig_tag, font=F_MONO, size=9.4, color=C_MUTED, align=PP_ALIGN.RIGHT)
    add_picture_fit(sp, os.path.join(SCREENSHOTS, img_name), 0.78, 1.76, 7.86, 4.74)
    add_text(sp, 0.83, 6.56, 6.00, 0.26, foot_left, font=F_MONO, size=9.2, color=C_MUTED)
    add_text(sp, 6.85, 6.56, 1.76, 0.26, foot_right, font=F_MONO, size=9.2, color=C_MUTED, align=PP_ALIGN.RIGHT)

    # Right column (3.70" wide): numbered 1-2-3 explanation + measured metrics
    add_text(sp, 8.98, 1.36, 3.70, 0.24, "WHAT EACH NUMBER SHOWS",
             font=F_MONO, size=9.8, color=accent, bold=True)
    for idx, (c_title, c_body) in enumerate(callouts):
        cy = 1.64 + idx * 1.25
        add_rect(sp, 8.98, cy, 3.70, 1.18, fill=C_CARD, line=C_RULE, line_pt=0.85, rounded=True)
        add_pill(sp, 9.10, cy + 0.08, str(idx + 1), fg=C_DARK_TEXT, bg=accent,
                 w=0.28, h=0.27, size=10.8, font=F_MONO)
        add_text(sp, 9.46, cy + 0.07, 3.10, 0.28, c_title,
                 font=F_SANS, size=13.2, color=accent, bold=True)
        add_text(sp, 9.10, cy + 0.37, 3.46, 0.77, c_body,
                 font=F_SANS, size=12.4, color=C_INK, line_spacing=1.18)

    add_rect(sp, 8.98, 5.40, 3.70, 1.50, fill=C_DARK, rounded=True)
    add_text(sp, 9.14, 5.47, 3.38, 0.24, "MEASURED METRICS (RANK 1)",
             font=F_MONO, size=9.8, color=dark_accent, bold=True)
    add_rich_lines(sp, 9.14, 5.73, 3.38, 0.70, [
        [("Actions: ", F_MONO, 10.6, C_DARK_MUTED, False, False),
         (m_actions, F_MONO, 10.6, C_DARK_TEXT, True, False)],
        [("Payload: ", F_MONO, 10.6, C_DARK_MUTED, False, False),
         (m_payload, F_MONO, 10.6, C_DARK_TEXT, True, False)],
        [("Result:  ", F_MONO, 10.6, C_DARK_MUTED, False, False),
         (m_result, F_MONO, 10.6, dark_accent, True, False)],
    ], line_spacing=1.16, space_after=2)
    add_hline(sp, 9.14, 6.45, 3.38, color=C_DARK_LINE, pt=0.75)
    add_text(sp, 9.14, 6.49, 3.38, 0.38, takeaway,
             font=F_SANS, size=11.6, color=C_DARK_TEXT, line_spacing=1.15)
    return sp


def build_slide_demo_full(prs):
    return _build_demo_slide(
        prs,
        slide_num=10,
        kicker="09 · LIVE DEMO 1/3 — FULL MODE",
        title="First Sync: Sending Complete Files to a New Folder",
        accent=C_COBALT,
        dark_accent=C_COBALT_SOFT,
        fig_label="FIG 9.1 — LIVE RUN: EMPTY DESTINATION (FULL COPY)",
        fig_tag="2 MPI RANKS · VERIFIED",
        img_name="demo_1_full.png",
        foot_left="Source: ./demo_src (dataset.bin = 1,048,576 B, readme.txt = 40 B)",
        foot_right="Block size: 4,096 B",
        callouts=[
            ("Launch Command",
             "Starts 2 MPI ranks. ./demo_dst is empty, so Rank 1 has no old blocks to reuse."),
            ("Per-File Decision",
             "Rank 1 picks FULL for both files and commits each safely via temp draft + SHA-256."),
            ("Measured Output",
             "Sends 1,048,616 B (1,049,800 B MPI) in 15.724 ms; verify = 0, diff OK."),
        ],
        m_actions="2 Full · 0 Delta · 0 Skip",
        m_payload="1,048,616 B -> 1,049,800 B",
        m_result="15.724 ms · 0 err · diff OK",
        takeaway="Baseline: full copy when destination starts empty.",
    )


def build_slide_demo_skip(prs):
    return _build_demo_slide(
        prs,
        slide_num=11,
        kicker="10 · LIVE DEMO 2/3 — SKIP MODE",
        title="Re-Sync Without Edits: Skipping Unchanged Files",
        accent=C_TEAL,
        dark_accent=C_TEAL_SOFT,
        fig_label="FIG 10.1 — LIVE RUN: UNCHANGED RE-SYNC (SKIP)",
        fig_tag="99.89% SAVED · VERIFIED",
        img_name="demo_2_skip.png",
        foot_left="Source & Dest: ./demo_src and ./demo_dst match in size + mtime",
        foot_right="Block size: 4,096 B",
        callouts=[
            ("Re-Run Command",
             "Runs the exact command with zero edits. Rank 0 broadcasts tiny manifest metadata."),
            ("Per-File Decision",
             "Size & timestamp match on both files, so Rank 1 chooses SKIP (0 file bytes sent)."),
            ("Measured Output",
             "Only 1,176 B of MPI headers cross in 9.717 ms — saving 99.89%, 0 errors."),
        ],
        m_actions="0 Full · 0 Delta · 2 Skip",
        m_payload="1,048,616 B -> 1,176 B MPI",
        m_result="99.89% saved · 9.717 ms · OK",
        takeaway="No-op re-run skips unchanged files cleanly.",
    )


def build_slide_demo_delta(prs):
    return _build_demo_slide(
        prs,
        slide_num=12,
        kicker="11 · LIVE DEMO 3/3 — DELTA MODE",
        title="1% Middle Edit: Sending Only the Changed Bytes",
        accent=C_TERRA,
        dark_accent=C_TERRA_SOFT,
        fig_label="FIG 11.1 — LIVE RUN: 1% MIDDLE EDIT (DELTA + SKIP)",
        fig_tag="97.06% SAVED · VERIFIED",
        img_name="demo_3_delta.png",
        foot_left="Edit: 10,485 B (~1%) written at offset 524,250 of dataset.bin",
        foot_right="Block size: 4,096 B",
        callouts=[
            ("Edit & --checksum",
             "Edits ~1% (10,485 B) mid-file (same size). --checksum forces a SHA-256 verify."),
            ("Per-File Decision",
             "readme.txt SKIPS. dataset.bin runs DELTA: Rank 1 sends 4 KB IDs, gets changed bytes."),
            ("Measured Output",
             "Rebuilds 1,048,616 B via 30,864 B MPI in 23.942 ms — 97.06% saved, diff OK."),
        ],
        m_actions="0 Full · 1 Delta · 1 Skip",
        m_payload="1,048,616 B -> 30,864 B MPI",
        m_result="97.06% saved · 23.942 ms · OK",
        takeaway="1% edit saves 97.06% bytes with 0 errors.",
    )


def build_slide_13(prs):
    """Slide 13: Conclusion, Honest Limitations & Future Improvements (from build_slide_10)."""
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 13, 14, "12 · CONCLUSION & ROADMAP",
                        "Honest Limitations, Future Work & Key Takeaways", accent=C_TERRA)

    add_rect(sp, 0.65, 1.40, 5.88, 4.30, fill=C_TERRA_BG, line=C_TERRA, line_pt=1.0, rounded=True)
    add_text(sp, 0.88, 1.54, 5.42, 0.28, "HONEST CURRENT LIMITATIONS",
             font=F_MONO, size=11.0, color=C_TERRA, bold=True)
    add_rich_lines(sp, 0.88, 1.94, 5.42, 3.62, [
        [("1. Sequential receivers: ", F_SANS, 13.8, C_INK, True, False),
         ("Rank 0 serves Rank 1..N-1 in turn (linear wall time with N).", F_SANS, 13.8, C_INK, False, False)],
        [("2. Raw MPI_BYTE structs: ", F_SANS, 13.8, C_INK, True, False),
         ("Assumes homogeneous cluster endianness & struct layout.", F_SANS, 13.8, C_INK, False, False)],
        [("3. Single-host timing: ", F_SANS, 13.8, C_INK, True, False),
         ("Measured on 1 host (Open MPI 5.0.11); 2-node Docker ready, LAN pending.", F_SANS, 13.8, C_INK, False, False)],
        [("4. Fail-stop & POSIX scope: ", F_SANS, 13.8, C_INK, True, False),
         ("Fatal error calls MPI_Abort; preserves 0777 & mtime, skips symlinks.", F_SANS, 13.8, C_INK, False, False)],
    ], line_spacing=1.28, space_after=14)

    add_rect(sp, 6.80, 1.40, 5.88, 4.30, fill=C_TEAL_BG, line=C_TEAL, line_pt=1.0, rounded=True)
    add_text(sp, 7.03, 1.54, 5.42, 0.28, "FUTURE IMPROVEMENTS (ROADMAP)",
             font=F_MONO, size=11.0, color=C_TEAL, bold=True)
    add_rich_lines(sp, 7.03, 1.94, 5.42, 3.62, [
        [("1. Non-blocking fan-out: ", F_SANS, 13.8, C_INK, True, False),
         ("Overlap transfers across multiple receivers via MPI_Isend / MPI_Irecv.", F_SANS, 13.8, C_INK, False, False)],
        [("2. Heterogeneous nodes: ", F_SANS, 13.8, C_INK, True, False),
         ("Replace raw structs with portable MPI Derived Datatypes.", F_SANS, 13.8, C_INK, False, False)],
        [("3. 2-host LAN benchmark: ", F_SANS, 13.8, C_INK, True, False),
         ("Measure over real Ethernet with docker/hostfile & tune block size B.", F_SANS, 13.8, C_INK, False, False)],
        [("4. Crash checkpoints: ", F_SANS, 13.8, C_INK, True, False),
         ("Resumable delta chunks + parent directory fsync().", F_SANS, 13.8, C_INK, False, False)],
    ], line_spacing=1.28, space_after=14)

    add_rect(sp, 0.65, 5.84, 12.03, 1.06, fill=C_DARK, rounded=True)
    add_text(sp, 0.88, 5.93, 11.57, 0.24, "KEY CONCLUSION",
             font=F_MONO, size=10.5, color=C_TEAL_SOFT, bold=True)
    add_text(sp, 0.88, 6.20, 11.57, 0.62,
             "mpi-rsync achieves rsync's 93–98% payload savings natively in C99 over MPI — combining O(1) rolling checksums, FIPS SHA-256 verification, atomic rename(), and 11/11 verified tests.",
             font=F_SANS, size=13.2, color=C_DARK_TEXT, line_spacing=1.22)
    return sp


def build_slide_14(prs):
    """Slide 14: 6-Member Contributions & Defense Readiness + Thank You / Q&A."""
    sp = SlidePair(prs.slides.add_slide(prs.slide_layouts[6]))
    add_euclidean_frame(sp, 14, 14, "13 · TEAM & Q&A",
                        "Team Contributions, Module Ownership & Questions", accent=C_COBALT)

    add_text(sp, 0.65, 1.36, 12.03, 0.26,
             "TEAM CONTRIBUTION & DEFENSE FOCUS (6 MEMBERS · TOPIC 7)",
             font=F_MONO, size=10.4, color=C_COBALT, bold=True)

    team_rows = [
        [("Member", F_SANS, 11.8, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT),
         ("Student ID", F_MONO, 11.2, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT),
         ("Module / Role", F_MONO, 11.2, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT),
         ("Key Area to Explain (Defense)", F_SANS, 11.8, C_DARK_TEXT, True, C_DARK, PP_ALIGN.LEFT)],
    ]
    raw_team = [
        ("Nghiêm Trọng Quốc Anh", "23BA14004", "Leader · app/main.c, protocol.h", "Slides 1–3 · Problem, MPI vs sockets/RPC, CLI & lifecycle"),
        ("Nguyễn Trung Hiếu",     "22BA13138", "net/mpi_io.c, app/sync.c",        "Slides 4, 10 · 4-phase MPI protocol, tags & deadlock rules"),
        ("Dương Đình Phong",      "23BA14228", "algo/hash.c",                     "Slide 5 · SKIP/FULL/DELTA, O(1) rolling hash & SHA-256"),
        ("Đặng Gia Phúc",         "23BA14231", "algo/delta.c",                    "Slides 6, 12 · 1-byte sliding window & file rebuild"),
        ("Nguyễn Minh Quang",     "23BA14243", "fs/files.c",                      "Slides 7, 11 · Manifest, mkstemp(), atomic rename, --delete"),
        ("Nguyễn Tiến Đạt",       "22BA13066", "tests/, docker/",                 "Slides 8–9, 13 · 11 E2E scenarios, byte budget & limits"),
    ]
    for ri, (m_name, m_id, m_mod, m_exp) in enumerate(raw_team):
        is_lead = (ri == 0)
        bg = C_COBALT_BG if is_lead else (C_CARD if ri % 2 == 1 else C_CARD_ALT)
        team_rows.append([
            (m_name, F_SANS, 12.2, C_INK, True, bg, PP_ALIGN.LEFT),
            (m_id, F_MONO, 11.0, C_MUTED, False, bg, PP_ALIGN.LEFT),
            (m_mod, F_MONO, 10.4, C_COBALT if is_lead else C_INK, is_lead, bg, PP_ALIGN.LEFT),
            (m_exp, F_SANS, 11.8, C_INK, False, bg, PP_ALIGN.LEFT),
        ])
    add_styled_table(sp, 0.65, 1.66, 12.03, 3.88, [2.70, 1.28, 3.05, 5.00], team_rows)

    add_rect(sp, 0.65, 5.68, 12.03, 1.22, fill=C_DARK, rounded=True)
    add_text(sp, 0.90, 5.76, 11.53, 0.56, "Thank You — Questions?",
             font=F_SERIF, size=28, color=C_DARK_TEXT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(sp, 0.90, 6.38, 11.53, 0.36,
             "Topic 7 · mpi-rsync (C99 + Open MPI 5.0.11)  ·  Lecturer: Trần Giang Sơn  ·  Ready for code & live walkthrough",
             font=F_SANS, size=12.6, color=C_TEAL_SOFT, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    return sp


HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Topic 7 · mpi-rsync (Euclidean Deck)</title>
<style>
@page {{
  size: 13.333in 7.5in;
  margin: 0;
}}
* {{
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}}
html, body {{
  background: #E5E0D5;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}}
.slide {{
  position: relative;
  width: 13.333in;
  height: 7.5in;
  overflow: hidden;
  page-break-after: always;
  break-after: page;
}}
.slide:last-child {{
  page-break-after: auto;
  break-after: auto;
}}
.box, .tb, .pill, .pic, .etbl, .svg-overlay {{
  position: absolute;
}}
.tb {{
  display: flex;
  flex-direction: column;
  padding: 0.02in;
  overflow: hidden;
}}
.pill {{
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  border-radius: 0.05in;
  white-space: nowrap;
}}
.svg-overlay {{
  left: 0;
  top: 0;
  width: 13.333in;
  height: 7.5in;
  pointer-events: none;
}}
.etbl {{
  table-layout: fixed;
  border-collapse: collapse;
}}
.etbl td {{
  border: 0.65pt solid #D8D3C6;
  padding: 0.03in 0.09in;
  vertical-align: middle;
  word-wrap: break-word;
}}
</style>
</head>
<body>
{slides_html}
</body>
</html>
"""


def main():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    builders = [
        build_slide_01, build_slide_02, build_slide_03, build_slide_04, build_slide_05,
        build_slide_06, build_slide_07, build_slide_08, build_slide_09,
        build_slide_demo_full, build_slide_demo_skip, build_slide_demo_delta,
        build_slide_13, build_slide_14,
    ]
    html_slides = [fn(prs).render_html() for fn in builders]

    os.makedirs(os.path.dirname(OUT_PPTX), exist_ok=True)
    prs.save(OUT_PPTX)
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(HTML_TEMPLATE.format(slides_html="\n".join(html_slides)))
    print("Saved PPTX:", OUT_PPTX)
    print("Saved HTML:", OUT_HTML)


if __name__ == "__main__":
    main()
