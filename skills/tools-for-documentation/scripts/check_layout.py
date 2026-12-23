"""Report layout defects that validate.py and recalc.py do not see.

Usage:
    python check_layout.py output.docx
    python check_layout.py output.pptx
    python check_layout.py output.xlsx
    python check_layout.py output.docx --original source.docx   # only what is new

A finding is a probable defect, not a certain one: look at the place it names, then fix it or keep
it on purpose. This does not replace looking at the rendered pages. It reads the file only.

Exits 0 with no finding, 1 with findings, 2 if the file cannot be checked.
"""

import argparse
import re
import sys
import zipfile
from datetime import date, datetime, time, timedelta
from pathlib import Path

PLACEHOLDER = re.compile(
    r"\{\{[^{}]*\}\}|\blorem ipsum\b|\bTODO\b|\bTBD\b|\bx{4,}\b|\[(?:insert|insérer|à compléter)[^\]]*\]",
    re.IGNORECASE,
)


def short(text, limit=50):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ------------------------------------------------------------------ Word

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
EMU_PER_DXA = 635
LONG_TABLE = 12  # rows from which a table probably reaches a second page


def parse(data):
    from lxml import etree

    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True))


def val(element, path, attr="val", default=None):
    found = element.find(path) if element is not None else None
    return default if found is None else found.get(W + attr, default)


def number(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def is_on(element):
    return element is not None and element.get(W + "val", "true") not in ("0", "false", "off")


def word_text(element):
    parts = []
    for node in element.iter(W + "t", W + "tab", W + "br"):
        if any(a.tag == MC + "Fallback" for a in node.iterancestors()):
            continue
        parts.append(node.text or "" if node.tag == W + "t" else " ")
    return "".join(parts)


class WordStyles:
    def __init__(self, root):
        self.root = root
        self.by_id = {} if root is None else {s.get(W + "styleId"): s for s in root.findall(W + "style")}
        self.defaults = {
            s.get(W + "type"): s for s in self.by_id.values() if s.get(W + "default") in ("1", "true")
        }

    def chain(self, style_id, kind):
        style, seen = self.by_id.get(style_id), set()
        while style is not None and style.get(W + "styleId") not in seen:
            seen.add(style.get(W + "styleId"))
            yield style
            style = self.by_id.get(val(style, W + "basedOn"))
        default = self.defaults.get(kind)
        if default is not None and default.get(W + "styleId") not in seen:
            yield default

    def is_heading(self, style_id):
        for style in self.chain(style_id, "paragraph"):
            if re.match(r"(heading \d|title$)", (val(style, W + "name") or "").lower()):
                return True
            if style.find(f"{W}pPr/{W}outlineLvl") is not None:
                return True
        return False


def check_docx(package):
    names = set(package.namelist())
    body = parse(package.read("word/document.xml")).find(W + "body")
    if body is None:
        raise ValueError("no Word body found: a \"Strict Open XML\" document? Save it as a normal .docx first")
    styles = WordStyles(parse(package.read("word/styles.xml")) if "word/styles.xml" in names else None)
    numbering = parse(package.read("word/numbering.xml")) if "word/numbering.xml" in names else None

    yield from word_language(body, styles)
    yield from word_spacing(body, styles)
    yield from word_toc(body)
    yield from word_lists(body, styles, numbering)
    yield from word_blocks(body, styles)
    yield from word_placeholders(package, names, body)
    ids = [d.get("id") for d in body.iter(WP + "docPr") if not any(a.tag == MC + "Fallback" for a in d.iterancestors())]
    if len(ids) != len(set(ids)):
        yield "several images or shapes have the same id (wp:docPr): give each one its own"
    if "word/comments.xml" in names:
        marked = {e.get(W + "id") for e in body.iter(W + "commentReference")}
        for comment in parse(package.read("word/comments.xml")).iter(W + "comment"):
            if comment.get(W + "id") not in marked:
                yield f"comment \"{short(word_text(comment))}\" is not attached to the text: it is invisible"


def word_language(body, styles):
    if styles.root is not None:
        paths = (f"{W}docDefaults/{W}rPrDefault/{W}rPr/{W}lang", f"{W}style[@{W}default='1']/{W}rPr/{W}lang")
        if any(val(styles.root, path) for path in paths):
            return
    if any(lang.get(W + "val") for lang in body.iter(W + "lang")):
        return
    yield "no language is declared: spell-checking will use the reader's own language"


def word_spacing(body, styles):
    def has_spacing(ppr):
        spacing = ppr.find(W + "spacing") if ppr is not None else None
        return spacing is not None and any(number(spacing.get(W + a)) for a in ("before", "after"))

    if styles.root is not None and has_spacing(styles.root.find(f"{W}docDefaults/{W}pPrDefault/{W}pPr")):
        return
    tight = pairs = 0
    previous = False
    for p in body.findall(W + "p"):
        ppr = p.find(W + "pPr")
        style_id = val(ppr, W + "pStyle")
        spaced = has_spacing(ppr) or any(has_spacing(s.find(W + "pPr")) for s in styles.chain(style_id, "paragraph"))
        prose = len(word_text(p)) > 80 and not styles.is_heading(style_id)
        if prose and previous:
            pairs += 1
            tight += not spaced
        previous = prose
    if tight and tight * 2 >= pairs:
        yield "body paragraphs follow each other with no space between them"


def word_toc(body):
    """A table of contents whose field holds no text."""
    depth, tocs = 0, []
    for node in body.iter(W + "fldChar", W + "instrText", W + "t"):
        if node.tag == W + "fldChar":
            kind = node.get(W + "fldCharType")
            depth += {"begin": 1, "end": -1}.get(kind, 0)
            for toc in tocs:
                if kind == "separate" and toc["depth"] == depth:
                    toc["result"] = True
                if kind == "end" and toc["depth"] > depth:
                    toc["result"] = False
        elif node.tag == W + "instrText":
            if re.match(r"\s*TOC\b", node.text or ""):
                tocs.append({"depth": depth, "result": False, "text": ""})
        else:
            for toc in tocs:
                if toc["result"]:
                    toc["text"] += node.text or ""
    for toc in tocs:
        if not toc["text"].strip():
            yield "the table of contents is empty until the reader updates it"


def word_lists(body, styles, numbering):
    decimal = set()
    if numbering is not None:
        abstract = {a.get(W + "abstractNumId"): a for a in numbering.findall(W + "abstractNum")}
        for num in numbering.findall(W + "num"):
            level = None
            base = abstract.get(val(num, W + "abstractNumId"))
            if base is not None:
                level = next((x for x in base.findall(W + "lvl") if x.get(W + "ilvl") == "0"), None)
            if val(level, W + "numFmt", default="") not in ("bullet", "none", ""):
                decimal.add(num.get(W + "numId"))

    heading, seen, reported = 0, {}, set()
    empty = 0
    for p in body.iterchildren():
        if p.tag != W + "p":
            empty = 0
            continue
        ppr = p.find(W + "pPr")
        text = word_text(p)
        bare = not text.strip() and all(c.tag in (W + "pPr", W + "bookmarkStart", W + "bookmarkEnd") for c in p)
        empty = empty + 1 if bare else 0
        if empty == 2:
            yield "several empty paragraphs in a row are used as spacing: use paragraph spacing or a page break"
        if styles.is_heading(val(ppr, W + "pStyle")):
            heading += 1
            continue
        if re.match(r"\s*[•●▪◦‣]\s*\S", text):
            yield f"typed bullet instead of a real list: \"{short(text)}\""
        num_id = val(ppr, f"{W}numPr/{W}numId")
        if num_id in decimal and number(val(ppr, f"{W}numPr/{W}ilvl")) == 0:
            if seen.get(num_id, heading) != heading and num_id not in reported:
                reported.add(num_id)
                yield f"numbered list goes on from the one before the heading, instead of starting again: \"{short(text)}\""
            seen[num_id] = heading


def word_blocks(body, styles):
    """Tables and images, each compared with the text area of its section."""
    pending = []
    for child in body.iterchildren():
        sections = [child] if child.tag == W + "sectPr" else child.findall(f"{W}pPr/{W}sectPr")
        pending.append(child)
        if sections:
            yield from word_section(pending, sections[0], styles)
            pending = []
    if pending:
        yield from word_section(pending, None, styles)


def word_section(blocks, section, styles):
    width = height = None
    if section is not None and section.find(W + "pgSz") is not None:
        size, margin = section.find(W + "pgSz"), section.find(W + "pgMar")
        side = lambda *names: sum(abs(number(margin.get(W + n))) for n in names) if margin is not None else 0
        height = number(size.get(W + "h")) - side("top", "bottom")
        width = number(size.get(W + "w")) - side("left", "right", "gutter")
        columns = section.find(W + "cols")
        count = number(columns.get(W + "num"), 1) if columns is not None else 1
        if count > 1:
            width = (width - (count - 1) * number(columns.get(W + "space"), 720)) // count

    for block in blocks:
        for table in block.iter(W + "tbl"):
            nested = any(a.tag == W + "tbl" for a in table.iterancestors())
            yield from word_table(table, None if nested else width, styles)
        for drawing in block.iter(WP + "inline", WP + "anchor"):
            if any(a.tag == MC + "Fallback" for a in drawing.iterancestors()):
                continue
            yield from word_image(drawing, width, height)


def word_table(table, width, styles):
    rows = table.findall(W + "tr")
    if not rows:
        return
    label = f"table \"{short(' | '.join(word_text(c) for c in rows[0].findall(W + 'tc')), 40)}\""
    grid = sum(number(c.get(W + "w")) for c in table.findall(f"{W}tblGrid/{W}gridCol"))
    if width and grid > width * 1.03:
        yield f"{label} is wider than the text area ({grid / 567:.1f} cm for {width / 567:.1f} cm)"
    if len(rows) >= LONG_TABLE:
        if not is_on(rows[0].find(f"{W}trPr/{W}tblHeader")):
            yield f"{label} has {len(rows)} rows and no repeated header row"
        wordy = [r for r in rows if max((len(word_text(c)) for c in r.findall(W + "tc")), default=0) > 60]
        if any(not is_on(r.find(f"{W}trPr/{W}cantSplit")) for r in wordy):
            yield f"{label} can have a row cut between two pages (cantSplit is not set)"
    properties = table.find(W + "tblPr")
    chain = [s.find(W + "tblPr") for s in styles.chain(val(properties, W + "tblStyle"), "table")]
    margins = [p.find(W + "tblCellMar") for p in [properties, *chain] if p is not None]
    if not any(m is not None for m in margins) and table.find(f".//{W}tcMar") is None:
        yield f"{label} has no cell margins: the text touches the borders"


def word_image(drawing, width, height):
    extent, doc = drawing.find(WP + "extent"), drawing.find(WP + "docPr")
    name = (doc.get("name") if doc is not None else "") or "without a name"
    if doc is not None and not any(child.tag.endswith("}extLst") for child in doc):
        if not (doc.get("descr") or "").strip():
            yield f"image {name}: no alternative text"
    cell = next((a for a in drawing.iterancestors() if a.tag == W + "tc"), None)
    if cell is not None:
        tcw = cell.find(f"{W}tcPr/{W}tcW")
        width = number(tcw.get(W + "w")) if tcw is not None and tcw.get(W + "type") == "dxa" else None
    if extent is None or drawing.tag != WP + "inline":
        return
    w, h = number(extent.get("cx")) / EMU_PER_DXA, number(extent.get("cy")) / EMU_PER_DXA
    if width and w > width * 1.02:
        where = "its table cell" if cell is not None else "the text area"
        yield f"image {name}: wider than {where} ({w / 567:.1f} cm for {width / 567:.1f} cm)"
    if height and h > height:
        yield f"image {name}: higher than the text area ({h / 567:.1f} cm for {height / 567:.1f} cm)"


def word_placeholders(package, names, body):
    parts = [("the body", body)]
    for name in sorted(names):
        kind = re.fullmatch(r"word/(header|footer|footnotes|endnotes)\d*\.xml", name)
        if kind:
            parts.append((f"a {kind[1]}" if kind[1] in ("header", "footer") else kind[1], parse(package.read(name))))
    for label, root in parts:
        found = {m.group(0) for p in root.iter(W + "p") for m in PLACEHOLDER.finditer(word_text(p))}
        for text in sorted(found):
            yield f"placeholder left in {label}: \"{short(text)}\""


# ------------------------------------------------------------------ PowerPoint

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
EMU_PER_POINT = 12700


def check_pptx(path):
    from pptx import Presentation

    deck = Presentation(str(path))
    for index, slide in enumerate(deck.slides, 1):
        for shape in slide.shapes:
            for finding in slide_shape(shape, deck.slide_width, deck.slide_height, slide):
                yield f"slide {index}: {finding}"


def slide_shape(shape, slide_width, slide_height, slide, in_group=False):
    box = (shape.left, shape.top, shape.width, shape.height)
    hidden = shape._element.xpath("./*/p:cNvPr/@hidden")
    if hidden and hidden[0] in ("1", "true"):
        return
    text = shape.text_frame.text if shape.has_text_frame else ""
    label = f"\"{short(shape.name, 30)}\"" if shape.name else f"unnamed shape \"{short(text, 30)}\"" if text else "unnamed shape"

    # A picture may bleed off the slide on purpose; text, tables and charts may not.
    carries = bool(text.strip()) or getattr(shape, "has_table", False) or getattr(shape, "has_chart", False)
    if carries and not in_group and None not in box and not getattr(shape, "rotation", 0):
        left, top, width, height = box
        slack = 0.02 * slide_width
        amounts = {
            "left": -left, "top": -top,
            "right": left + width - slide_width, "bottom": top + height - slide_height,
        }
        over = [side for side, amount in amounts.items() if amount > slack]
        if over:
            yield f"{label} goes past the {' and '.join(over)} edge of the slide"

    if shape._element.tag == P + "grpSp":
        for child in shape.shapes:
            yield from slide_shape(child, slide_width, slide_height, slide, in_group=True)
        return

    if shape._element.tag == P + "pic" or getattr(shape, "has_chart", False):
        properties = shape._element.xpath("./*/p:cNvPr")[0]
        decorative = any("decorative" in e.tag for e in properties.iter() if isinstance(e.tag, str))
        if not (properties.get("descr") or "").strip() and not decorative:
            yield f"{label}: no alternative text"
    if shape.is_placeholder and shape.has_text_frame and not text.strip():
        if shape.placeholder_format.type not in (13, 15, 16):  # slide number, footer, date
            yield f"placeholder {label} is empty"
    for match in {m.group(0) for m in PLACEHOLDER.finditer(text)}:
        yield f"{label}: placeholder text left: \"{short(match)}\""
    if text.strip() and None not in box:
        ratio = text_ratio(shape, slide)
        if ratio and ratio > 1.1:
            yield f"{label}: the text probably overflows its box (about {ratio:.1f} times its height)"


def text_ratio(shape, slide):
    """Estimated height of the text, over the height of its box. None when the box adapts."""
    body = shape._element.find(P + "txBody")
    properties = body.find(A + "bodyPr") if body is not None else None
    sources = [shape._element, *inherited(shape, slide)]
    inherited_properties = [e.find(f"{P}txBody/{A}bodyPr") for e in sources]

    def attribute(name, default):
        for e in inherited_properties:
            if e is not None and e.get(name) is not None:
                return e.get(name)
        return default

    fit = next(
        (c for e in inherited_properties if e is not None for c in e
         if c.tag in (A + "spAutoFit", A + "normAutofit", A + "noAutofit")), None)
    if fit is not None and fit.tag == A + "spAutoFit":
        return None
    if attribute("vert", "horz") != "horz" or (properties is not None and number(properties.get("numCol"), 1) > 1):
        return None
    # normAutofit without a scale: PowerPoint only shrinks the text once someone edits it.
    scale = number(fit.get("fontScale"), 100000) / 100000 if fit is not None else 1

    width = (shape.width - number(attribute("lIns", 91440)) - number(attribute("rIns", 91440))) / EMU_PER_POINT
    height = (shape.height - number(attribute("tIns", 45720)) - number(attribute("bIns", 45720))) / EMU_PER_POINT
    if width <= 0 or height <= 0:
        return None
    wrap = attribute("wrap", "square") != "none"

    total = 0.0
    for paragraph in shape.text_frame.paragraphs:
        level = paragraph.level
        size = font_size(paragraph, None, level, sources, slide) * scale
        indent = level * 27 + (18 if paragraph.text and shape.is_placeholder and level_has_bullet(sources, slide, level) else 0)
        for text in paragraph.text.split("\v"):
            runs = [r for r in paragraph.runs if r.text]
            if runs:
                size = max(font_size(paragraph, r, level, sources, slide) for r in runs) * scale
            bold = any(r.font.bold for r in runs)
            wide = size * font_factor(runs[0] if runs else None, level, sources, slide)
            lines = wrapped_lines(text, max(width - indent, size), wide, bold) if wrap else 1
            total += lines * size * 1.2 * line_factor(paragraph)
        for side in ("space_before", "space_after"):
            space = getattr(paragraph, side)
            total += space.pt if space is not None else 0
    return total / height


def line_factor(paragraph):
    spacing = paragraph.line_spacing
    return spacing if isinstance(spacing, float) else 1.0


def inherited(shape, slide):
    """The same placeholder in the layout, then in the master."""
    if not shape.is_placeholder:
        return []
    found = []
    wanted = shape.placeholder_format
    for owner in (slide.slide_layout, slide.slide_layout.slide_master):
        for candidate in owner.placeholders:
            same = candidate.placeholder_format
            if (owner is slide.slide_layout and same.idx == wanted.idx) or (
                owner is not slide.slide_layout and master_type(same.type) == master_type(wanted.type)
            ):
                found.append(candidate._element)
                break
    return found


def master_type(kind):
    return {3: 1, 1: 1, 5: 1}.get(int(kind) if kind is not None else 2, 2)  # titles, and all the rest


def level_properties(sources, slide, level):
    tag = f"{A}lvl{level + 1}pPr"
    for element in sources:
        found = element.find(f"{P}txBody/{A}lstStyle/{tag}")
        if found is not None:
            yield found
    if len(sources) > 1:
        styles = slide.slide_layout.slide_master._element.find(P + "txStyles")
        placeholder = sources[0].find(f".//{P}ph")
        kind = placeholder.get("type", "body") if placeholder is not None else "body"
        name = "titleStyle" if kind in ("title", "ctrTitle") else "bodyStyle"
        found = styles.find(f"{P}{name}/{tag}") if styles is not None else None
        if found is not None:
            yield found


def level_has_bullet(sources, slide, level):
    for properties in level_properties(sources, slide, level):
        for child in properties:
            if child.tag == A + "buNone":
                return False
            if child.tag in (A + "buChar", A + "buAutoNum"):
                return True
    return False


def font_size(paragraph, run, level, sources, slide):
    if run is not None and run.font.size is not None:
        return run.font.size.pt
    if paragraph.font.size is not None:
        return paragraph.font.size.pt
    for properties in level_properties(sources, slide, level):
        default = properties.find(A + "defRPr")
        if default is not None and default.get("sz"):
            return number(default.get("sz")) / 100
    return 18.0


# Average width of a font, compared with the table below.
FONT_FACTORS = {
    "calibri": 0.96, "cambria": 0.97, "times new roman": 0.95, "garamond": 0.9, "arial": 1.05, "helvetica": 1.05,
    "georgia": 1.1, "trebuchet ms": 1.07, "tahoma": 1.05, "verdana": 1.2, "courier new": 1.27, "consolas": 1.17,
}


def font_factor(run, level, sources, slide):
    name = run.font.name if run is not None else None
    for properties in level_properties(sources, slide, level):
        latin = properties.find(f"{A}defRPr/{A}latin")
        if name is None and latin is not None:
            name = latin.get("typeface")
    if name is None or name.startswith("+"):
        kind = "majorFont" if name and name.startswith("+mj") else "minorFont"
        name = theme_font(slide, kind)
    return FONT_FACTORS.get((name or "").lower(), 1.0)


def theme_font(slide, kind):
    master = slide.slide_layout.slide_master.part
    theme = next((r.target_part for r in master.rels.values() if r.reltype.endswith("/theme")), None)
    latin = parse(theme.blob).find(f".//{A}{kind}/{A}latin") if theme is not None else None
    return latin.get("typeface") if latin is not None else None


# Widths in thousandths of the font size, between Calibri and Arial.
NARROW, WIDE = set("iljtfrI.,:;'|!()[] ’"), set("mwMW@%—œæŒÆ")


def text_width(text, size, bold=False):
    units = sum(270 if c in NARROW else 850 if c in WIDE else 640 if c.isupper() else 510 for c in text)
    return units / 1000 * size * (1.05 if bold else 1)


def wrapped_lines(text, width, size, bold):
    lines, used, space = 1, 0.0, text_width(" ", size)
    for word in text.split():
        length = text_width(word, size, bold)
        if used and used + space + length > width:
            lines, used = lines + 1, 0.0
        used += length + (space if used else 0)
        while used > width:  # a word longer than the line
            lines, used = lines + 1, used - width
    return lines


# ------------------------------------------------------------------ Excel

DEFAULT_WIDTH = 8.43
MAX_CELLS = 200_000


def check_xlsx(path):
    from openpyxl import load_workbook

    formulas = load_workbook(str(path))
    values = load_workbook(str(path), data_only=True)
    for sheet in formulas.worksheets:
        if sheet.sheet_state == "visible":
            for finding in check_sheet(sheet, values[sheet.title]):
                yield f"sheet \"{sheet.title}\": {finding}"


def column_width(sheet, column):
    from openpyxl.utils import column_index_from_string

    default = sheet.sheet_format.defaultColWidth or sheet.sheet_format.baseColWidth + 0.43 or DEFAULT_WIDTH
    for key, dimension in sheet.column_dimensions.items():
        first = dimension.min or column_index_from_string(key)
        last = dimension.max or first
        if first <= column <= last:
            if dimension.hidden:
                return None
            return dimension.width if dimension.customWidth or dimension.width != 13 else default
    return default


def shown_date(value, fmt):
    """Text of the same length as the date. Month and day names vary with the user's language."""
    if isinstance(value, timedelta):
        return "0" * max(len(fmt), 7)
    lengths = {"yyyy": 4, "yyy": 4, "yy": 2, "y": 2, "mmmmm": 1, "mmm": 4, "ddd": 4, "AM/PM": 2, "A/P": 1}
    if not isinstance(value, time):
        lengths |= {"mmmm": len(value.strftime("%B")), "dddd": len(value.strftime("%A")), "d": len(str(value.day))}
    text = re.sub(r"AM/PM|A/P|y+|m+|d+|h+|s+", lambda m: "0" * lengths.get(m[0], len(m[0])), fmt, flags=re.IGNORECASE)
    return text


def shown(value, number_format):
    """Rough text of a number or a date in its format. None when the format is not a simple one."""
    fmt = re.sub(r'\[[^\]]*\]|"([^"]*)"|\\(.)|_.|\*.', lambda m: m.group(1) or m.group(2) or "", number_format.split(";")[0])
    if isinstance(value, (datetime, date, time, timedelta)):
        return shown_date(value, fmt)
    if fmt.lower() == "general":
        return None  # Excel rounds it to the width of the column
    if "E+" in fmt or "?" in fmt or "@" in fmt:
        return None
    percent = "%" in fmt
    body = re.search(r"[#0][#0,. ]*", fmt)
    if not body:
        return None
    pattern = body.group(0).rstrip()
    decimals = len(pattern.split(".")[1].strip(", ")) if "." in pattern else 0
    scaled = value * 100 if percent else value / 1000 ** (len(pattern) - len(pattern.rstrip(",")))
    digits = f"{abs(scaled):,.{decimals}f}" if "," in pattern.rstrip(",") or " " in pattern else f"{abs(scaled):.{decimals}f}"
    return ("-" if value < 0 else "") + fmt[: body.start()] + digits + fmt[body.start() + len(pattern):]


def check_sheet(sheet, computed):
    from openpyxl.cell.cell import MergedCell
    from openpyxl.utils import get_column_letter

    if sheet.max_row * sheet.max_column > MAX_CELLS:
        yield f"too large to check in full: only the first {MAX_CELLS // sheet.max_column} rows were read"
    last_row = min(sheet.max_row, max(MAX_CELLS // sheet.max_column, 1))
    merged = {(r, c) for area in sheet.merged_cells.ranges for r, c in area.cells}

    total, uncomputed = 0.0, None
    for column in range(1, sheet.max_column + 1):
        width = column_width(sheet, column)
        if width is None:
            continue
        total += width
        hashes, cut, examples = 0, 0, {}
        for row in range(1, last_row + 1):
            cell, value = sheet.cell(row, column), computed.cell(row, column).value
            if value is None and cell.data_type == "f":
                uncomputed = uncomputed or cell.coordinate
            if value is None or isinstance(cell, MergedCell) or (row, column) in merged:
                continue
            scale = (cell.font.sz or 11) / 11 * (1.07 if cell.font.b else 1)
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float, datetime, date, time, timedelta)):
                text = shown(value, cell.number_format or "General")
                if text and len(text) * scale > width + 0.2 and not cell.alignment.shrink_to_fit:
                    hashes += 1
                    examples.setdefault("hash", cell.coordinate)
            elif isinstance(value, str) and not cell.alignment.wrap_text and not cell.alignment.shrink_to_fit:
                neighbour = computed.cell(row, column + 1).value if column < sheet.max_column else None
                longest = max((len(line) for line in value.split("\n")), default=0)
                if neighbour is not None and longest * scale * 0.9 > width + 1:
                    cut += 1
                    examples.setdefault("cut", cell.coordinate)
            if isinstance(value, str) and PLACEHOLDER.search(value):
                yield f"{cell.coordinate}: placeholder text left: \"{short(value)}\""
        letter = get_column_letter(column)
        if hashes:
            yield f"column {letter} is too narrow: {hashes} number(s) or date(s) show as ###, from {examples['hash']}"
        if cut:
            yield f"column {letter} is too narrow: {cut} text(s) cut by the next column, from {examples['cut']}"

    if uncomputed:
        yield f"formulas without a value, from {uncomputed}: run recalc.py first (or the result is an empty text)"
    if sheet.max_row > 40 and not sheet.freeze_panes and not sheet.tables:
        yield f"{sheet.max_row} rows and no frozen header row"
    # About 90 characters of width fit on a portrait A4 page, 130 in landscape.
    fits = 130 if sheet.page_setup.orientation == "landscape" else 90
    fit_to_page = sheet.sheet_properties.pageSetUpPr is not None and sheet.sheet_properties.pageSetUpPr.fitToPage
    if total > fits * 1.1 and not fit_to_page and not sheet.print_area:
        yield "columns are spread over several pages when printed: set fitToWidth, or landscape"


# ------------------------------------------------------------------ command line

def findings(path):
    kind = path.suffix.lower()
    if kind in (".docx", ".dotx"):
        with zipfile.ZipFile(path) as package:
            return list(check_docx(package))
    if kind == ".pptx":
        return list(check_pptx(path))
    if kind in (".xlsx", ".xlsm"):
        return list(check_xlsx(path))
    raise ValueError(f"{path.name}: expected .docx, .dotx, .pptx, .xlsx or .xlsm")


def main():
    parser = argparse.ArgumentParser(description="Report layout defects of a Word, PowerPoint or Excel file.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--original", type=Path, help="Source file: its own findings are left out")
    args = parser.parse_args()
    try:
        found = findings(args.file)
        known = findings(args.original) if args.original else []
    except (OSError, ValueError, KeyError, SyntaxError, zipfile.BadZipFile, ImportError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    for finding in known:
        if finding in found:
            found.remove(finding)
    for finding in found:
        print(f"- {finding}")
    new = "new " if args.original else ""
    print(f"{len(found)} {new}finding(s) in {args.file.name}" if found else f"No {new}finding in {args.file.name}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
