"""Build a Word document from a template with a page layout, and a Markdown file.

Usage:
    python3 fill_template.py template.docx content.md -o out.docx

The template gives the look: styles, sections, headers, cover. Its sample text is dropped. The
Markdown gives the content:

- a metadata block with title, reference, type, revision and history (date, revision, changes);
- "# Introduction {.front}" for the text before the contents, "#" to "###" for numbered headings,
  "# Title {.appendix}" for an appendix;
- "::: landscape", "::: note", "::: caution", and "::: source" for the remark under a table;
- ": Caption {#key}" under a table, "![Caption](file.png){#key alt="..." width=80%}" for an image,
  PNG or JPEG;
- "[](#key)" for a live reference to a heading, a table or a figure.

Anything else that would be lost is refused. Styles are found by the name shown in Word, never by
their id: Word can translate or change the ids when someone saves the template.

The page numbers of the contents and the lists come from a first rendering by LibreOffice.

Exits 0 when the document was written, 1 when nothing was written.
"""

import argparse
import copy
import json
import os
import posixpath
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import unquote
from xml.sax.saxutils import quoteattr

from lxml import etree

from office.soffice import run_soffice

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
NS = 'xmlns:w="%s" xmlns:r="%s"' % (W[1:-1], R[1:-1])
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
PACKAGE_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES = "{http://schemas.openxmlformats.org/package/2006/content-types}"
EMU_PER_DXA = 635
EMU_PER_PIXEL = 9525  # at 96 pixels per inch

# Markdown pieces that pandoc must not read: raw code would pass as text the reader never sees, and
# automatic heading ids could collide with the keys of the tables and figures.
MARKDOWN = "markdown-raw_html-raw_tex-citations-auto_identifiers"

# Metadata key, and the style of the cover text it replaces.
COVER = {"title": "Doc Title", "reference": "Doc Reference", "type": "Doc Type", "revision": "Doc Revision"}
HISTORY = ("date", "revision", "changes")
WORDS = {
    "contents": "Contents", "history": "Revision history", "history caption": "Document revision history",
    "tables": "List of tables", "figures": "List of figures", "columns": ["Date", "Revision", "Changes"],
    "section": "section", "appendix": "Appendix", "Table": "Table", "Figure": "Figure",
    "note": "Note", "caution": "Caution",
}
REFUSED_NAMES = {
    "BlockQuote": "block quotes", "Math": "math", "RawBlock": "raw code", "RawInline": "raw code",
    "LineBlock": "line blocks", "HorizontalRule": "horizontal rules", "DefinitionList": "definition lists",
    "Strikeout": "struck out text", "Superscript": "superscript", "Subscript": "subscript",
    "Underline": "underlined text", "SmallCaps": "small capitals", "Image": "an image inside a line of text",
    "Span": "text in [brackets]{...}", "Div": "this ::: block", "Header": "a heading inside another block",
    "Cite": "citations",
}


class Refused(Exception):
    """Something in the content or the template that cannot be done: nothing is written."""


def parse(data):
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True))


def serialize(root):
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def el(tag, *children, **attributes):
    node = etree.Element(W + tag)
    for name, value in attributes.items():
        node.set(W + name, str(value))
    node.extend(c for c in children if c is not None)
    return node


def run(text, style=None, tag="t"):
    node = el("r", el("rPr", el("rStyle", val=style)) if style else None)
    for i, part in enumerate(text.split("\t")):
        if i:
            node.append(el("tab"))
        if part:
            piece = el(tag)
            piece.text = part
            piece.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            node.append(piece)
    return node


def field(code, shown):
    """A Word field: its code, and the text shown until Word computes it again."""
    mark = lambda kind: el("r", el("fldChar", fldCharType=kind))
    return [mark("begin"), run(f" {code} ", tag="instrText"), mark("separate"),
            *([run(shown)] if shown else []), mark("end")]


def toggle(nodes, tag):
    """Make the runs bold ("b") or italic ("i"), also those inside a link."""
    for node in nodes:
        for r in node.iter(W + "r"):
            properties = r.find(W + "rPr")
            if properties is None:
                properties = el("rPr")
                r.insert(0, properties)
            if properties.find(W + tag) is None:
                # The order is rStyle, b, i.
                after = [c for c in properties if c.tag == W + "rStyle" or (tag == "i" and c.tag == W + "b")]
                properties.insert(len(after), el(tag))


def loose(node):
    """All the words of a piece of the pandoc tree, to estimate a width or to name a place."""
    if isinstance(node, list):
        return "".join(map(loose, node))
    if not isinstance(node, dict):
        return ""
    kind, c = node.get("t"), node.get("c")
    if kind == "Str":
        return c
    if kind in ("Space", "SoftBreak", "LineBreak"):
        return " "
    if kind in ("Code", "CodeBlock", "RawInline", "RawBlock", "Math"):
        return c[1]
    return loose(c)


def typed(inlines):
    """The words of a caption as they were typed, to find an option left there. Code does not count."""
    out = []
    for item in inlines:
        kind, c = item["t"], item.get("c")
        if kind == "Str":
            out.append(c)
        elif kind in ("Space", "SoftBreak"):
            out.append(" ")
        elif kind == "Quoted":
            out.append('"' + typed(c[1]) + '"')
        else:
            out.append("_")
    return "".join(out)


def refuse(node, where="is not supported"):
    name = REFUSED_NAMES.get(node["t"], node["t"])
    found = " ".join(loose(node).split())[:40]
    raise Refused(f"{name} {where}" + (f': "{found}"' if found else ""))


def plain(inlines, notes=True, links=True):
    """The text of a title or a caption, as the contents, the lists and the cover show it."""
    out = []
    for item in inlines:
        kind, c = item["t"], item.get("c")
        if kind == "Str":
            out.append(c)
        elif kind in ("Space", "SoftBreak", "LineBreak"):
            out.append(" ")
        elif kind == "Code":
            out.append(c[1])
        elif kind in ("Emph", "Strong"):
            out.append(plain(c, notes, links))
        elif kind == "Quoted":
            opening, closing = "“”" if c[0]["t"] == "DoubleQuote" else "‘’"
            out.append(opening + plain(c[1], notes, links) + closing)
        elif kind == "Link" and links and c[1]:
            out.append(plain(c[1], notes, links))
        elif kind == "Note" and notes:
            pass  # the note stays with the text in the page, not with its copies
        else:
            refuse(item, "cannot be used in a heading, a caption or a cover field")
    return "".join(out)


def image_size(data, name):
    """Width, height and kind of a PNG or JPEG image."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            width, height = struct.unpack(">II", data[16:24])
            if width and height:
                return width, height, "png"
        if data[:2] == b"\xff\xd8":
            i = 2
            while i < len(data) - 9:
                kind, length = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
                if 0xC0 <= kind <= 0xCF and kind not in (0xC4, 0xC8, 0xCC):
                    height, width = struct.unpack(">HH", data[i + 5:i + 9])
                    if width and height:
                        return width, height, "jpeg"
                    break
                i += 2 + length
    except struct.error:
        pass
    raise Refused(f"{name}: only PNG and JPEG images")


def target_of(rels_name, target):
    """The part that a relationship of this .rels part points to."""
    if target.startswith("/"):
        return target[1:]
    return posixpath.normpath(posixpath.join(posixpath.dirname(posixpath.dirname(rels_name)), target))


def rels_name(part):
    return posixpath.join(posixpath.dirname(part), "_rels", posixpath.basename(part) + ".rels")


class Template:
    """What the script takes from the template: its parts, its styles, its cover and its sections."""

    def __init__(self, path):
        try:
            with zipfile.ZipFile(path) as package:
                self.parts = {i.filename: package.read(i) for i in package.infolist() if not i.is_dir()}
            self.document = parse(self.parts["word/document.xml"])
            self.styles = parse(self.parts["word/styles.xml"])
            self.rels = parse(self.parts["word/_rels/document.xml.rels"])
        except (OSError, zipfile.BadZipFile, KeyError, etree.XMLSyntaxError) as error:
            raise Refused(f"{path}: cannot be read as a Word file ({error})")
        self.body = self.document.find(W + "body")
        # A content control is a box around blocks, even around section breaks: read without the boxes.
        while (box := self.body.find(W + "sdt")) is not None:
            for block in box.findall(W + "sdtContent/" + W + "*"):
                box.addprevious(block)
            self.body.remove(box)
        self.ids, self.by_id = {}, {}
        for style in self.styles.findall(W + "style"):
            self.by_id[style.get(W + "styleId")] = style
            names = [style.find(W + "name").get(W + "val")]
            aliases = style.find(W + "aliases")
            if aliases is not None:
                names += aliases.get(W + "val").split(",")
            for name in names:
                self.ids[name.strip().lower()] = style.get(W + "styleId")
        self.targets = {r.get("Type").rsplit("/", 1)[1]: target_of("word/_rels/document.xml.rels", r.get("Target"))
                        for r in self.rels if r.get("TargetMode") != "External"}
        # Headers and footers are found by their relationship: the part names are free.
        self.headers = {target_of("word/_rels/document.xml.rels", r.get("Target")) for r in self.rels
                        if r.get("Type").endswith(("/header", "/footer"))}
        self.read_sections()

    def style(self, name):
        if name.lower() not in self.ids:
            raise Refused(f'the template has no style "{name}"')
        return self.ids[name.lower()]

    def inherited(self, name, path):
        """The first value that the style, or a style it is based on, gives at this path."""
        style, seen = self.by_id.get(self.style(name)), set()
        while style is not None and style.get(W + "styleId") not in seen:
            seen.add(style.get(W + "styleId"))
            found = style.find(path)
            if found is not None:
                return found
            base = style.find(W + "basedOn")
            style = None if base is None else self.by_id.get(base.get(W + "val"))
        return None

    def having(self, blocks, name):
        """The paragraphs of these blocks that have the style."""
        wanted = self.style(name)
        found = []
        for block in blocks:
            for p in block.iter(W + "p"):
                style = p.find(f"{W}pPr/{W}pStyle")
                if style is not None and style.get(W + "val") == wanted:
                    found.append(p)
        return found

    def read_sections(self):
        """Keep the cover, and one sample of the page setup of each kind of section."""
        sections, blocks, refs = [], [], {}
        for block in self.body:
            blocks.append(block)
            section = next(block.iter(W + "sectPr"), None)
            if section is None:
                continue
            whole = copy.deepcopy(section)  # what a section does not say, it takes from the one before
            for ref in whole.findall(W + "headerReference") + whole.findall(W + "footerReference"):
                refs[ref.tag, ref.get(W + "type")] = ref
                whole.remove(ref)
            for n, ref in enumerate(refs.values()):
                whole.insert(n, copy.deepcopy(ref))
            sections.append((blocks, whole))
            blocks = []

        def find(what, test):
            found = next((s for s in sections if test(s)), None)
            if found is None:
                raise Refused(f"the template has no {what}: keep its sample text")
            return found

        def wide(section):
            return section[1].find(W + "pgSz").get(W + "orient") == "landscape"

        front = find('text in the style "Front Heading"', lambda s: self.having(s[0], "Front Heading"))
        body = find('portrait section with a "heading 1"', lambda s: self.having(s[0], "heading 1") and not wide(s))
        appendix = find('text in the style "Appendix Heading"', lambda s: self.having(s[0], "Appendix Heading"))
        end = find('text in the style "End Heading"', lambda s: self.having(s[0], "End Heading"))
        self.look = {"front": front[1], "body": body[1], "landscape": find("landscape section", wide)[1],
                     "appendix": appendix[1], "end": end[1]}
        first = self.having(front[0], "Front Heading")[0]
        self.front_properties = first.find(W + "pPr")
        while first.getparent() is not self.body:
            first = first.getparent()
        self.cover = list(self.body)[: self.body.index(first)]


class Builder:
    """One pass over the content. `known` holds the keys found by an earlier pass, `pages` the page
    of each bookmark."""

    def __init__(self, template, ast, folder, known=None, pages=None, missing=""):
        self.t, self.folder, self.known = template, folder, known
        self.pages, self.missing = pages or {}, missing
        self.meta = ast["meta"]
        self.labels, self.toc, self.captions = {}, [], {"Table": [], "Figure": []}
        self.notes, self.media, self.warnings, self.listed = [], {}, [], []
        self.new_rels, self.note_rels, self.in_note = [], [], False
        self.marks, self.levels, self.appendices = 0, [0, 0, 0], 0
        self.drawing_id = max((int(d.get("id")) for d in template.document.iter(f"{{{WP}}}docPr")), default=0)
        numbering = template.targets.get("numbering")
        self.numbering = parse(template.parts[numbering]) if numbering else None
        self.front, self.groups, self.kind = [], [], None
        self.area("body")
        self.check_meta()
        for block in ast["blocks"]:
            self.top(block)
        if not any(level == 1 and number[:1].isdigit() for level, number, _, _ in self.toc):
            raise Refused("the content has no chapter: start one with '# Title'")

    def check_meta(self):
        needed = (*COVER, "history")
        missing = [k for k in needed if k not in self.meta]
        if missing:
            raise Refused("missing at the top of the content: " + ", ".join(missing))
        unknown = sorted(set(self.meta) - set(needed))
        if unknown:
            raise Refused("not used at the top of the content: " + ", ".join(unknown))
        self.cover_text = {key: self.meta_text(self.meta[key], key) for key in COVER}
        history = self.meta["history"]
        if history["t"] != "MetaList" or not history["c"]:
            raise Refused("history is a list of entries with date, revision and changes")
        self.history = []
        for entry in history["c"]:
            if entry["t"] != "MetaMap" or set(entry["c"]) != set(HISTORY):
                raise Refused("each entry of history has date, revision and changes, and nothing else")
            row = []
            for key in HISTORY:
                value = entry["c"][key]
                if value["t"] != "MetaInlines":
                    raise Refused(f"history: {key} is one line of text")
                row.append(value["c"])
            self.history.append(row)

    def meta_text(self, value, key):
        if value["t"] != "MetaInlines":
            raise Refused(f"{key} at the top of the content is one line of text")
        return plain(value["c"], notes=False, links=False)

    def area(self, kind):
        """Size of the text area, in twentieths of a point, of the section being written."""
        size, margin = (self.t.look[kind].find(W + n) for n in ("pgSz", "pgMar"))
        total = lambda element, *names: sum(int(element.get(W + n, 0)) for n in names)
        self.width = total(size, "w") - total(margin, "left", "right", "gutter")
        self.height = total(size, "h") - total(margin, "top", "bottom")

    # ------------------------------------------------------------- structure

    def group(self, kind):
        self.kind = kind
        self.groups.append((kind, []))
        self.area(kind)

    def add(self, *nodes):
        (self.front if self.kind == "front" else self.groups[-1][1]).extend(nodes)

    def top(self, block):
        if block["t"] == "Header":
            return self.title(*block["c"])
        if self.kind is None:
            raise Refused("text before the first heading: put it under '# Introduction {.front}'")
        if block["t"] == "Div" and block["c"][0] == ["", ["landscape"], []]:
            if self.kind != "body":
                raise Refused("::: landscape is for chapters only, after their first heading")
            self.group("landscape")
            for inner in block["c"][1]:
                if inner["t"] == "Header" and inner["c"][1][1]:
                    refuse(inner, "with a class cannot be inside ::: landscape")
                self.top(inner)
            return self.group("body")
        self.add(*self.block(block))

    def title(self, level, attributes, inlines):
        key, classes, extra = attributes
        name = plain(inlines)
        if extra or classes not in ([], ["front"], ["appendix"]):
            raise Refused(f'"{name}": a heading takes {{#key}}, {{.front}} or {{.appendix}}, and nothing else')
        if classes and level != 1:
            raise Refused(f'"{name}": {{.{classes[0]}}} goes on a "#" heading only')
        if classes == ["front"]:
            if self.groups:
                raise Refused(f'"{name}": a {{.front}} heading comes before the first chapter')
            if key:
                raise Refused(f'"{name}": a {{.front}} heading has no number, so no {{#{key}}}')
            self.kind = "front"
            self.area("front")
            return self.add(self.p("Front Heading", self.inlines(inlines)))
        if level > 3:
            raise Refused(f'"{name}": the template has three levels of headings')
        if classes == ["appendix"]:
            self.group("appendix")
            self.appendices += 1
            number = f"{WORDS['appendix']} {chr(64 + self.appendices)}"
            return self.add(self.heading("Appendix Heading", inlines, key, 1, number))
        if self.kind == "appendix":
            if level == 1:
                raise Refused(f'"{name}": a chapter cannot follow an appendix')
            raise Refused(f'"{name}": an appendix has no numbered heading inside')
        if self.kind in (None, "front"):
            self.group("body")
        if 0 in self.levels[:level - 1]:
            raise Refused(f'"{name}": a heading level was skipped')
        self.levels[level - 1] += 1
        self.levels[level:] = [0] * (3 - level)
        number = ".".join(map(str, self.levels[:level]))
        self.add(self.heading(f"heading {level}", inlines, key, level, number))

    def mark(self, name, nodes):
        self.marks += 1
        return [el("bookmarkStart", id=self.marks, name=name), *nodes, el("bookmarkEnd", id=self.marks)]

    def p(self, style, nodes, *properties):
        return el("p", el("pPr", el("pStyle", val=self.t.style(style)) if style else None, *properties), *nodes)

    def define(self, key, bookmark, shown, switches):
        if not key:
            return
        if key in self.labels:
            raise Refused(f"the key {key} is given twice")
        self.labels[key] = (bookmark, shown, switches)

    def heading(self, style, inlines, key, level, number):
        bookmark = f"_Toc9{len(self.toc):05d}"
        self.toc.append((level, number, plain(inlines), bookmark))
        self.define(key, bookmark, number, "\\r \\h")
        return self.p(style, self.mark(bookmark, self.inlines(inlines)))

    def caption(self, kind, inlines, key):
        entries = self.captions[kind]
        bookmark, number = f"_Ref9{kind[0]}{len(entries)}", len(entries) + 1
        entries.append((f"{WORDS[kind]} {number}. {plain(inlines)}", bookmark))
        self.define(key, bookmark, f"{WORDS[kind]} {number}", "\\h")
        label = [run(WORDS[kind] + " "), *field(f"SEQ {kind} \\* ARABIC", str(number))]
        return self.p("caption", [*self.mark(bookmark, label), run(". "), *self.inlines(inlines)], el("keepNext"))

    # ------------------------------------------------------------- blocks

    def block(self, block):
        kind, c = block["t"], block.get("c")
        if kind in ("Para", "Plain"):
            if c and c[0]["t"] == "Str" and c[0]["c"].startswith(":::"):
                raise Refused(f'a ::: block is not opened or closed as it should: "{loose(c)[:40]}"')
            if len(c) == 1 and c[0]["t"] == "Image":
                return self.figure(c[0], c[0]["c"][1], c[0]["c"][0][0])
            return [self.p(None, self.inlines(c))]
        if kind == "Figure":
            attributes, caption, content = c
            if len(content) != 1 or len(content[0]["c"]) != 1 or content[0]["c"][0]["t"] != "Image":
                refuse(block, "of this form is not supported")
            image = content[0]["c"][0]
            words = caption[1][0]["c"] if caption[1] else []
            return self.figure(image, words, attributes[0] or image["c"][0][0])
        if kind == "BulletList":
            return self.list("List Bullet", c)
        if kind == "OrderedList":
            return self.ordered(c)
        if kind == "CodeBlock":
            return self.code(c[1])
        if kind == "Table":
            return self.table(c)
        if kind == "Div":
            attributes, content = c
            one = len(content) == 1 and content[0]["t"] == "Para"
            if attributes in (["", ["note"], []], ["", ["caution"], []]):
                name = attributes[1][0]
                if not one:
                    raise Refused(f"::: {name} takes one paragraph")
                style = name.capitalize()
                label = run(WORDS[name] + ": ", self.t.style(style + " Label"))
                return [self.p(style, [label, *self.inlines(content[0]["c"])])]
            if attributes == ["", ["source"], []]:
                if not one:
                    raise Refused("::: source takes one paragraph")
                return [self.p("Table Note", self.inlines(content[0]["c"]))]
            if attributes == ["", ["landscape"], []]:
                raise Refused("::: landscape cannot be inside another block")
        refuse(block)

    def ordered(self, c, level=1):
        (start, numbers, _), items = c
        if numbers["t"] not in ("Decimal", "DefaultStyle"):
            raise Refused(f'numbered lists use 1, 2, 3, not letters: "{loose(items[0])[:40]}"')
        return self.list("List Number", items, level, start)

    def list(self, style, items, level=1, start=None):
        name = style if level == 1 else f"{style} {level}"
        if level > 1 and name.lower() not in self.t.ids:
            raise Refused(f'the list is too deep: the template has no style "{name}"')
        numbering = [] if start is None else self.restart(name, start)
        out = []
        for item in items:
            if not item or item[0]["t"] not in ("Para", "Plain"):
                raise Refused(f'a list item starts with text: "{loose(item)[:40]}"')
            out.append(self.p(name, self.inlines(item[0]["c"]), *copy.deepcopy(numbering)))
            for inner in item[1:]:
                if inner["t"] == "BulletList":
                    out += self.list("List Bullet", inner["c"], level + 1)
                elif inner["t"] == "OrderedList":
                    out += self.ordered(inner["c"], level + 1)
                else:
                    raise Refused(f'a list item holds one paragraph, and lists: "{loose(inner)[:40]}"')
        return out

    def restart(self, name, start):
        """A new numbering for this list, so that it starts at its own number."""
        numbers = self.t.inherited(name, f"{W}pPr/{W}numPr/{W}numId")
        if numbers is None or self.numbering is None:
            raise Refused(f'the style "{name}" has no numbering')
        level = self.t.inherited(name, f"{W}pPr/{W}numPr/{W}ilvl")
        level = "0" if level is None else level.get(W + "val")
        nums = self.numbering.findall(W + "num")
        old = next((n for n in nums if n.get(W + "numId") == numbers.get(W + "val")), None)
        if old is None:
            raise Refused(f'the style "{name}" has no numbering')
        base = old.find(W + "abstractNumId").get(W + "val")
        new = str(max(int(n.get(W + "numId")) for n in self.numbering.findall(W + "num")) + 1)
        override = el("lvlOverride", el("startOverride", val=start), ilvl=level)
        nums[-1].addnext(el("num", el("abstractNumId", val=base), override, numId=new))
        indent = self.t.inherited(name, f"{W}pPr/{W}ind")
        return [el("numPr", el("ilvl", val=level), el("numId", val=new)),
                *([copy.deepcopy(indent)] if indent is not None else [])]

    def code(self, text):
        lines = text.expandtabs(4).split("\n")
        self.check_code_width(lines)
        keep = lambda i: el("keepNext") if len(lines) <= 30 and i < len(lines) - 1 else None
        return [self.p("Code", [run(line)], keep(i)) for i, line in enumerate(lines)]

    def check_code_width(self, lines):
        size = self.t.inherited("Code", f"{W}rPr/{W}sz")
        if size is None:
            size = self.t.styles.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr/{W}sz")
        size = 20 if size is None else int(size.get(W + "val"))  # half points
        indent = self.t.inherited("Code", f"{W}pPr/{W}ind")
        taken = 0
        if indent is not None:
            taken = sum(int(indent.get(W + side, 0)) for side in ("left", "right", "start", "end"))
        # A character of a fixed width font is 0.6 times its size wide.
        room = int((self.width - taken) / (size * 6))
        for line in lines:
            if len(line) > room:
                self.warnings.append(f"a code line of {len(line)} characters is too long for the page "
                                     f'(about {room} fit): "{line.strip()[:40]}"')

    def table(self, c):
        (key, _, _), caption, columns, head, bodies, foot = c
        rows_of = [*head[1], *(row for body in bodies for row in (*body[2], *body[3])), *foot[1]]
        if any(cell[2:4] != [1, 1] for row in rows_of for cell in row[1]):
            raise Refused(f'merged cells are not supported: "{loose(rows_of[0])[:40]}"')
        if any(b["t"] not in ("Plain", "Para") for row in rows_of for cell in row[1] for b in cell[4]):
            raise Refused(f'a table cell holds text only: "{loose(rows_of)[:40]}"')
        rows = [[cell[4] for cell in row[1]] for row in rows_of]
        header = len(head[1])
        words = None
        if caption[1]:
            if len(caption[1]) != 1:
                raise Refused("a table caption is one paragraph")
            words = list(caption[1][0]["c"])
            found = re.fullmatch(r"(.*)\{#([^{}\s]+)\}", words[-1]["c"]) if words[-1]["t"] == "Str" else None
            if found:
                key = found[2]
                words[-1:] = [{"t": "Str", "c": found[1]}] if found[1] else []
                if words and words[-1]["t"] == "Space":
                    words.pop()
            if words and re.search(r"\{\s*[#.][^{}]*\}$", typed(words)):
                raise Refused(f'a table caption takes {{#key}} and nothing else: "{typed(words)[-40:]}"')
        if key and not words:
            raise Refused(f"the table {key} has a key and no caption")
        widths = self.column_widths(columns, rows)
        look = el("tblLook", val="0620" if header else "0600", firstRow=1 if header else 0,
                  lastRow=0, firstColumn=0, lastColumn=0, noHBand=1, noVBand=1)
        out = el("tbl", el("tblPr", el("tblStyle", val=self.t.style("Doc Table")), el("tblW", w=self.width, type="dxa"),
                           el("tblLayout", type="fixed"), look),
                 el("tblGrid", *(el("gridCol", w=w) for w in widths)))
        short = len(rows) - header <= 9  # short tables stay on one page
        for n, row in enumerate(rows):
            tr = el("tr", el("trPr", el("cantSplit"), el("tblHeader") if n < header else None))
            keep = n < len(rows) - 1 and (short or n < header)
            for i, blocks in enumerate(row):
                align = columns[i][0]["t"]
                style = "Table Number" if align == "AlignRight" else "Table Text"
                properties = [el("keepNext") if keep else None,
                              el("jc", val="center") if align == "AlignCenter" else None]
                paragraphs = [self.p(style, self.inlines(b["c"]), *copy.deepcopy(properties)) for b in blocks]
                tr.append(el("tc", el("tcPr", el("tcW", w=widths[i], type="dxa")),
                             *(paragraphs or [self.p(style, [], *properties)])))
            out.append(tr)
        return [self.caption("Table", words, key), out] if words else [out]

    def column_widths(self, columns, rows):
        shares = [width.get("c") for _, width in columns]
        if None in shares:  # no width given: from the length of the texts
            shares = []
            for i in range(len(columns)):
                texts = [" ".join(loose(b) for b in row[i]) for row in rows if i < len(row)] or [""]
                longest_word = max(len(word) for text in texts for word in (text.split() or [""]))
                shares.append(max(longest_word * 1.25 + 2, min(sum(map(len, texts)) / len(texts), 60)))
        widths = [int(share / sum(shares) * self.width) for share in shares]
        widths[-1] += self.width - sum(widths)
        return widths

    def figure(self, image, caption, key):
        (_, classes, attributes), alt, (source, title) = image["c"]
        source = unquote(source)
        given = dict(attributes)
        other = sorted(set(given) - {"width", "alt"}) + classes
        if other or (title and not title.startswith("fig:")):
            raise Refused(f"{source}: an image takes #key, alt and width, and nothing else")
        if not caption:
            raise Refused(f"{source}: no caption")
        try:
            data = (self.folder / source).read_bytes()
        except OSError:
            raise Refused(f"{source}: no such image file")
        width, height, kind = image_size(data, source)

        limit = self.width * EMU_PER_DXA
        cx = min(width * EMU_PER_PIXEL, limit)
        if "width" in given:
            found = re.fullmatch(r"(\d+(?:\.\d+)?)%", given["width"])
            if not found or not float(found[1]):
                raise Refused(f'{source}: width is a share of the text area, as in width=80%')
            cx = limit * min(float(found[1]), 100) / 100
        # Room is left above the image for its caption.
        cx = int(min(cx, (self.height - 1200) * EMU_PER_DXA * width / height))
        cy = int(cx * height / width)

        n = len(self.media) + 1
        name = f"content{n}.{kind}"
        while f"word/media/{name}" in self.t.parts or name in self.media:
            n += 1
            name = f"content{n}.{kind}"
        self.media[name] = data
        relation = self.relate("image", "media/" + name)
        self.drawing_id += 1
        description = quoteattr(given.get("alt") or plain(alt))
        drawing = parse(
            f'<w:drawing {NS} xmlns:wp="{WP}"><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{self.drawing_id}" name="Content {self.drawing_id}" descr={description}/>'
            f'<a:graphic xmlns:a="{A}"><a:graphicData uri="{PIC}"><pic:pic xmlns:pic="{PIC}">'
            f'<pic:nvPicPr><pic:cNvPr id="{self.drawing_id}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{relation}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            f'</a:graphicData></a:graphic></wp:inline></w:drawing>')
        # The caption is above: the figure must not also hold the block that follows it.
        return [self.caption("Figure", caption, key), self.p("Figure", [el("r", drawing)], el("keepNext", val=0))]

    def relate(self, kind, target, mode=None):
        """A new relationship of the part being written: the document, or the footnotes."""
        relations = self.note_rels if self.in_note else self.new_rels
        identifier = f"rIdContent{len(relations) + 1}"
        relations.append((identifier, kind, target, mode))
        return identifier

    # ------------------------------------------------------------- text

    def inlines(self, items, style=None):
        out = []
        for item in items:
            kind, c = item["t"], item.get("c")
            if kind == "Str":
                out.append(run(c, style))
            elif kind in ("Space", "SoftBreak"):
                out.append(run(" ", style))
            elif kind == "LineBreak":
                out.append(el("r", el("br")))
            elif kind == "Code":
                nodes = [run(c[1], self.t.style("Code Inline"))]
                if style and style == self.t.ids.get("strong"):
                    toggle(nodes, "b")
                out += nodes
            elif kind == "Strong":
                nodes = self.inlines(c, self.t.style("Strong"))
                for node in nodes:  # code and links have their own style: add the bold to it
                    used = node.find(f".//{W}rStyle")
                    if used is None or used.get(W + "val") != self.t.style("Strong"):
                        toggle([node], "b")
                out += nodes
            elif kind == "Emph":
                nodes = self.inlines(c, style)
                toggle(nodes, "i")
                out += nodes
            elif kind == "Quoted":
                opening, closing = "“”" if c[0]["t"] == "DoubleQuote" else "‘’"
                out += [run(opening, style), *self.inlines(c[1], style), run(closing, style)]
            elif kind == "Note":
                out.append(self.note(c))
            elif kind == "Link":
                out += self.link_to(c, style)
            else:
                refuse(item)
        return out

    def note(self, blocks):
        if self.in_note or any(b["t"] not in ("Para", "Plain") for b in blocks):
            raise Refused(f'a footnote holds paragraphs of text only: "{loose(blocks)[:40]}"')
        number = len(self.notes) + 1
        style = self.t.style("footnote reference")
        paragraphs = []
        self.notes.append(paragraphs)
        self.in_note = True
        for i, block in enumerate(blocks):
            start = [el("r", el("rPr", el("rStyle", val=style)), el("footnoteRef")), run(" ")] if i == 0 else []
            paragraphs.append(self.p("footnote text", [*start, *self.inlines(block["c"])]))
        self.in_note = False
        return el("r", el("rPr", el("rStyle", val=style)), el("footnoteReference", id=number))

    def link_to(self, c, style):
        (_, _, extra), words, (address, title) = c
        if title:
            raise Refused(f'a link cannot have a title: "{title[:40]}"')
        if not address.startswith("#"):
            if not words:
                raise Refused(f'the link to "{address[:60]}" has no text')
            relation = self.relate("hyperlink", address, "External")
            link = el("hyperlink", *self.inlines(words, self.t.style("Hyperlink")))
            link.set(R + "id", relation)
            return [link]
        key = address[1:]
        if self.known is None:  # first pass: the keys are not all known yet
            bookmark, shown, switches = "", "?", ""
        elif key in self.known:
            bookmark, shown, switches = self.known[key]
        else:
            raise Refused(f"[](#{key}): no numbered heading, table or figure has this key")
        if words:
            return [self.anchor(bookmark, self.inlines(words, style))]
        before = [run(WORDS["section"] + " ", style)] if shown[:1].isdigit() else []
        return [*before, *field(f"REF {bookmark} {switches}", shown)]

    def anchor(self, bookmark, nodes):
        return el("hyperlink", *nodes, anchor=bookmark, history=1)

    # ------------------------------------------------------------- result

    def listing(self, code, entries):
        """The contents or a list: a field whose result holds one line, with its page, for each entry."""
        out = []
        for style, text, bookmark in entries:
            self.listed.append(bookmark)
            number = field(f"PAGEREF {bookmark} \\h", str(self.pages.get(bookmark, self.missing)))
            out.append(self.p(style, [self.anchor(bookmark, [run(text + "\t"), *number])]))
        begin = field(code, "")
        for n, node in enumerate(begin[:3]):
            out[0].insert(1 + n, node)
        out[-1].append(begin[3])
        return out

    def end_matter(self):
        """The revision history, then the lists of tables and figures."""
        self.group("end")
        word = lambda value: [{"t": "Str", "c": value}]
        self.add(self.heading("End Heading", word(WORDS["history"]), "", 1, ""))
        text = lambda words: [{"t": "Plain", "c": words}]
        cell = lambda words: [["", [], []], {"t": "AlignDefault"}, 1, 1, text(words)]
        row = lambda cells: [["", [], []], [cell(words) for words in cells]]
        column = lambda share: [{"t": "AlignDefault"}, {"t": "ColWidth", "c": share}]
        self.add(*self.table([
            ["", [], []], [None, text(word(WORDS["history caption"]))],
            [column(0.25), column(0.17), column(0.58)],
            [["", [], []], [row([word(name) for name in WORDS["columns"]])]],
            [[["", [], []], 0, [], [row(entry) for entry in self.history]]],
            [["", [], []], []],
        ]))
        for kind, title in (("Table", "tables"), ("Figure", "figures")):
            if self.captions[kind]:
                entries = [("table of figures", *entry) for entry in self.captions[kind]]
                self.add(self.p("Front Heading", [run(WORDS[title])]),
                         *self.listing(f'TOC \\h \\z \\c "{kind}"', entries))

    def cover(self):
        cover = copy.deepcopy(self.t.cover)
        for key, style in COVER.items():
            found = [list(p.iter(W + "t")) for p in self.t.having(cover, style)]
            found = [texts for texts in found if texts]
            if not found:
                raise Refused(f'the cover of the template has no text in the style "{style}"')
            for texts in found:
                texts[0].text = self.cover_text[key]
                texts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                for extra in texts[1:]:
                    extra.text = ""
        return cover

    def spaced(self, blocks):
        """A small paragraph after each table, unless a remark or the end of the section follows."""
        remark = self.t.ids.get("table note")
        out = []
        for i, node in enumerate(blocks):
            out.append(node)
            if node.tag == W + "tbl" and i + 1 < len(blocks):
                style = blocks[i + 1].find(f"{W}pPr/{W}pStyle")
                if style is None or style.get(W + "val") != remark:
                    out.append(self.p(None, [], el("spacing", before=0, after=0, line=200, lineRule="exact")))
        return out

    def document(self):
        self.end_matter()
        entries = []
        for level, number, title, bookmark in self.toc:
            text = f"{number}\t{title}" if number[:1].isdigit() else f"{number} {title}".strip()
            entries.append((f"toc {level}", text, bookmark))
        contents = [self.p("Front Heading", [run(WORDS["contents"])]),
                    *self.listing('TOC \\o "1-3" \\h \\z \\u', entries)]
        front = self.spaced([*self.front, *contents])
        front[0].replace(front[0].find(W + "pPr"), copy.deepcopy(self.t.front_properties))

        groups = [("front", self.cover() + front)] + [(k, self.spaced(b)) for k, b in self.groups if b]
        nodes = []
        for i, (kind, blocks) in enumerate(groups):
            look = copy.deepcopy(self.t.look[kind])
            nodes += blocks
            if i < len(groups) - 1:  # a section ends in a paragraph, the last one at the end of the body
                spacing = el("spacing", before=0, after=0, line=20, lineRule="exact")
                look = el("p", el("pPr", spacing, look))
            nodes.append(look)
        document = copy.deepcopy(self.t.document)
        document.find(W + "body")[:] = nodes
        return document

    def footnotes(self, parts):
        name = self.t.targets.get("footnotes")
        if name is None:
            if self.notes:
                raise Refused("the template has no footnotes: keep its sample footnote")
            return
        root = parse(parts[name])
        for note in root.findall(W + "footnote"):
            if not note.get(W + "type"):
                root.remove(note)
        for number, paragraphs in enumerate(self.notes, 1):
            root.append(el("footnote", *paragraphs, id=number))
        parts[name] = serialize(root)
        relations = rels_name(name)
        if relations in parts or self.note_rels:
            old = parts.get(relations)
            rels = parse(old) if old else etree.Element(f"{{{PACKAGE_RELS}}}Relationships", nsmap={None: PACKAGE_RELS})
            parts[relations] = serialize(self.relations(rels, root, self.note_rels))

    def relations(self, rels, part, added):
        """Drop the images and links of the sample text, and add those of the content."""
        used = {value for node in part.iter() for key, value in node.attrib.items() if key.startswith(R)}
        for r in list(rels):
            if r.get("Type").endswith(("/image", "/hyperlink")) and r.get("Id") not in used:
                rels.remove(r)
        for identifier, kind, target, mode in added:
            r = etree.SubElement(rels, f"{{{PACKAGE_RELS}}}Relationship",
                                 Id=identifier, Type=REL + kind, Target=target)
            if mode:
                r.set("TargetMode", mode)
        return rels

    def header_values(self):
        """The text that each STYLEREF field of the headers and footers shows."""
        first = lambda wanted: next((t for level, n, t, _ in self.toc if level == 1 and wanted(n)), "")
        chapter = first(lambda number: number[:1].isdigit())
        return {"doc reference": self.cover_text["reference"], "doc revision": self.cover_text["revision"],
                "1": chapter, "heading 1": chapter, "end heading": WORDS["history"],
                "appendix heading": first(lambda number: number.startswith(WORDS["appendix"]))}

    def write(self, target):
        document = self.document()
        parts = dict(self.t.parts)
        self.footnotes(parts)
        values = self.header_values()
        for name in self.t.headers:
            parts[name] = serialize(set_style_references(parse(parts[name]), values))
        parts["word/document.xml"] = serialize(document)
        rels = self.relations(copy.deepcopy(self.t.rels), document, self.new_rels)
        parts["word/_rels/document.xml.rels"] = serialize(rels)
        if self.numbering is not None:
            parts[self.t.targets["numbering"]] = serialize(self.numbering)
        parts["[Content_Types].xml"] = self.content_types(parts)
        parts |= {"word/media/" + name: data for name, data in self.media.items()}
        core = "docProps/core.xml"
        if core in parts:
            root = parse(parts[core])
            title = root.find("{http://purl.org/dc/elements/1.1/}title")
            if title is not None:
                title.text = self.cover_text["title"]
                parts[core] = serialize(root)
        linked = {target_of(name, r.get("Target")) for name, data in parts.items() if name.endswith(".rels")
                  for r in parse(data) if r.get("TargetMode") != "External"}
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
            for name, data in parts.items():
                if not name.startswith("word/media/") or name in linked:
                    package.writestr(name, data)

    def content_types(self, parts):
        types = parse(parts["[Content_Types].xml"])
        known = {d.get("Extension").lower() for d in types.iter(CONTENT_TYPES + "Default")}
        for extension in sorted({name.rsplit(".", 1)[1] for name in self.media} - known):
            types.insert(0, etree.Element(CONTENT_TYPES + "Default", Extension=extension,
                                          ContentType="image/" + extension))
        return serialize(types)


def set_style_references(root, values):
    """Put the new text where a header or footer shows what a STYLEREF field found."""
    code, shown = "", None
    for node in root.iter(W + "fldChar", W + "instrText", W + "t"):
        if node.tag == W + "fldChar":
            kind = node.get(W + "fldCharType")
            if kind == "begin":
                code, shown = "", None
            elif kind == "separate":
                found = re.match(r'\s*STYLEREF\s+"?(.+?)"?\s*(\\.*)?$', code)
                shown = values.get(found[1].lower()) if found else None
            else:
                shown = None
        elif node.tag == W + "instrText":
            code += node.text or ""
        elif shown is not None:
            node.text, shown = shown, ""
    return root


def read_content(path):
    """The Markdown file, as the tree that pandoc reads in it."""
    command = ["pandoc", "-f", MARKDOWN, "-t", "json", "--fail-if-warnings", str(path)]
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError:
        raise Refused("pandoc is not installed: see check_deps.py docx")
    if done.returncode:
        raise Refused(f"pandoc cannot read {path}: {done.stderr.strip()}")
    return json.loads(done.stdout)


def find_pages(docx):
    """The page of each bookmark of the contents and the lists, in a rendering by LibreOffice."""
    export = 'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
    run_soffice(["--headless", "--convert-to", export, "--outdir", str(docx.parent), str(docx)],
                check=True, capture_output=True, timeout=180)
    listed = subprocess.run(["pdfinfo", "-dests", str(docx.with_suffix(".pdf"))],
                            check=True, capture_output=True, text=True).stdout
    # LibreOffice writes "_" as "5F" in some versions.
    found = re.findall(r'^\s*(\d+) \[.*\] "(?:_|5F)((?:Toc|Ref)9\w+)"', listed, re.M)
    return {"_" + name: int(page) for page, name in found}


def fill(template_path, content, output):
    """Write the document, and return the warnings."""
    if output.resolve() in (template_path.resolve(), content.resolve()):
        raise Refused(f"{output}: the output would replace an input file")
    ast = read_content(content)
    template, folder = Template(template_path), content.resolve().parent
    known = Builder(template, ast, folder).labels
    warnings = []
    with tempfile.TemporaryDirectory() as work:
        draft = Path(work) / "draft.docx"
        # "88" keeps the room that the page number will take.
        builder = Builder(template, ast, folder, known, missing="88")
        builder.write(draft)
        try:
            pages = find_pages(draft)
        except (OSError, subprocess.SubprocessError, RuntimeError) as error:
            pages = {}
            warnings.append(f"the document could not be rendered ({error})")
    lost = set(builder.listed) - set(pages)
    if lost:
        warnings.append(f"{len(lost)} page numbers of the contents and lists were not found and are left blank: "
                        "in Word, select all and press F9")
    builder = Builder(template, ast, folder, known, pages)
    with tempfile.TemporaryDirectory(dir=output.resolve().parent) as work:
        result = Path(work) / "result.docx"
        builder.write(result)
        os.replace(result, output)
    return builder.warnings + warnings


def main():
    parser = argparse.ArgumentParser(description="Build a Word document from a template and a Markdown file.")
    parser.add_argument("template", type=Path)
    parser.add_argument("content", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        warnings = fill(args.template, args.content, args.output)
    except (Refused, OSError, ValueError) as error:
        print(f"Error: {error}\nNothing was written.", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"Warning: {warning}", file=sys.stderr)
    print("Wrote", args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
