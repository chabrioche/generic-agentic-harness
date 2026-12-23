"""Tests of fill_template.py and of the template it is used with.

The template is restyled by hand in Word: no test here counts on its colours, fonts, sizes, ids or
part names. Styles are found by the name shown in Word.
"""

import copy
import os
import re
import struct
import subprocess
import sys
import textwrap
import unittest
import zipfile
from unittest import mock

from test_smoke import SCRIPTS, SKILL, Case, needs, png

TEMPLATE = SKILL / "assets" / "technical-documentation.docx"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def metadata(**changes):
    values = {
        "title": "title: Driver of the SPI controller",
        "reference": "reference: UM4321",
        "type": "type: Programming manual",
        "revision": "revision: Rev 7 - March 2031",
        "history": "history:\n  - {date: 05-Mar-2031, revision: 7, changes: Added the `STATUS` register.}",
    }
    values.update(changes)
    return "---\n" + "\n".join(v for v in values.values() if v) + "\n---\n\n"


FILLER = "The driver moves one frame at a time and reports each error to the caller. " * 8
ROWS = "\n".join(f"| R{i:02} | Register number {i} | {i} |" for i in range(70))

FULL = metadata() + textwrap.dedent("""\
    # Introduction {.front}

    What the driver does, and its <limits> & "rules". See [](#over) and [the site](https://www.example.com/a).

    # Overview {#over}

    Set `CTRL` **before** the first frame: see [](#ports), [](#diagram), [](#regs), [](#steps), [](#glossary)
    and [this text](#steps). Be *careful*[^lab].

    [^lab]: Measured in the laboratory, see [the report](https://www.example.com/report).

        A second paragraph of the note.

    ## Steps of a transfer {#steps}

    1. Reset the block.
    2. Wait for the ready flag:
        - read it twice;
        - then go on.
    3. Start.

    Another list:

    1. Anew.
    2. Again.

    A list that starts further:

    4. Fourth.
    5. Fifth.

    ::: note
    Only for the second version.
    :::

    ::: caution
    Do not write **now**.
    :::

    ![Block diagram](wide.png){#diagram alt="A source and an output" width=80%}

    | Port | Description | Width |
    |:-----|:-----------:|------:|
    | `pclk` | Bus clock. | 1 |
    | `prdata` | Read data. | 32 |

    : Ports of the block {#ports}

    ::: source
    Values of the model only.
    :::

    | Unlisted | table |
    |----------|-------|
    | a        | b     |

    | Another | one |
    |---------|-----|
    | c       | d   |

    ```c
    int main(void)
    {

        return 0;
    }
    ```

    ![A tall image](tall.png)

    ## A long table

    | Register | Description | Value |
    |----------|-------------|------:|
    """) + ROWS + "\n\n: All the registers\n\n### Third level\n\n" + FILLER + "\n\n" + "".join(
    f"## Topic number {i}\n\n" + (FILLER + "\n\n") * 4 for i in range(1, 9)) + textwrap.dedent("""\
    ::: landscape

    # Register map {#regs}

    | Offset | Name | Description |
    |--------|------|-------------|
    | 0x00   | CTRL | Control.    |

    : Offsets

    :::

    ## After the wide page

    Portrait once more.

    # Glossary {.appendix #glossary}

    Terms, see [](#glossary).

    # Electrical data {.appendix}

    Figures of the supply.
    """)

# What the script refuses: the content after the metadata, and a part of the message.
CHAPTER = "# One {#one}\n\n"
REFUSED = {
    "block quote": (CHAPTER + "> quoted\n", "block quotes"),
    "math": (CHAPTER + "The value $x^2$.\n", "math"),
    "display math": (CHAPTER + "$$x$$\n", "math"),
    "merged cells": (CHAPTER + "+---+---+\n| a | b |\n+===+===+\n| c     |\n+-------+\n", "merged cells"),
    "list in a cell": (CHAPTER + "+-----+\n| a   |\n+=====+\n| - b |\n+-----+\n", "text only"),
    "fourth level": (CHAPTER + "## Two\n\n### Three\n\n#### Four\n", "three levels"),
    "skipped level": (CHAPTER + "### Three\n", "skipped"),
    "unknown key": (CHAPTER + "See [](#nothing).\n", "#nothing"),
    "unknown key with text": (CHAPTER + "See [here](#nothing).\n", "#nothing"),
    "unknown class": ("# One {.wide}\n", ".appendix"),
    "duplicate heading key": (CHAPTER + "## Two {#one}\n", "Duplicate identifier"),
    "duplicate key": (CHAPTER + "| a |\n|---|\n| b |\n\n: Cap {#one}\n", "given twice"),
    "landscape before a chapter": ("::: landscape\n\n# One\n\n:::\n", "before the first heading"),
    "landscape in the introduction": ("# Intro {.front}\n\n::: landscape\nText.\n:::\n\n# One\n", "chapters only"),
    "landscape in an appendix": (CHAPTER + "# A {.appendix}\n\n::: landscape\nText.\n:::\n", "chapters only"),
    "appendix in landscape": (CHAPTER + "::: landscape\n\n# A {.appendix}\n\n:::\n", "inside ::: landscape"),
    "chapter after an appendix": (CHAPTER + "# A {.appendix}\n\n# Two\n", "cannot follow"),
    "heading in an appendix": (CHAPTER + "# A {.appendix}\n\n## Two\n", "no numbered heading"),
    "no chapter": ("# Intro {.front}\n\nText.\n", "no chapter"),
    "text first": ("Text.\n\n# One\n", "before the first heading"),
    "unknown block": (CHAPTER + "::: warning\nText.\n:::\n", "not supported"),
    "open block": (CHAPTER + "::: note\nText.\n", "opened or closed"),
    "long note": (CHAPTER + "::: note\nOne.\n\nTwo.\n:::\n", "one paragraph"),
    "raw block": (CHAPTER + "```{=openxml}\n<w:p/>\n```\n", "raw code"),
    "rule": (CHAPTER + "Text.\n\n***\n", "horizontal rules"),
    "struck text": (CHAPTER + "~~old~~\n", "struck out"),
    "letters": (CHAPTER + "a) one\nb) two\n", "not letters"),
    "code in a list": (CHAPTER + "- one\n\n      code\n\n          more\n", "one paragraph"),
    "image in a line": (CHAPTER + "See ![icon](wide.png) here.\n", "inside a line"),
    "image without caption": (CHAPTER + "![](wide.png)\n", "no caption"),
    "image not found": (CHAPTER + "![Gone](gone.png)\n", "no such image"),
    "image of another kind": (CHAPTER + "![Gif](other.gif)\n", "PNG and JPEG"),
    "image size": (CHAPTER + "![Wide](wide.png){width=3cm}\n", "width"),
    "image option": (CHAPTER + "![Wide](wide.png){height=3cm}\n", "nothing else"),
    "key without caption": (CHAPTER + "| a |\n|---|\n| b |\n\n: {#t}\n", "no caption"),
    "link in a caption": (CHAPTER + "![See [](#one)](wide.png)\n", "caption"),
    "external link without text": (CHAPTER + "See [](https://example.com/zz) end.\n", "has no text"),
    "option in a table caption": (CHAPTER + "| a |\n|---|\n| b |\n\n: Cap {#t .wide}\n", "{#key} and nothing else"),
}
REFUSED_METADATA = {
    "missing field": (metadata(reference=""), "reference"),
    "missing history": (metadata(history=""), "history"),
    "unknown field": (metadata(author="author: Someone"), "author"),
    "history entry": (metadata(history="history:\n  - {date: today, revision: 1}"), "date, revision and changes"),
    "history list": (metadata(history="history: none"), "list of entries"),
}


def read(path, name):
    from lxml import etree

    with zipfile.ZipFile(path) as package:
        return etree.fromstring(package.read(name))


def style_ids(path):
    return {s.find(W + "name").get(W + "val").lower(): s.get(W + "styleId")
            for s in read(path, "word/styles.xml").findall(W + "style")}


def words(element):
    return "".join(t.text or "" for t in element.iter(W + "t"))


def styled(path, name):
    """The paragraphs of the body that have this style."""
    wanted = style_ids(path)[name.lower()]
    found = []
    for p in read(path, "word/document.xml").iter(W + "p"):
        style = p.find(f"{W}pPr/{W}pStyle")
        if style is not None and style.get(W + "val") == wanted:
            found.append(p)
    return found


def fields(element):
    """Each field as its code and the text it shows."""
    found, open_fields = [], []
    for node in element.iter(W + "fldChar", W + "instrText", W + "t"):
        if node.tag == W + "fldChar":
            kind = node.get(W + "fldCharType")
            if kind == "begin":
                open_fields.append(["", "", False])
            elif kind == "separate":
                open_fields[-1][2] = True
            else:
                code, shown, _ = open_fields.pop()
                found.append((" ".join(code.split()), shown))
        elif node.tag == W + "instrText":
            open_fields[-1][0] += node.text or ""
        elif open_fields and open_fields[-1][2]:
            open_fields[-1][1] += node.text or ""
    return found


def header_parts(rels):
    """The headers and footers, found as Word finds them: their part names are free."""
    return ["word/" + r.get("Target") for r in rels if r.get("Type").endswith(("/header", "/footer"))]


def squeezed(text):
    """Without any space: pdftotext prints none after a heading number that fills its tab."""
    return "".join(text.split())


def listed(path):
    """Each line of the contents and of the lists: its text and the page it shows."""
    entries = []
    for link in read(path, "word/document.xml").iter(W + "hyperlink"):
        pages = [shown for code, shown in fields(link) if code.startswith("PAGEREF")]
        if pages:
            text = ""
            for node in link.iter(W + "t", W + "tab", W + "fldChar"):
                if node.tag == W + "fldChar":
                    break
                text += node.text or "" if node.tag == W + "t" else " "
            entries.append((" ".join(text.split()), pages[0]))
    return entries


class Fill(Case):
    def setUp(self):
        super().setUp()
        png(self.dir / "wide.png", 900, 300)
        png(self.dir / "tall.png", 200, 2000)
        (self.dir / "other.gif").write_bytes(b"GIF89a" + bytes(20))

    def fill(self, text, template=TEMPLATE, code=0, name="out.docx"):
        content = self.dir / "content.md"
        content.write_text(text, encoding="utf-8")
        output = self.script("fill_template.py", template, content, "-o", self.dir / name, code=code)
        return self.dir / name, output

    def pages(self, docx):
        """The text of each page, in a rendering by LibreOffice."""
        subprocess.run([sys.executable, str(SCRIPTS / "office/soffice.py"), "--headless", "--convert-to", "pdf",
                        "--outdir", str(self.dir), str(docx)], check=True, capture_output=True, timeout=180)
        text = subprocess.run(["pdftotext", "-layout", str(docx.with_suffix(".pdf")), "-"],
                              capture_output=True, text=True, check=True, encoding="utf-8").stdout
        return [[" ".join(line.split()) for line in page.splitlines()] for page in text.split("\f")[:-1]]


@needs("$pandoc", "$soffice", "$pdfinfo", "$pdftotext", "lxml", "defusedxml")
class FullDocument(Fill):
    """One document that uses every element, built and rendered once."""

    @classmethod
    def setUpClass(cls):
        builder = cls("setUp")
        Fill.setUp(builder)
        cls.addClassCleanup(builder.doCleanups)
        cls.out, cls.messages = builder.fill(FULL)
        cls.printed = builder.pages(cls.out)

    def page_of(self, line):
        found = [n for n, page in enumerate(self.printed, 1) if squeezed(line) in map(squeezed, page)]
        self.assertEqual(len(found), 1, f"{line!r} is on the pages {found}")
        return found[0]

    def test_no_finding(self):
        self.assertNotIn("Warning", self.messages)
        self.script("office/validate.py", self.out)
        self.assertIn("No finding", self.script("check_layout.py", self.out))

    def test_no_sample_left(self):
        def sample_texts(path, part):
            return {words(p) for p in read(path, part).iter(W + "p") if len(words(p)) >= 20}

        def images(path):
            with zipfile.ZipFile(path) as package:
                return {package.read(n) for n in package.namelist() if n.startswith("word/media/")}

        cover = {words(p) for style in ("Doc Title", "Doc Reference", "Doc Type", "Doc Revision")
                 for p in styled(TEMPLATE, style)}
        for part in ("word/document.xml", "word/footnotes.xml"):
            samples = sample_texts(TEMPLATE, part) - cover
            self.assertTrue(samples)
            self.assertFalse(samples & sample_texts(self.out, part))
        with zipfile.ZipFile(self.out) as package:
            everything = "".join(words(read(self.out, n)) for n in package.namelist() if n.endswith(".xml")
                                 and n.startswith("word/"))
        for text in cover:
            self.assertNotIn(text, everything)
        # An image added to the cover would stay; the figure of the sample goes.
        used = {r.get("Id"): r.get("Target") for r in read(TEMPLATE, "word/_rels/document.xml.rels")}
        body = list(read(TEMPLATE, "word/document.xml").find(W + "body"))
        front = styled(TEMPLATE, "Front Heading")[0]
        start = next(i for i, block in enumerate(body) if words(block) == words(front))
        samples = set()
        with zipfile.ZipFile(TEMPLATE) as package:
            for block in body[start:]:
                for node in block.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
                    samples.add(package.read("word/" + used[node.get(R + "embed")]))
        self.assertFalse(samples & images(self.out))
        # The images of the content are there: a 900 x 300 one and a 200 x 2000 one.
        sizes = {data[16:24] for data in images(self.out)}
        self.assertLessEqual({struct.pack(">II", 900, 300), struct.pack(">II", 200, 2000)}, sizes)

    def test_cover_headers_and_footers(self):
        for style, value in (("Doc Title", "Driver of the SPI controller"), ("Doc Reference", "UM4321"),
                             ("Doc Type", "Programming manual"), ("Doc Revision", "Rev 7 - March 2031")):
            self.assertEqual({words(p) for p in styled(self.out, style)}, {value}, style)
        expected = {"doc reference": "UM4321", "doc revision": "Rev 7 - March 2031", "1": "Overview",
                    "heading 1": "Overview", "appendix heading": "Glossary", "end heading": "Revision history"}
        seen = set()
        for part in header_parts(read(self.out, "word/_rels/document.xml.rels")):
            for code, shown in fields(read(self.out, part)):
                found = re.match(r'STYLEREF "?(.+?)"?( \\.*)?$', code)
                if found:
                    self.assertEqual(shown, expected[found[1].lower()], f"{part}: {code}")
                    seen.add(found[1].lower())
        self.assertLessEqual({"doc reference", "doc revision"}, seen)

    def test_contents_and_lists_show_the_right_pages(self):
        self.assertGreaterEqual(len(self.printed), 15)
        entries = listed(self.out)
        texts = [text for text, _ in entries]
        for text in ("1 Overview", "1.1 Steps of a transfer", "1.2.1 Third level", "2 Register map",
                     "Appendix A Glossary", "Appendix B Electrical data", "Revision history",
                     "Table 1. Ports of the block", "Table 2. All the registers", "Table 3. Offsets",
                     "Table 4. Document revision history", "Figure 1. Block diagram", "Figure 2. A tall image"):
            self.assertIn(text, texts)
        self.assertEqual(len(entries), 23)
        for text, page in entries:
            self.assertEqual(page, str(self.page_of(text)), text)

    def test_references(self):
        everything = " ".join(line for page in self.printed for line in page)
        for text in ("Table 1", "Figure 1", "section 1.1", "section 2", "Appendix A", "this text"):
            self.assertIn(text, everything)
        references = [shown for code, shown in fields(read(self.out, "word/document.xml")) if code.startswith("REF ")]
        self.assertEqual(references, ["1", "Table 1", "Figure 1", "2", "1.1", "Appendix A", "Appendix A"])

    def test_numbered_lists_start_again(self):
        lines = [line for page in self.printed for line in page]
        for line in ("1. Reset the block.", "3. Start.", "1. Anew.", "2. Again.", "4. Fourth.", "5. Fifth."):
            self.assertIn(line, lines)

    def test_long_table_repeats_its_header(self):
        header = "Register Description Value"
        with_rows = [n for n, page in enumerate(self.printed) if any(re.match(r"R\d\d Register", x) for x in page)]
        self.assertGreater(len(with_rows), 1)
        for n in with_rows:
            self.assertIn(header, self.printed[n])

    def test_tables_without_caption_are_not_listed(self):
        self.assertIn("Unlisted table", [line for page in self.printed for line in page])
        self.assertEqual(len([t for t, _ in listed(self.out) if t.startswith("Table ")]), 4)

    def test_images_fit_the_page(self):
        document = read(self.out, "word/document.xml")
        section = next(document.iter(W + "sectPr"))
        size, margin = section.find(W + "pgSz"), section.find(W + "pgMar")
        width = (int(size.get(W + "w")) - int(margin.get(W + "left")) - int(margin.get(W + "right"))) * 635
        height = (int(size.get(W + "h")) - int(margin.get(W + "top")) - int(margin.get(W + "bottom"))) * 635
        extents = {d.find(WP + "docPr").get("descr"): d.find(WP + "extent") for d in document.iter(WP + "inline")}
        self.assertLessEqual(int(extents["A tall image"].get("cy")), height)
        self.assertLessEqual(abs(int(extents["A source and an output"].get("cx")) - width * 0.8), 1)
        self.assertEqual(self.page_of("Figure 2. A tall image"), int(dict(listed(self.out))["Figure 2. A tall image"]))

    def test_a_figure_does_not_hold_the_next_heading(self):
        # The tall image and the long table cannot share a page: the heading between them goes with the table.
        self.assertEqual(self.page_of("1.2 A long table"), self.page_of("Table 2. All the registers"))

    def test_appendices_and_landscape(self):
        first, second = self.page_of("Appendix A Glossary"), self.page_of("Appendix B Electrical data")
        self.assertEqual(second, first + 1)
        sizes = subprocess.run(["pdfinfo", "-f", "1", "-l", str(len(self.printed)), str(self.out.with_suffix(".pdf"))],
                               capture_output=True, text=True, check=True).stdout
        wide = [float(w) > float(h) for w, h in re.findall(r"Page +\d+ size: +([\d.]+) x ([\d.]+)", sizes)]
        landscape, after = self.page_of("2 Register map"), self.page_of("2.1 After the wide page")
        self.assertTrue(wide[landscape - 1])
        self.assertEqual(sum(wide), 1)
        self.assertGreater(after, landscape)


@needs("$pandoc", "lxml")
class Refusals(Fill):
    def refused(self, text, message):
        (self.dir / "out.docx").unlink(missing_ok=True)
        out, output = self.fill(text, code=1)
        self.assertIn(message, output)
        self.assertIn("Nothing was written", output)
        self.assertNotIn("Traceback", output)
        self.assertFalse(out.exists())

    def test_content(self):
        for case, (body, message) in REFUSED.items():
            with self.subTest(case=case):
                self.refused(metadata() + body, message)

    def test_metadata(self):
        for case, (top, message) in REFUSED_METADATA.items():
            with self.subTest(case=case):
                self.refused(top + CHAPTER, message)

    def test_the_template_is_not_replaced(self):
        template = self.dir / "template.docx"
        template.write_bytes(TEMPLATE.read_bytes())
        output = self.fill(metadata() + CHAPTER, template=template, name="template.docx", code=1)[1]
        self.assertIn("would replace", output)
        self.assertEqual(template.read_bytes(), TEMPLATE.read_bytes())


@needs("$pandoc", "lxml", "defusedxml")
class Messages(Fill):
    @needs("$soffice")
    @unittest.skipIf(sys.platform == "win32", "a shell script stands for pdfinfo")
    def test_missing_page_numbers_are_left_blank(self):
        tools = self.dir / "tools"
        tools.mkdir()
        fake = tools / "pdfinfo"
        for script in ("exit 0", "exit 1"):  # it finds nothing, or it fails
            with self.subTest(script=script):
                fake.write_text(f"#!/bin/sh\n{script}\n")
                fake.chmod(0o755)
                with mock.patch.dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ['PATH']}"):
                    out, output = self.fill(metadata() + CHAPTER + "Text.\n")
                self.assertIn("left blank", output)
                entries = listed(out)
                self.assertEqual(len(entries), 3)
                self.assertEqual({page for _, page in entries}, {""})

    def test_long_code_line(self):
        out, output = self.fill(metadata() + CHAPTER + "```\n" + "x" * 200 + "\n```\n")
        self.assertIn("too long for the page", output)
        self.assertTrue(out.exists())


@needs("$pandoc", "$soffice", "$pdfinfo", "lxml", "defusedxml")
class Guide(Fill):
    def test_the_example_builds_with_no_finding(self):
        guide = (SKILL / "references" / "docx-template.md").read_text(encoding="utf-8")
        example = re.search(r"^````markdown\n(.*?)^````$", guide, re.M | re.S)[1]
        png(self.dir / "block.png", 1200, 500)
        out, messages = self.fill(example)
        self.assertNotIn("Warning", messages)
        self.script("office/validate.py", out)
        self.assertIn("No finding", self.script("check_layout.py", out))


# ---------------------------------------------------------------- restyled templates
#
# Each change below imitates what Word or another editor can do to the file when someone restyles the
# template. The changed copy must give the same document.

PACKAGE_RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
REQUIRED_STYLES = (
    "Doc Title", "Doc Reference", "Doc Type", "Doc Revision", "Front Heading", "heading 1", "heading 2",
    "heading 3", "Appendix Heading", "End Heading", "List Bullet", "List Bullet 2", "List Number", "Note",
    "Note Label", "Caution", "Caution Label", "Code", "Code Inline", "Strong", "Hyperlink", "caption", "Figure",
    "Doc Table", "Table Text", "Table Number", "Table Note", "toc 1", "toc 2", "toc 3", "table of figures",
    "footnote text", "footnote reference",
)


def unpack(path):
    with zipfile.ZipFile(path) as package:
        return {n: package.read(n) for n in package.namelist()}


def pack(path, parts):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        for name, data in parts.items():
            package.writestr(name, data)
    return path


def read_part(parts, name):
    from lxml import etree

    return etree.fromstring(parts[name])


def edit(parts, name, change):
    from lxml import etree

    root = read_part(parts, name)
    change(root)
    parts[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def text_parts(parts):
    return ["word/document.xml", "word/footnotes.xml",
            *header_parts(read_part(parts, "word/_rels/document.xml.rels"))]


def rename_style_ids(parts):
    """A French Word writes "Titre1" where an English one writes "Heading1". The names stay."""
    styles = read_part(parts, "word/styles.xml").findall(W + "style")
    ids = {s.get(W + "styleId"): f"Sty{i}" for i, s in enumerate(styles)}
    uses = {W + n for n in ("pStyle", "rStyle", "tblStyle", "basedOn", "next", "link")}

    def change(root):
        for node in root.iter():
            if node.tag in uses:
                node.set(W + "val", ids[node.get(W + "val")])
            elif node.tag == W + "style":
                node.set(W + "styleId", ids[node.get(W + "styleId")])

    for name in [*text_parts(parts), "word/styles.xml", "word/numbering.xml"]:
        edit(parts, name, change)


def split_runs(parts):
    """Word cuts words and field codes into several runs, with spelling marks between them."""
    from lxml import etree

    def change(root):
        for text in list(root.iter(W + "t", W + "instrText")):
            if len(text.text or "") < 2:
                continue
            run = text.getparent()
            first = copy.deepcopy(run)
            half = len(text.text) // 2
            first.find(text.tag).text, text.text = text.text[:half], text.text[half:]
            for node in (first.find(text.tag), text):
                node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            run.addprevious(first)
            run.addprevious(etree.Element(W + "proofErr", {W + "type": "spellStart"}))

    for name in text_parts(parts):
        edit(parts, name, change)


def rename_parts(parts):
    """New names for the headers, footers and media, and new ids for the relationships."""
    names, ids = {}, {}

    def change(rels):
        for n, relation in enumerate(rels, 1):
            kind = relation.get("Type").rsplit("/", 1)[1]
            old = "word/" + relation.get("Target")
            if kind in ("header", "footer"):
                names[old] = f"word/part{n}.xml"
            elif kind == "image":  # the names that the script gives to the images of the content
                names[old] = f"word/media/content{len(names) + 1}.png"
            relation.set("Target", names.get(old, old)[len("word/"):])
            ids[relation.get("Id")] = f"rId{n + 40}"
            relation.set("Id", ids[relation.get("Id")])

    def point(root):
        for node in root.iter():
            for key, value in node.attrib.items():
                if key.startswith(R):
                    node.set(key, ids[value])

    edit(parts, "word/_rels/document.xml.rels", change)
    edit(parts, "word/document.xml", point)
    types = parts["[Content_Types].xml"]
    for old, new in names.items():
        types = types.replace(f'"/{old}"'.encode(), f'"/{new}"'.encode())
    parts["[Content_Types].xml"] = types
    moved = {new: parts.pop(old) for old, new in names.items()}
    parts.update(moved)


def change_look(parts, font):
    """Another colour and size, and this font, in every style."""
    def change(root):
        for node in root.iter(W + "color"):
            node.attrib.clear()
            node.set(W + "val", "7A1F5C")
        for node in root.iter(W + "rFonts"):
            node.attrib.clear()
            for script in ("ascii", "hAnsi", "cs", "eastAsia"):
                node.set(W + script, font)
        for node in root.iter(W + "sz", W + "szCs"):
            node.set(W + "val", str(int(node.get(W + "val")) + 1))

    edit(parts, "word/styles.xml", change)


def wrapper(blocks):
    from lxml import etree

    box = etree.Element(W + "sdt")
    content = etree.SubElement(box, W + "sdtContent")
    blocks[0].addprevious(box)
    content.extend(blocks)


def wrap_each_block(parts):
    def change(root):
        for block in list(root.find(W + "body"))[:-1]:
            wrapper([block])

    edit(parts, "word/document.xml", change)


def wrap_all_blocks(parts):
    """One content control around several sections."""
    edit(parts, "word/document.xml", lambda root: wrapper(list(root.find(W + "body"))[:-1]))


def references(root, kind):
    """Each section with the header or footer references it shows, its own or those of the one before."""
    shown, found = {}, []
    for section in root.iter(W + "sectPr"):
        for reference in section.findall(W + kind + "Reference"):
            shown[reference.get(W + "type")] = reference
        found.append((section, dict(shown)))
    return found


def link_footers(parts):
    """"Link to previous": a section with the footer of the one before does not say it."""
    targets = {r.get("Id"): parts.get("word/" + r.get("Target"))
               for r in read_part(parts, "word/_rels/document.xml.rels")}

    def change(root):
        sections = references(root, "footer")
        for (_, before), (section, shown) in zip(sections, sections[1:]):
            for reference in section.findall(W + "footerReference"):
                previous = before.get(reference.get(W + "type"))
                if previous is not None and targets[previous.get(R + "id")] == targets[reference.get(R + "id")]:
                    section.remove(reference)

    edit(parts, "word/document.xml", change)


def drop_samples(parts):
    """Keep the cover, the section breaks and one heading for each section."""
    ids = style_ids(TEMPLATE)
    kept = {ids[name] for name in ("front heading", "heading 1", "appendix heading", "end heading")}

    def style(block):
        found = block.find(f"{W}pPr/{W}pStyle")
        return None if found is None else found.get(W + "val")

    def document(root):
        body = root.find(W + "body")
        blocks = list(body)
        start = next(i for i, b in enumerate(blocks) if style(b) == ids["front heading"])
        seen = set()
        for block in blocks[start:-1]:
            if next(block.iter(W + "sectPr"), None) is not None:
                continue
            if style(block) in kept - seen:
                seen.add(style(block))
            else:
                body.remove(block)

    def footnotes(root):
        for note in root.findall(W + "footnote"):
            if not note.get(W + "type"):
                root.remove(note)

    edit(parts, "word/document.xml", document)
    edit(parts, "word/footnotes.xml", footnotes)
    body = parts["word/document.xml"]

    def relations(rels):
        for relation in list(rels):
            if relation.get("Type").endswith("/image") and f'"{relation.get("Id")}"'.encode() not in body:
                del parts["word/" + relation.get("Target")]
                rels.remove(relation)

    edit(parts, "word/_rels/document.xml.rels", relations)


# The changes after which the rendered pages are exactly those of the template.
SAME_PAGES = {
    "style ids renamed": rename_style_ids,
    "runs split": split_runs,
    "parts renamed": rename_parts,
    "each block in a content control": wrap_each_block,
    "all blocks in one content control": wrap_all_blocks,
    "footers linked to the previous section": link_footers,
    "samples removed": drop_samples,
}


def paragraphs(path):
    """The text of each paragraph of each part, without the page numbers of the contents and lists."""
    found = []
    for name in sorted(text_parts(unpack(path))):
        for p in read(path, name).iter(W + "p"):
            text = words(p)
            for link in p.iter(W + "hyperlink"):
                for code, shown in fields(link):
                    if code.startswith("PAGEREF"):
                        text = text.removesuffix(shown)
            found.append((name, text))
    return found


def headers(path):
    """What the STYLEREF fields of the headers and footers show."""
    # LibreOffice writes STYLEREF "1" where Word writes STYLEREF 1.
    return {(code.replace('"', ""), shown) for name in header_parts(read(path, "word/_rels/document.xml.rels"))
            for code, shown in fields(read(path, name)) if "STYLEREF" in code}


# FULL has bullets at the second level only.
RESTYLED = FULL + "\n- A bullet at the first level.\n"


@needs("$pandoc", "$soffice", "$pdfinfo", "$pdftotext", "$pdffonts", "lxml", "defusedxml")
class Restyled(Fill):
    """The same content, on the template and on altered copies of it."""

    @classmethod
    def setUpClass(cls):
        builder = cls("setUp")
        Fill.setUp(builder)
        cls.addClassCleanup(builder.doCleanups)
        cls.original, _ = builder.fill(RESTYLED)
        cls.printed = builder.pages(cls.original)

    def altered(self, change):
        parts = unpack(TEMPLATE)
        change(parts)
        return pack(self.dir / "altered.docx", parts)

    def build(self, template):
        out, messages = self.fill(RESTYLED, template=template)
        self.assertNotIn("Warning", messages)
        return out

    def fonts(self, docx):
        listed_fonts = subprocess.run(["pdffonts", str(docx.with_suffix(".pdf"))],
                                      capture_output=True, text=True, check=True).stdout
        return {line.split()[0].split("+")[-1] for line in listed_fonts.splitlines()[2:]}

    def families(self, docx):
        """The fonts of the rendering without their weight and slant: "DejaVuSerif"."""
        return {name.split("-")[0] for name in self.fonts(docx)}

    def assert_pages_listed(self, out, printed):
        for text, page in listed(out):
            found = [n for n, lines in enumerate(printed, 1) if squeezed(text) in map(squeezed, lines)]
            self.assertEqual([page], [str(n) for n in found], text)

    def test_same_pages(self):
        for case, change in SAME_PAGES.items():
            with self.subTest(case=case):
                template = self.altered(change)
                if change is not link_footers:  # Word may have saved the template with its footers linked
                    self.assertNotEqual(unpack(template), unpack(TEMPLATE))
                out = self.build(template)
                self.script("office/validate.py", out)
                self.assertEqual(self.pages(out), self.printed)
                self.assertEqual(headers(out), headers(self.original))

    def test_headers_linked_to_the_previous_section(self):
        """The last section shows the header of the one before: said by a reference, or by none."""
        def point(linked):
            def change(root):
                (_, before), (last, _) = references(root, "header")[-2:]
                for reference in last.findall(W + "headerReference"):
                    last.remove(reference)
                if not linked:
                    for n, reference in enumerate(before.values()):
                        last.insert(n, copy.deepcopy(reference))

            return lambda parts: edit(parts, "word/document.xml", change)

        said = self.pages(self.build(self.altered(point(False))))
        out = self.build(self.altered(point(True)))
        self.script("office/validate.py", out)
        self.assertEqual(self.pages(out), said)

    def test_changed_look(self):
        """Lines and pages break elsewhere: compare the texts of the file, and check the page numbers."""
        used = self.families(self.original)
        # A font that the template does not use yet, whatever it was restyled with.
        font = next(f for f in ("DejaVu Serif", "DejaVu Sans", "Liberation Serif") if f.replace(" ", "") not in used)
        template = self.altered(lambda parts: change_look(parts, font))
        out = self.build(template)
        self.script("office/validate.py", out)
        self.assertEqual(paragraphs(out), paragraphs(self.original))
        self.assertEqual(unpack(out)["word/styles.xml"], unpack(template)["word/styles.xml"])
        printed = self.pages(out)
        self.assert_pages_listed(out, printed)
        self.assertIn(font.replace(" ", ""), self.families(out))

        changed = self.dir / "changed.docx"
        self.script("replace_text.py", out, "Portrait once more.", "Portrait once again.", "-o", changed)
        report = self.script("compare_layout.py", out, changed)
        self.assertIn('"Portrait once more." -> "Portrait once again."', report)

    def test_saved_by_libreoffice(self):
        """LibreOffice rewrites much of the file: only the cover, the headers and the contents are checked."""
        folder = self.dir / "saved"
        subprocess.run([sys.executable, str(SCRIPTS / "office/soffice.py"), "--headless", "--convert-to", "docx",
                        "--outdir", str(folder), str(TEMPLATE)], check=True, capture_output=True, timeout=180)
        out = self.build(folder / TEMPLATE.name)
        printed = self.pages(out)
        for line in ("Driver of the SPI controller", "UM4321", "Programming manual", "Rev 7 - March 2031"):
            self.assertIn(line, " ".join(printed[0]))
        self.assertEqual(headers(out), headers(self.original))
        self.assertEqual([t for t, _ in listed(out)], [t for t, _ in listed(self.original)])
        self.assert_pages_listed(out, printed)

    def refused(self, template, message):
        (self.dir / "out.docx").unlink(missing_ok=True)
        out, output = self.fill(RESTYLED, template=template, code=1)
        self.assertIn(message, output)
        self.assertIn("Nothing was written", output)
        self.assertNotIn("Traceback", output)
        self.assertFalse(out.exists())

    def test_missing_style(self):
        for name in REQUIRED_STYLES:
            def rename(root):
                style = next(s for s in root.findall(W + "style")
                             if s.find(W + "name").get(W + "val").lower() == name.lower())
                style.find(W + "name").set(W + "val", "Renamed")
                for aliases in style.findall(W + "aliases"):
                    style.remove(aliases)

            with self.subTest(style=name):
                self.refused(self.altered(lambda parts: edit(parts, "word/styles.xml", rename)), f'"{name}"')

    def test_missing_section(self):
        ids = style_ids(TEMPLATE)

        def has(blocks, name):
            return any(s.get(W + "val") == ids[name] for b in blocks for s in b.iter(W + "pStyle"))

        def landscape(blocks):
            return any(s.get(W + "orient") == "landscape" for b in blocks for s in b.iter(W + "pgSz"))

        # What tells the section to cut, and what the script says is missing.
        for wanted, message in (
                (lambda blocks: has(blocks, "heading 1") and not landscape(blocks), '"heading 1"'),
                (landscape, "landscape section"),
                (lambda blocks: has(blocks, "appendix heading"), '"Appendix Heading"'),
                (lambda blocks: has(blocks, "end heading"), '"End Heading"')):
            def cut(root):
                body = root.find(W + "body")
                sections, blocks = [], []
                for block in body:
                    blocks.append(block)
                    if next(block.iter(W + "sectPr"), None) is not None:
                        sections.append(blocks)
                        blocks = []
                # The last section break ends the body itself: it stays.
                for block in [b for blocks in sections if wanted(blocks) for b in blocks]:
                    if block.tag != W + "sectPr":
                        body.remove(block)

            with self.subTest(section=message):
                self.refused(self.altered(lambda parts: edit(parts, "word/document.xml", cut)), message)


if __name__ == "__main__":
    unittest.main()
