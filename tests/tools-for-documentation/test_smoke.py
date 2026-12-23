"""One smoke test per format for skills/tools-for-documentation.

    python3 -m unittest discover -s tests/tools-for-documentation -v

No network. The files are created on the fly. A test whose tool is missing is skipped, with the
reason: read the skipped tests before calling a run complete.
"""

import html
import importlib.util
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
import zlib
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "tools-for-documentation"
SCRIPTS = SKILL / "scripts"
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def needs(*tools):
    """Python modules by name, commands as "$name", Node packages as "node:name"."""
    missing = []
    for tool in tools:
        if tool.startswith("$"):
            ok = shutil.which(tool[1:]) is not None
        elif tool.startswith("node:"):
            code = "require.resolve(process.argv[1])"
            ok = shutil.which("node") and subprocess.run(["node", "-e", code, tool[5:]], capture_output=True).returncode == 0
        else:
            ok = importlib.util.find_spec(tool) is not None
        if not ok:
            missing.append(tool.lstrip("$"))
    return unittest.skipIf(missing, f"missing: {', '.join(missing)}")


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def script(self, name, *args, code=0):
        done = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)],
                              capture_output=True, text=True, cwd=self.dir, timeout=180)
        output = done.stdout + done.stderr
        self.assertEqual(done.returncode, code, f"{name}: {output}")
        return output

    def part(self, package, name):
        with zipfile.ZipFile(package) as z:
            return z.read(name).decode("utf-8")

    def rewrite(self, source, target, changes):
        with zipfile.ZipFile(source) as a, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as b:
            for name in a.namelist():
                data = a.read(name).decode("utf-8") if name in changes else a.read(name)
                b.writestr(name, changes[name](data) if name in changes else data)
        return target


def png(path, width, height):
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = (b"\0" + b"\xcc\xdd\xee" * width) * height
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def without_code(text):
    """A link shown in code is an example, not a link of the page."""
    return re.sub(r"`[^`\n]*`", "", re.sub(r"^(`{3,}).*?^\1$", "", text, flags=re.M | re.S))


class SkillFiles(unittest.TestCase):
    def test_skill_md_limits(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        description = re.search(r'^description: "(.*)"$', text, re.M).group(1)
        self.assertLessEqual(len(description), 1024)
        self.assertLessEqual(len(text.splitlines()), 120)
        self.assertIn("name: tools-for-documentation\n", text)
        for word in ".docx .dotx .pptx .potx .xlsx .xlsm .xltx .csv .tsv .pdf forms OCR".split():
            self.assertIn(word, description)

    def test_links_and_script_names_exist(self):
        for page in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]:
            text = page.read_text(encoding="utf-8")
            for target in re.findall(r"\]\(([^)#:\s]+)(?:#[^)]*)?\)", without_code(text)):
                self.assertTrue((page.parent / target).exists(), f"{page.name}: {target}")
            for target in re.findall(r"(?<![\w./])((?:scripts|assets)/[\w/.-]+\.(?:py|js))", text):
                self.assertTrue((SKILL / target).exists(), f"{page.name}: {target}")

    def test_starter_stays_small(self):
        """Each new Word document starts from a copy of it: its length is a cost in tokens."""
        self.assertLessEqual(len((SKILL / "assets" / "docx-starter.js").read_text(encoding="utf-8").splitlines()), 480)

    def test_section_links_exist(self):
        for page in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]:
            text = page.read_text(encoding="utf-8")
            for file, section in re.findall(r"\]\(([^)#:\s]*)#([^)\s]+)\)", without_code(text)):
                target = (page.parent / file if file else page).read_text(encoding="utf-8")
                titles = re.findall(r"^#+ (.+)$", target, re.M)
                slugs = {re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-") for t in titles}
                self.assertIn(section, slugs, f"{page.name}: {file}#{section}")


class CheckDeps(Case):
    def test_missing_tool_is_reported(self):
        code = ("import runpy, sys, shutil; sys.path.insert(0, %r); shutil.which = lambda *a, **k: None; "
                "sys.argv = ['check_deps.py', 'pdf']; runpy.run_path(%r, run_name='__main__')" % (str(SCRIPTS), str(SCRIPTS / "check_deps.py")))
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("MISSING  qpdf", done.stdout)

    @unittest.skipIf(sys.platform == "win32", "a shell script stands for LibreOffice")
    def test_libreoffice_outside_the_path(self):
        fake = self.dir / "soffice"
        fake.write_text("#!/bin/sh\n")
        fake.chmod(0o755)
        code = ("import os, sys; sys.path.insert(0, sys.argv[1]); os.environ['PATH'] = '/nowhere'; "
                "from office import soffice as s; s._OUTSIDE_PATH = (sys.argv[2],); s._needs_shim = lambda: False; "
                "print(s.soffice_folder(), s.get_soffice_env()['PATH'])")
        done = subprocess.run([sys.executable, "-c", code, str(SCRIPTS), str(self.dir)], capture_output=True, text=True)
        self.assertEqual(done.stdout.split(), [str(self.dir), f"/nowhere:{self.dir}"], done.stderr)

    def test_tool_for_one_task_does_not_fail_the_check(self):
        code = ("import runpy, sys; sys.path.insert(0, %r); sys.argv = ['check_deps.py', 'pptx']; "
                "from importlib import util; "
                "util.find_spec = lambda name, find=util.find_spec: object(); import shutil; "
                "shutil.which = lambda name, *a, **k: None if name == 'node' else '/bin/' + name; "
                "runpy.run_path(%r, run_name='__main__')" % (str(SCRIPTS), str(SCRIPTS / "check_deps.py")))
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("MISSING  pptxgenjs (create a deck only)", done.stdout)

    def test_unknown_format(self):
        self.script("check_deps.py", "odt", code=2)


@needs("docx", "defusedxml", "lxml")
class Word(Case):
    def source(self):
        """A document whose texts are cut into several runs, as Word does."""
        import docx

        document = docx.Document()
        header = document.sections[0].header.paragraphs[0]
        header.add_run("Contrat {{CLI")
        header.add_run("ENT}}")
        body = document.add_paragraph()
        for piece in ("Le délai est de tren", "te jours, ", "sauf accord."):
            body.add_run(piece)
        document.add_paragraph("Un autre délai.")
        path = self.dir / "source.docx"
        document.save(path)
        # The template of python-docx has a zoom without a percentage, which the schema refuses.
        fixed = lambda xml: re.sub(r"<w:zoom[^>]*/>", '<w:zoom w:percent="100"/>', xml)
        return self.rewrite(path, self.dir / "fixed.docx", {"word/settings.xml": fixed})

    def test_merge_runs_reaches_the_header(self):
        merged = self.dir / "merged.docx"
        self.script("merge_runs.py", self.source(), "-o", merged)
        with zipfile.ZipFile(merged) as z:
            headers = "".join(z.read(n).decode() for n in z.namelist() if n.startswith("word/header"))
        self.assertIn("{{CLIENT}}", headers)
        self.assertIn("trente jours", self.part(merged, "word/document.xml"))
        self.script("office/validate.py", merged)

    def test_merge_runs_leaves_fields_and_images_apart(self):
        run = lambda inside: f"<w:r>{inside}</w:r>"
        field = (run('<w:fldChar w:fldCharType="begin"/>') + run("<w:instrText>PAGE</w:instrText>")
                 + run('<w:fldChar w:fldCharType="separate"/>') + run("<w:t>7</w:t>")
                 + run('<w:fldChar w:fldCharType="end"/>'))
        paragraph = f"<w:p>{run('<w:t xml:space="preserve">Un </w:t>')}{run('<w:t>mot</w:t>')}{field}</w:p>"
        path = self.rewrite(self.source(), self.dir / "field.docx",
                            {"word/document.xml": lambda xml: xml.replace("<w:body>", "<w:body>" + paragraph)})
        self.script("merge_runs.py", path, "-o", self.dir / "merged.docx")
        first = self.part(self.dir / "merged.docx", "word/document.xml").split("</w:p>")[0]
        self.assertRegex(first, r"<w:t[^>]*>Un mot</w:t>")
        self.assertEqual(len(re.findall(r"<w:r>|<w:r ", first)), 6)

    @needs("$soffice")
    def test_accept_changes(self):
        change = 'w:id="90" w:author="A" w:date="2026-01-01T00:00:00Z"'
        tracked = (f'<w:p><w:r><w:t xml:space="preserve">Prix </w:t></w:r><w:del {change}><w:r><w:delText>ancien</w:delText></w:r></w:del>'
                   f'<w:ins {change.replace("90", "91")}><w:r><w:t>nouveau</w:t></w:r></w:ins></w:p>')
        path = self.rewrite(self.source(), self.dir / "tracked.docx",
                            {"word/document.xml": lambda xml: xml.replace("<w:body>", "<w:body>" + tracked)})
        self.script("accept_changes.py", path, self.dir / "clean.docx")
        xml = self.part(self.dir / "clean.docx", "word/document.xml")
        self.assertIn("nouveau", xml)
        self.assertNotRegex(xml, r"ancien|<w:ins |<w:del ")

    def test_accept_changes_never_claims_a_false_success(self):
        code = ("import runpy, subprocess, sys; from types import SimpleNamespace as N; sys.path.insert(0, %r); "
                "subprocess.run = lambda *a, **k: N(returncode=0, stderr='', stdout=''); "
                "sys.argv = ['accept_changes.py', 'tracked.docx', 'out.docx']; "
                "runpy.run_path(%r, run_name='__main__')" % (str(SCRIPTS), str(SCRIPTS / "accept_changes.py")))
        self.rewrite(self.source(), self.dir / "tracked.docx", {"word/document.xml": lambda xml: xml.replace(
            "<w:body>", '<w:body><w:p><w:ins w:id="90" w:author="A"><w:r><w:t>x</w:t></w:r></w:ins></w:p>')})
        done = subprocess.run([sys.executable, "-c", code], cwd=self.dir, capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("1 tracked change(s) left", done.stdout)

    def test_replace_text_keeps_everything_else(self):
        run = lambda text, style="": f'<w:r><w:rPr>{style}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'
        paragraph = "<w:p>" + run("Le prix est de ") + run("12", "<w:b/>") + run("0 €", "<w:b/>") + run(" par l\u2019unité.") + "</w:p>"
        source = self.rewrite(self.source(), self.dir / "price.docx",
                              {"word/document.xml": lambda xml: xml.replace("<w:body>", "<w:body>" + paragraph)})
        out = self.dir / "out.docx"
        self.script("replace_text.py", source, "Le prix est de 120 € par l'unité", "Le tarif est de 95 € par l'unité", "-o", out)
        expected = ("<w:p>" + run("Le tarif est de ") + run("95", "<w:b/>") + run(" €", "<w:b/>") + run(" par l\u2019unité.") + "</w:p>")
        plain = lambda xml: re.sub(r"<w:rPr></w:rPr>|<w:rPr/>", "", xml)
        self.assertIn(plain(expected), plain(self.part(out, "word/document.xml")))
        with zipfile.ZipFile(source) as a, zipfile.ZipFile(out) as b:
            self.assertEqual(a.namelist(), b.namelist())
            self.assertEqual([n for n in a.namelist() if a.read(n) != b.read(n)], ["word/document.xml"])
        self.script("office/validate.py", out, "--original", source)

    def test_replace_text_refuses_what_is_not_sure(self):
        source, out = self.source(), self.dir / "out.docx"
        for old, new, reason in (("délai", "terme", "found 2 times"), ("absent", "x", "not found"), ("trente", "a\tb", "a tab")):
            self.assertIn(reason, self.script("replace_text.py", source, old, new, "-o", out, code=1))
            self.assertFalse(out.exists())
        self.script("replace_text.py", source, "délai", "terme", "--all", "-o", out)
        self.assertEqual(self.part(out, "word/document.xml").count("terme"), 2)
        changes = self.dir / "changes.json"
        changes.write_text(json.dumps([{"old": "trente jours", "new": "un mois"}, {"old": "{{CLIENT}}", "new": "R&D <Sud>"}]))
        self.script("replace_text.py", source, "--map", changes, "-o", out)
        with zipfile.ZipFile(out) as z:
            self.assertIn("R&amp;D &lt;Sud&gt;", "".join(z.read(n).decode() for n in z.namelist() if n.startswith("word/header")))
        changes.write_text(json.dumps([{"old": "trente jours", "new": "un mois"}, {"old": "jours, sauf", "new": "semaines, hors"}]))
        self.assertIn("same words", self.script("replace_text.py", source, "--map", changes, "-o", out, code=1))

    def test_replace_text_follows_in_the_table_of_contents(self):
        char = lambda kind: f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'
        text = "<w:r><w:t>Portée</w:t></w:r>"
        toc = f'<w:p>{char("begin")}<w:r><w:instrText>TOC \\o</w:instrText></w:r>{char("separate")}{text}{char("end")}</w:p><w:p>{text}</w:p>'
        source = self.rewrite(self.source(), self.dir / "toc.docx",
                              {"word/document.xml": lambda xml: xml.replace("<w:body>", "<w:body>" + toc)})
        report = self.script("replace_text.py", source, "Portée", "Périmètre", "-o", self.dir / "out.docx")
        self.assertIn("1 replaced", report)
        self.assertIn("table of contents", report)
        self.assertEqual(self.part(self.dir / "out.docx", "word/document.xml").count("Périmètre"), 2)

    @needs("$soffice", "$pdftoppm", "PIL")
    def test_compare_layout(self):
        source, out = self.source(), self.dir / "out.docx"
        self.script("merge_runs.py", source, "-o", out)
        self.assertIn("no visible difference", self.script("compare_layout.py", source, out))
        self.script("replace_text.py", source, "trente jours", "soixante jours", "-o", out)
        report = self.script("compare_layout.py", source, out, "--images", self.dir / "images")
        self.assertIn('trente jours, sauf accord." ->', report)
        self.assertIn("page 1: looks different", report)
        self.assertTrue((self.dir / "images" / "compare-1.png").exists())
        bold = self.rewrite(source, self.dir / "bold.docx", {"word/document.xml": lambda xml: xml.replace(
            "<w:r><w:t>Un autre", "<w:r><w:rPr><w:b/></w:rPr><w:t>Un autre")})
        self.assertIn('formatting of "Un autre délai.": + b', self.script("compare_layout.py", source, bold, code=1))

        # Two colors of the same gray: only a comparison in color sees the difference.
        paint = lambda color: self.rewrite(source, self.dir / f"{color}.docx", {"word/document.xml": lambda xml: xml.replace(
            "<w:r><w:t>Un autre", f'<w:r><w:rPr><w:color w:val="{color}"/></w:rPr><w:t>Un autre')})
        report = self.script("compare_layout.py", paint("C80000"), paint("006600"), code=1)
        self.assertIn('+ color val="006600"', report)
        self.assertIn("page 1: looks different", report)

    @needs("$soffice", "$pdftoppm", "PIL")
    def test_recipe_for_a_new_table_row(self):
        import docx

        document = docx.Document(self.source())
        table = document.add_table(rows=3, cols=3)
        for cell in table._cells:
            cell.paragraphs[0].add_run("Support").bold = True
            cell.paragraphs[0].add_run(" continu")
        source, out = self.dir / "table.docx", self.dir / "out.docx"
        document.save(source)
        with zipfile.ZipFile(source) as z:
            z.extractall(self.dir / "unpacked")
        guide = (SKILL / "references" / "docx.md").read_text(encoding="utf-8")
        recipe = next(b for b in re.findall(r"```python\n(.*?)```", guide, re.S) if "copy_after" in b)
        exec(textwrap.dedent(recipe.replace("unpacked/", f"{self.dir}/unpacked/")), {})
        xml = (self.dir / "unpacked" / "word" / "document.xml").read_text(encoding="utf-8")
        self.rewrite(source, out, {"word/document.xml": lambda _: xml})
        rows = docx.Document(out).tables[0].rows
        self.assertEqual([c.text for c in rows[3].cells], ["Weekend cover", "On call", "6,000 €"])
        self.assertTrue(rows[3].cells[0].paragraphs[0].runs[0].bold)
        self.assertEqual(rows[2].cells[0].text, "Support continu")
        self.script("office/validate.py", out, "--original", source)
        report = self.script("compare_layout.py", source, out, code=1)
        self.assertIn("table rows: 3 -> 4", report)
        self.assertNotIn("formatting of", report)
        margins = self.rewrite(out, self.dir / "margins.docx", {
            "word/document.xml": lambda x: re.sub(r'w:left="\d+"', 'w:left="700"', x)})
        self.assertRegex(self.script("compare_layout.py", source, margins, code=1), r'\+ pgMar .*left="700"')

    def test_comment_on_a_passage(self):
        source, out = self.source(), self.dir / "out.docx"
        self.script("comment.py", source, "Trop long", "--anchor", "trente jours", "-o", out)
        self.script("comment.py", out, "D'accord", "--parent", "0")
        xml = self.part(out, "word/document.xml")
        inside = xml.split('<w:commentRangeStart w:id="0"/>')[1].split('<w:commentRangeEnd w:id="0"/>')[0]
        self.assertEqual("".join(re.findall(r"<w:t[^>]*>([^<]*)", inside)), "trente jours")
        self.assertEqual(xml.count("<w:commentReference"), 2)
        self.script("office/validate.py", out, "--original", source, "--author", "Claude")
        self.assertNotIn("invisible", self.script("check_layout.py", out, code=1))

    def test_comment_errors_leave_the_file_alone(self):
        source = self.source()
        before = source.read_bytes()
        self.assertIn("found 2 times", self.script("comment.py", source, "x", "--anchor", "délai", code=1))
        self.assertIn("not found", self.script("comment.py", source, "x", "--anchor", "absent", code=1))
        self.assertEqual(source.read_bytes(), before)
        self.script("comment.py", source, "x", "--anchor", "délai", "--nth", "2")

    def test_untracked_change_is_detected(self):
        source = self.source()
        changed = self.rewrite(source, self.dir / "changed.docx",
                               {"word/document.xml": lambda xml: xml.replace("Un autre", "Un nouveau")})
        self.script("office/validate.py", changed, "--original", source)
        self.script("office/validate.py", changed, "--original", source, "--author", "Claude", code=1)

    def test_layout_defects_are_reported(self):
        import docx
        from docx.shared import Cm

        png(self.dir / "wide.png", 40, 10)
        document = docx.Document()
        document.add_picture(str(self.dir / "wide.png"), width=Cm(30))
        table = document.add_table(rows=20, cols=2)
        table.cell(0, 0).text = "Réf."
        for title in ("Un", "Deux"):
            document.add_heading(title, 1)
            document.add_paragraph("Étape", style="List Number")._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = 1
        path = self.dir / "bad.docx"
        document.save(path)
        toc = ('<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText>TOC \\o "1-3"</w:instrText></w:r>'
               '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
        path = self.rewrite(path, self.dir / "bad2.docx", {
            "word/document.xml": lambda xml: xml.replace("<w:body>", "<w:body>" + toc),
            "word/styles.xml": lambda xml: re.sub(r"<w:lang [^>]*/>", "", xml),
            "word/numbering.xml": lambda xml: re.sub(r'(w:ilvl="0".*?<w:numFmt w:val=")bullet', r"\1decimal", xml, flags=re.S),
        })
        report = self.script("check_layout.py", path, code=1)
        for expected in ("table of contents is empty", "no language", "wider than the text area",
                         "no alternative text", "no repeated header row", "numbered list goes on"):
            self.assertIn(expected, report)
        self.assertIn("No new finding", self.script("check_layout.py", path, "--original", path))

    @needs("node:docx", "$soffice", "$pdftotext")
    def test_starter(self):
        shutil.copy(SKILL / "assets" / "docx-starter.js", self.dir / "doc.js")
        done = subprocess.run(["node", "doc.js", str(SKILL), "out.docx"], cwd=self.dir, capture_output=True, text=True, timeout=180)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("No page numbers", done.stderr)
        out = self.dir / "out.docx"
        self.script("office/validate.py", out)
        self.script("check_layout.py", out)
        toc = self.part(out, "word/document.xml").split("</w:sdt>")[0]
        self.assertRegex(toc, r"Contexte</w:t><w:tab/><w:t[^>]*>2<")
        with zipfile.ZipFile(out) as z:
            self.assertFalse([n for n in z.namelist() if n.endswith("/")])

    @needs("node:docx", "$soffice", "$pdfinfo")
    def test_starter_with_long_headings_and_several_images(self):
        png(self.dir / "a.png", 40, 10)
        code = (SKILL / "assets" / "docx-starter.js").read_text(encoding="utf-8")
        long = "Un titre volontairement long qui occupe plusieurs lignes dans le document " * 2
        body = f"""function content() {{ return [
  toc(), pageBreak(), h1({json.dumps(long)}), figure("a.png", "Un", "Un"), figure("a.png", "Deux", "Deux"),
  h1("Suite"), p("Texte."), pageBreak(), h1("Fin"), p("Texte."),
]; }}

"""
        start, end = code.index("function content("), code.index("const FOOTNOTES")
        code = code[:start] + body + code[end:]
        (self.dir / "doc.js").write_text(code, encoding="utf-8")
        done = subprocess.run(["node", "doc.js", str(SKILL), "out.docx"], cwd=self.dir, capture_output=True, text=True, timeout=180)
        self.assertEqual((done.returncode, "No page numbers" in done.stderr), (0, False), done.stderr)
        xml = self.part(self.dir / "out.docx", "word/document.xml")
        toc = xml.split("</w:sdt>")[0]
        pages = [int(n) for n in re.findall(r"<w:tab/><w:t[^>]*>(\d+)<", toc)]
        self.assertEqual(len(pages), 3, pages)
        self.assertEqual((pages[1] - pages[0], pages[2] - pages[1]), (0, 1), pages)
        ids = re.findall(r'<wp:docPr id="(\d+)"', xml)
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2)
        same = self.rewrite(self.dir / "out.docx", self.dir / "same.docx", {
            "word/document.xml": lambda x: re.sub(r'<wp:docPr id="\d+"', '<wp:docPr id="1"', x)})
        self.assertNotIn("have the same id", self.script("check_layout.py", self.dir / "out.docx"))
        self.assertIn("have the same id", self.script("check_layout.py", same, code=1))


    def starter(self, content, settings=None, footnotes=None, code=0):
        """Runs the starter with another content(). Without an error, the file must pass both checkers."""
        source = (SKILL / "assets" / "docx-starter.js").read_text(encoding="utf-8")
        body = (f"Object.assign(SETTINGS, {json.dumps(settings or {})});\n"
                f"function content() {{ return [\n{content}\n]; }}\n\n")
        start, end = source.index("function content("), source.index("const FOOTNOTES")
        source = source[:start] + body + source[end:]
        source = re.sub(r"const FOOTNOTES = .*;", lambda _: f"const FOOTNOTES = {json.dumps(footnotes or {})};", source)
        (self.dir / "doc.js").write_text(source, encoding="utf-8")
        out = self.dir / "out.docx"
        out.unlink(missing_ok=True)
        done = subprocess.run(["node", "doc.js", str(SKILL), "out.docx"], cwd=self.dir, capture_output=True, text=True, timeout=180)
        self.assertEqual(done.returncode, code, done.stderr)
        self.stderr = done.stderr
        if code:
            self.assertFalse(out.exists())
            return done.stderr
        self.assertNotIn("No page numbers", done.stderr)
        self.script("office/validate.py", out)
        self.script("check_layout.py", out)
        return out

    @staticmethod
    def text_of(xml):
        return "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", xml))

    def paragraphs(self, package, name="word/document.xml"):
        """(xml, text) of each paragraph, the table of contents left out."""
        xml = self.part(package, name).split("</w:sdt>")[-1]
        return [(x, self.text_of(x)) for x in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)]

    @needs("node:docx", "$soffice", "$pdfinfo")
    def test_starter_inline_markup_and_french_spaces(self):
        sentence = "Prix : 12 500 € ; soit 5 MHz, 8 % et « oui » ? Non !"
        french = "Prix\xa0: 12\xa0500\xa0€\xa0; soit 5\xa0MHz, 8\xa0% et «\xa0oui\xa0»\xa0? Non\xa0!"
        literal = "lire : 10 000 Hz **x**"
        content = f"""
  h1("Essai"),
  p({json.dumps(sentence)}),
  p("Un `{literal}` et **du gras avec `code`**, puis **4 ms** ici."),
  p([new TextRun("**brut** :")]),
  ...bullets(["Puce `a_1` : **forte**"]),
  ...numbered(["Étape **une**"]),
  ...table({{ header: ["**Nom** :", "`id`"], widths: [50, 50], rows: [["`x : y`", "**2 000** €"]] }}),
  caption("table", "Valeurs de `x` : **toutes**"),
  p(["Note", footnote(1)]),
"""
        notes = {"1": "Voir `a ; b` : **ici**."}
        for language in ("fr-FR", "en-US"):
            with self.subTest(language):
                out = self.starter(content, {"language": language}, notes)
                body = self.paragraphs(out)
                texts = [t for _, t in body]
                xml = "".join(x for x, _ in body)
                self.assertIn(french if language == "fr-FR" else sentence, texts)
                self.assertIn(f"Un {literal} et du gras avec code, puis " + ("4\xa0ms ici." if language == "fr-FR" else "4 ms ici."), texts)
                self.assertIn("**brut** :", texts)
                everything = "".join(texts).replace("**brut**", "").replace("**x**", "")
                self.assertNotRegex(everything, r"\*\*|`")
                self.assertIn("x : y", texts)          # code in a table cell
                if language == "fr-FR":
                    for expected in ("Puce a_1\xa0: forte", "Nom\xa0:", "2\xa0000\xa0€"):
                        self.assertIn(expected, texts)
                    footnotes = "".join(t for _, t in self.paragraphs(out, "word/footnotes.xml"))
                    self.assertIn("Voir a ; b\xa0: ici.", footnotes)
                else:
                    self.assertNotIn("\xa0", everything.replace("\xa0: Valeurs", ""))  # the colon of the labels
                runs = {self.text_of(r): r for r in re.findall(r"<w:r>.*?</w:r>", xml, re.S)}
                for code in (literal, "code", "a_1", "id", "x : y"):
                    self.assertIn('w:ascii="Courier New"', runs[code], code)
                    self.assertIn("<w:noProof/>", runs[code], code)
                for strong in ("forte", "une", "toutes"):
                    self.assertIn("<w:b/>", runs[strong], strong)
                self.assertIn("<w:b/>", runs["code"])
                self.assertNotIn("<w:b/>", runs[literal])

    @needs("node:docx", "$soffice", "$pdfinfo", "$pdftotext")
    def test_starter_numbered_headings(self):
        content = """
  toc(), pageBreak(),
  h1("Alpha"), h2("Bravo"), h3("Charlie"), h2("Delta"), h1("Echo"), h2("Foxtrot"), h3("Golf"),
  h1("Hotel"), h2("India"), p("Texte."),
"""
        expected = ["1 Alpha", "1.1 Bravo", "1.1.1 Charlie", "1.2 Delta", "2 Echo", "2.1 Foxtrot",
                    "2.1.1 Golf", "3 Hotel", "3.1 India"]
        for depth in (3, 2):
            with self.subTest(depth=depth):
                out = self.starter(content, {"numberedHeadings": True, "tocDepth": depth})
                xml = self.part(out, "word/document.xml")
                entries = [self.text_of(x) for x in re.findall(r"<w:p[ >].*?</w:p>", xml.split("</w:sdt>")[0], re.S)]
                shown = [e for e, n in zip(expected, (1, 2, 3, 2, 1, 2, 3, 1, 2)) if n <= depth]
                self.assertEqual([re.sub(r"\d+$", "", e) for e in entries if e], shown)
                self.assertIn(f'TOC \\h \\o &quot;1-{depth}&quot;', xml.replace('"', "&quot;"))
                headings = [x for x, _ in self.paragraphs(out) if 'w:val="Heading' in x]
                self.assertEqual([re.search(r'<w:ilvl w:val="(\d)"/>', x).group(1) for x in headings], list("012101201"))
                self.assertEqual(len({re.search(r'<w:numId w:val="(\d+)"/>', x).group(1) for x in headings}), 1)
        # The numbers that the word processor draws itself are the same.
        subprocess.run([sys.executable, str(SCRIPTS / "office/soffice.py"), "--headless", "--convert-to", "pdf",
                        "--outdir", str(self.dir), str(out)], check=True, capture_output=True, timeout=120)
        printed = subprocess.run(["pdftotext", "-f", "2", "-layout", str(self.dir / "out.pdf"), "-"],
                                 capture_output=True, text=True, check=True).stdout
        self.assertEqual([" ".join(x.split()) for x in printed.splitlines() if re.match(r"\s*\d(\.\d)*\s+\w", x)], expected)
        # A skipped level has no number that the cache and the word processor would agree on.
        for skipped, message in (('h1("Un"), h3("Direct"), h2("Deux"),', 'h3 "Direct" needs an h2'),
                                 ('h2("Avant"), h1("Un"),', 'h2 "Avant" needs an h1'),
                                 ('h1("Un"), h2("Deux"), h1("Trois"), h3("Saut"),', 'h3 "Saut" needs an h2')):
            self.assertIn(message, self.starter(skipped, {"numberedHeadings": True}, code=1))

    @needs("node:docx", "$soffice", "$pdfinfo")
    def test_starter_cross_references(self):
        png(self.dir / "a.png", 40, 10)
        refs = "Voir {ref:part}, {ref:detail}, {ref:fig}, {ref:tab}."
        content = f"""
  h1("Début"), p({json.dumps(refs)}),
  h1("Partie", "part"), h2("Détail : suite", "detail"),
  ...figure("a.png", "Une **image** `a` de {{ref:part}}, 2**3", "Image x**2 de {{ref:part}}", 1, "fig"),
  caption("table", "Un tableau", "tab"),
  ...table({{ header: ["A"], widths: [1], rows: [[{json.dumps(refs)}]] }}),
  p({json.dumps(refs)}),
"""
        for numbered, words in ((True, ("section\xa02", "section\xa02.1")), (False, ("Partie", "Détail\xa0: suite"))):
            with self.subTest(numbered=numbered):
                out = self.starter(content, {"numberedHeadings": numbered})
                expected = f"Voir {words[0]}, {words[1]}, figure\xa01, tableau\xa01."
                found = [x for x, t in self.paragraphs(out) if t == expected]
                self.assertEqual(len(found), 3, [t for _, t in self.paragraphs(out)])
                xml = self.part(out, "word/document.xml")
                picture = re.search(r"<wp:docPr [^>]*>", xml).group(0)
                for name, text in (("name", f"Une image a de {words[0]}, 2**3"), ("title", f"Une image a de {words[0]}, 2**3"),
                                   ("descr", f"Image x**2 de {words[0]}")):
                    self.assertEqual(re.search(rf' {name}="([^"]*)"', picture).group(1), text)
                targets = []               # the bookmark of each target, in the order of the references
                for start in ("Partie", "Détail", "Figure ", "Tableau "):
                    [name] = [n for x, t in self.paragraphs(out) if t.startswith(start)
                              for n in re.findall(r'<w:bookmarkStart w:name="([^"]+)"', x)]
                    targets.append(name)
                self.assertEqual(len(set(targets)), 4)
                bookmarks = re.findall(r'<w:bookmarkStart w:name="([^"]+)" w:id="(\d+)"', xml)
                self.assertEqual(len(bookmarks), len({i for _, i in bookmarks}))
                for paragraph in found:
                    anchors = re.findall(r'<w:hyperlink [^>]*w:anchor="([^"]+)"', paragraph)
                    self.assertEqual(anchors, targets)

    @needs("node:docx")
    def test_starter_unknown_and_duplicate_keys(self):
        for content, message in (('h1("A"), p("Voir {ref:absent}."),', 'unknown reference key: "absent"'),
                                 ('h1("A", "twice"), caption("table", "B", "twice"),', 'duplicate reference key: "twice"')):
            self.assertIn(message, self.starter(content, code=1))

    def pdf_pages(self, document):
        """The text of each page of the PDF that LibreOffice makes of the document."""
        subprocess.run([sys.executable, str(SCRIPTS / "office/soffice.py"), "--headless", "--convert-to", "pdf",
                        "--outdir", str(self.dir), str(document)], check=True, capture_output=True, timeout=120)
        text = subprocess.run(["pdftotext", "-layout", str(document.with_suffix(".pdf")), "-"],
                              capture_output=True, text=True, encoding="utf-8", check=True).stdout
        return text.split("\f")[:-1]

    def styled(self, document, style):
        """(xml, text) of the paragraphs of one style."""
        return [(x, html.unescape(t)) for x, t in self.paragraphs(document) if f'<w:pStyle w:val="{style}"/>' in x]

    SOURCE = ["/* start */", "int main(void) {", "\tif (a ? b : c) x = **p; // `q` {ref:none} 10 000 Hz", "",
              "", "\t\treturn 0;  /* two  spaces */", "}", "/* end */", "int other;"]

    @needs("node:docx", "$soffice", "$pdfinfo")
    def test_starter_code_blocks(self):
        (self.dir / "a.c").write_bytes("\r\n".join(self.SOURCE).encode())
        content = """
  h1("Code"),
  ...codeFile("a.c", { from: "int main", to: "/* end" }),
  p("Entre."),
  ...code("x = `1`; y = **2** : 3 ;\\n\\tz\\n\\n"),
  p("Long."),
  ...code("short\\n" + "y".repeat(100)),
  ...code(Array(31).fill("long block").join("\\n")),
"""
        out = self.starter(content)
        blocks = self.styled(out, "Code")
        texts = [t for _, t in blocks]
        expected = [line.replace("\t", "    ") for line in self.SOURCE[1:7]]
        self.assertEqual(texts[:6], expected)
        self.assertEqual(texts[6:8], ["x = `1`; y = **2** : 3 ;", "    z"])
        self.assertEqual(texts[8:10], ["short", "y" * 100])
        kept = ['<w:keepNext/>' in x for x, _ in blocks]
        self.assertEqual(kept[:6], [True] * 5 + [False])     # up to 30 lines: kept together
        self.assertFalse(any(kept[10:]))                     # 31 lines: may be cut
        self.assertNotIn("<w:hyperlink", "".join(x for x, _ in blocks))
        self.assertIn("code, line 2: too long for the text width (100 characters, 88 fit)", self.stderr)
        self.assertEqual(self.stderr.count("too long"), 1, self.stderr)
        styles = self.part(out, "word/styles.xml")
        style = re.search(r'<w:style [^>]*w:styleId="Code".*?</w:style>', styles, re.S).group(0)
        self.assertIn('w:ascii="Courier New"', style)
        self.assertIn("<w:shd ", style)

    @needs("node:docx")
    def test_starter_code_markers(self):
        (self.dir / "a.c").write_text("one\ntwo\ntwo\nthree\n", encoding="utf-8")
        for options, message in (('{ from: "absent" }', 'marker "absent" not found'),
                                 ('{ from: "one", to: "absent" }', 'marker "absent" not found'),
                                 ('{ from: "three", to: "one" }', 'marker "one" not found'),
                                 ('{ from: "two" }', 'marker "two" is on 2 lines'),
                                 ('{ to: "two" }', 'marker "two" is on 2 lines')):
            with self.subTest(options):
                self.assertIn(message, self.starter(f'...codeFile("a.c", {options}),', code=1))

    @needs("node:docx", "$soffice", "$pdfinfo")
    def test_starter_notes_and_warnings(self):
        content = 'h1("A"), note("Une `note` **ici**."), warning(["Attention à ", bold("ceci")]),'
        for labels, language, expected in (
                (None, "fr-FR", ["Note\xa0: Une note ici.", "Attention\xa0: Attention à ceci"]),
                ({"note": "Note", "warning": "Warning", "colon": ": "}, "en-US",
                 ["Note: Une note ici.", "Warning: Attention à ceci"])):
            with self.subTest(language):
                settings = {"language": language}
                if labels:
                    settings["labels"] = {"toc": "Contents", "figure": "Figure", "table": "Table", "page": "Page",
                                          "of": "of", "section": "section", **labels}
                out = self.starter(content, settings)
                found = self.styled(out, "Note")
                self.assertEqual([t for _, t in found], expected)
                colors = [re.search(r'<w:pBdr><w:left [^>]*w:color="(\w+)"', x).group(1) for x, _ in found]
                self.assertEqual(colors, ["1F4E79", "B5401D"])

    def sections(self, document):
        """(orientation, width of the text area, title page, xml) of each section."""
        body = self.part(document, "word/document.xml").split("<w:body>")[1]
        found = []
        parts = re.split(r"(<w:sectPr.*?</w:sectPr>)", body, flags=re.S)
        for xml, section in zip(parts[::2], parts[1::2]):
            size = re.search(r'<w:pgSz w:w="(\d+)" w:h="(\d+)" w:orient="(\w+)"', section)
            margins = sum(int(re.search(rf'<w:pgMar [^>]*w:{side}="(\d+)"', section)[1]) for side in ("left", "right"))
            self.assertEqual(size[3] == "landscape", int(size[1]) > int(size[2]))
            found.append((size[3], int(size[1]) - margins, "<w:titlePg/>" in section, xml))
        return found

    WIDE = """landscape(() => [
    h2("Large"), caption("table", "Large"),
    ...table({ header: ["A", "B"], widths: [1, 1], rows: [["a", "b"]] }),
    ...figure("a.png", "Image large", "Image"),
  ])"""

    @needs("node:docx", "$soffice", "$pdfinfo", "$pdftotext")
    def test_starter_landscape(self):
        png(self.dir / "a.png", 2000, 100)
        cases = {
            "middle": (f'h1("Un"), p("Avant."), pageBreak(), {self.WIDE}, pageBreak(), h1("Deux"), '
                       '...table({ header: ["A"], widths: [1], rows: [["a"]] }),',
                       ["portrait", "landscape", "portrait"]),
            "first": (f'{self.WIDE}, pageBreak(), h1("Deux"), p("Après."),', ["landscape", "portrait"]),
            "last": (f'h1("Un"), p("Avant."), pageBreak(), {self.WIDE},', ["portrait", "landscape"]),
        }
        for name, (content, orientations) in cases.items():
            with self.subTest(name):
                out = self.starter(content)
                sections = self.sections(out)
                self.assertEqual([s[0] for s in sections], orientations)
                self.assertEqual([s[2] for s in sections], [True] + [False] * (len(sections) - 1))
                for orientation, width, _, xml in sections:
                    self.assertEqual(width, 14002 if orientation == "landscape" else 9070)
                    for grid in re.findall(r"<w:tblGrid>.*?</w:tblGrid>", xml, re.S):
                        self.assertEqual(sum(map(int, re.findall(r'w:w="(\d+)"', grid))), width)
                wide = next(s[3] for s in sections if s[0] == "landscape")
                cx = int(re.search(r'<wp:extent cx="(\d+)"', wide)[1])
                self.assertAlmostEqual(cx, 14002 * 635, delta=9525)    # within a pixel of the landscape width
                self.assertNotIn('<w:br w:type="page"/>', self.part(out, "word/document.xml"))
                pages = self.pdf_pages(out)          # a page break next to a section adds no page
                self.assertEqual(len(pages), len(orientations), pages)

    @needs("node:docx")
    def test_starter_landscape_cannot_be_nested(self):
        self.assertIn("inside landscape()", self.starter("landscape(() => [landscape(() => [p('x')])]),", code=1))

    @needs("node:docx", "$soffice", "$pdfinfo")
    def test_starter_group_rows_and_narrow_headers(self):
        content = """
  ...table({ header: ["N°", "Fréquence maximale", "`x`"], widths: [10, 80, 10], rows: [
    { group: "Groupe `a` : **un**" }, ["1", "2", "3"], { group: "Deux" }, ["4", "5", "6"]] }),
"""
        out = self.starter(content)
        self.assertNotIn("Warning", self.stderr)
        rows = re.findall(r"<w:tr>.*?</w:tr>|<w:tr .*?</w:tr>", self.part(out, "word/document.xml"), re.S)
        groups = [r for r in rows if "gridSpan" in r]
        self.assertEqual([self.text_of(r) for r in groups], ["Groupe a\xa0: un", "Deux"])
        for row in groups:
            self.assertIn('<w:gridSpan w:val="3"/>', row)
            self.assertEqual(row.count("<w:tc>"), 1)
            self.assertIn("<w:keepNext/>", row)
        self.starter('...table({ header: ["Réinitialisation", "Rôle"], widths: [1, 9], rows: [["a", "b"]] }),')
        self.assertIn('header word "Réinitialisation" is probably wider than its column', self.stderr)
        self.assertEqual(self.stderr.count("Warning:"), 1, self.stderr)
        # Code is in Courier New, wider than the text font.
        self.starter('...table({ header: ["Port", "`tlast`"], widths: [9.2, 0.8], rows: [["a", "b"]] }),')
        self.assertIn('header word "tlast" is probably wider than its column', self.stderr)

    @needs("node:docx", "$soffice", "$pdfinfo", "$pdftotext")
    def test_starter_tables_and_page_ends(self):
        table = """
  ...Array.from({ length: FILLER }, (_, i) => p(`Ligne ${i}.`)),
  caption("table", "Essai"),
  ...table({ header: ["Repère", "Valeur"], widths: [1, 1], rows: [
    { group: "Groupe" }, ...Array.from({ length: ROWS - 1 }, (_, i) => [`rang${i}`, "v"])] }),
"""
        build = lambda filler, rows: self.pdf_pages(self.starter(
            table.replace("FILLER", str(filler)).replace("ROWS", str(rows))))
        pages = build(29, 9)                     # the table does not fit under the text: all of it moves
        self.assertEqual(len(pages), 2)
        self.assertNotRegex(pages[0], "Tableau|Repère|Groupe|rang")
        for expected in ("Tableau 1", "Repère", "Groupe", "rang0", "rang7"):
            self.assertIn(expected, pages[1].replace("\xa0", " "))
        pages = build(29, 30)                    # a long table is cut, under a repeated header
        self.assertEqual(len(pages), 2)
        self.assertIn("rang0", pages[0])
        self.assertIn("rang28", pages[1])
        self.assertEqual([page.count("Repère") for page in pages], [1, 1])

    @needs("node:docx", "$soffice", "$pdfinfo", "$pdftotext")
    def test_starter_small_manual(self):
        png(self.dir / "a.png", 1200, 500)
        (self.dir / "a.c").write_text("#define A 1\n\nvoid go(void) {\n\twrite(A); /* ok */\n}\n// stop\n", encoding="utf-8")
        content = """
  ...cover("Manuel d'essai", "22 décembre 2026"),
  toc(), pageBreak(),
  h1("Vue d'ensemble", "vue"),
  p("Lire {ref:regs}, {ref:fig}, {ref:tab} et `CTRL` : **obligatoire**."),
  note("Le reset est à 0, voir {ref:detail}."),
  warning("Ne pas écrire `CTRL` pendant une trame."),
  ...bullets(["Un point", "Un autre"]), ...numbered(["Étape", "Suite"]),
  h2("Détail", "detail"), h3("Code", "code"),
  ...codeFile("a.c", { from: "void go", to: "// stop" }),
  ...code("set_max_delay 4.0"),
  ...figure("a.png", "Blocs", "Schéma de blocs", 1, "fig"),
  caption("table", "Essais", "tab"),
  ...table({ header: ["N°", "Action"], widths: [1, 6], rows: [
    { group: "Reset" }, ["1", "Lire `ID`"], { group: "Trame" }, ["2", "Attendre 5 ms"]] }),
  leader("Total", "2 essais"),
  landscape(() => [
    h1("Registres", "regs"),
    caption("table", "Champs"),
    ...table({ header: ["Bits", "Champ", "Rôle"], widths: [1, 2, 9], rows: [["0", "`EN`", "Marche."]] }),
  ]),
  h1("Dépannage"),
  p(["Voir {ref:vue} et {ref:code}.", footnote(1)]),
"""
        out = self.starter(content, {"numberedHeadings": True}, {"1": "Source : essai."})
        self.assertNotIn("Warning", self.stderr)
        self.assertEqual([s[0] for s in self.sections(out)], ["portrait", "landscape", "portrait"])
        toc = self.part(out, "word/document.xml").split("</w:sdt>")[0]
        entries = [(self.text_of(x), re.search(r"<w:tab/><w:t[^>]*>(\d+)<", x)) for x in
                   re.findall(r"<w:p[ >].*?</w:p>", toc, re.S)]
        entries = [(html.unescape(text[:-len(page[1])]), int(page[1])) for text, page in entries if page]
        self.assertEqual([t for t, _ in entries],
                         ["1 Vue d'ensemble", "1.1 Détail", "1.1.1 Code", "2 Registres", "3 Dépannage"])
        pages = [" ".join(page.replace("\xa0", " ").split()) for page in self.pdf_pages(out)]
        for title, page in entries:
            first = next(n for n, body in enumerate(pages, 1) if n > 1 and title in body)
            self.assertEqual(page, first, (title, pages))


@needs("pptx", "defusedxml", "lxml", "PIL")
class PowerPoint(Case):
    def deck(self, bad=False):
        from pptx import Presentation
        from pptx.util import Inches

        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = "Les délais baissent"
        slide.placeholders[1].text = "\n".join(["Un point assez long pour tenir sur deux lignes de la diapositive"] * (20 if bad else 3))
        if bad:
            slide.shapes.add_textbox(Inches(8), Inches(1), Inches(5), Inches(1)).text_frame.text = "Dehors"
        path = self.dir / ("bad.pptx" if bad else "good.pptx")
        deck.save(path)
        return path

    def test_text_duplicate_clean_validate(self):
        deck, out = self.deck(), self.dir / "out.pptx"
        self.assertIn("Les délais baissent", self.script("slide_text.py", deck))
        self.script("add_slide.py", deck, "slide1.xml", "-o", out)
        self.assertEqual(self.script("slide_text.py", out).count("Les délais baissent"), 2)
        self.script("office/validate.py", out, "--original", deck)

        folder = self.dir / "unpacked"
        with zipfile.ZipFile(out) as z:
            z.extractall(folder)
        presentation = folder / "ppt" / "presentation.xml"
        xml = presentation.read_text(encoding="utf-8")
        ids = re.findall(r"<p:sldId [^>]*/>", xml)
        presentation.write_text(xml.replace(ids[-1], ""), encoding="utf-8")
        self.script("clean.py", folder)
        self.assertEqual(len(list((folder / "ppt" / "slides").glob("*.xml"))), 1)

    def test_layout(self):
        self.script("check_layout.py", self.deck())
        report = self.script("check_layout.py", self.deck(bad=True), code=1)
        self.assertIn("probably overflows", report)
        self.assertIn("right edge", report)

    @needs("$soffice", "$pdftoppm")
    def test_replace_text_and_compare(self):
        deck, out = self.deck(), self.dir / "out.pptx"
        split = self.rewrite(deck, self.dir / "split.pptx", {"ppt/slides/slide1.xml": lambda xml: xml.replace(
            "<a:r><a:t>Les délais baissent</a:t></a:r>",
            '<a:r><a:rPr lang="fr-FR"/><a:t>Les dé</a:t></a:r><a:r><a:rPr lang="fr-FR" dirty="0"/><a:t>lais baissent</a:t></a:r>')})
        self.assertIn("Les dé</a:t>", self.part(split, "ppt/slides/slide1.xml"))
        self.script("replace_text.py", split, "Les délais baissent", "Les coûts baissent", "-o", out)
        self.assertIn("Les coûts baissent", self.script("slide_text.py", out))
        report = self.script("compare_layout.py", split, out)
        self.assertRegex(report, r"Everything else in the file:\s+- no change")
        self.script("replace_text.py", split, "Les délais baissent", "Les délais baissent " * 12, "-o", out)
        self.assertIn("probably overflows", self.script("compare_layout.py", split, out, code=1))

    def test_recipe_for_the_figures_of_a_chart(self):
        from pptx import Presentation
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.util import Inches

        deck = Presentation(self.deck())
        data = CategoryChartData()
        data.categories = ["T1", "T2", "T3"]
        data.add_series("Lille", (43, 41, 38))
        data.add_series("Lyon", (40, 40, 39))
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_chart(XL_CHART_TYPE.LINE, Inches(1), Inches(1), Inches(6), Inches(4), data)
        deck.save(self.dir / "deck.pptx")
        guide = (SKILL / "references" / "pptx.md").read_text(encoding="utf-8")
        recipe = next(b for b in re.findall(r"```python\n(.*?)```", guide, re.S) if "replace_data" in b)
        exec(recipe.replace('"deck.pptx"', repr(str(self.dir / "deck.pptx"))).replace('"out.pptx"', repr(str(self.dir / "out.pptx"))), {})
        chart = Presentation(self.dir / "out.pptx").slides[1].shapes[0].chart
        self.assertEqual([list(x.values) for x in chart.plots[0].series], [[43, 41, 37], [40, 40, 37]])
        self.script("office/validate.py", self.dir / "out.pptx", "--original", self.dir / "deck.pptx")

    def test_element_out_of_place(self):
        deck = self.deck()
        bad = self.rewrite(deck, self.dir / "moved.pptx", {"ppt/slides/slide1.xml": lambda xml: xml.replace(
            "</a:r>", '</a:r><a:pPr marL="0"/>', 1)})
        self.assertIn("slides/slide1.xml: Element 'pPr'", self.script("office/validate.py", bad, code=1))
        self.script("office/validate.py", bad, "--original", bad)

    @needs("node:pptxgenjs")
    def test_table_over_several_slides(self):
        (self.dir / "deck.js").write_text("""
const P = require("pptxgenjs");
const { applyTheme } = require(process.argv[2]);
const colors = Object.fromEntries("dk1 lt1 dk2 lt2 accent1 accent2 accent3 accent4 accent5 accent6 hlink folHlink"
  .split(" ").map((k) => [k, "1F4E79"]));
(async () => {
  const p = new P();
  p.layout = "LAYOUT_WIDE";
  const rows = Array.from({ length: 40 }, (_, i) => ["Site numéro " + i, String(i)]);
  p.addSlide().addTable(rows, { x: 0.6, y: 1, w: 12, autoPage: true, fontSize: 14 });
  await p.writeFile({ fileName: "raw.pptx" });
  await applyTheme("raw.pptx", { name: "Essai", colors }, "deck.pptx");
})();
""", encoding="utf-8")
        subprocess.run(["node", "deck.js", str(SCRIPTS / "apply_theme.js")], cwd=self.dir, check=True, timeout=60)
        self.assertIn("out of place", self.script("office/validate.py", self.dir / "raw.pptx", code=1))
        self.script("office/validate.py", self.dir / "deck.pptx")
        text = self.script("slide_text.py", self.dir / "deck.pptx")
        self.assertIn("Site numéro 0", text)
        self.assertIn("Site numéro 39", text)


@needs("openpyxl")
class Excel(Case):
    def book(self, name, width=None, formula="=SUM(B2:B4)"):
        import datetime
        import openpyxl

        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(["Date", "Montant"])
        for day in (1, 2, 3):
            sheet.append([datetime.date(2026, 1, day), 1234567.5])
            sheet.cell(sheet.max_row, 2).number_format = "#,##0.00"
        sheet["B5"] = formula
        if width:
            for column in "AB":
                sheet.column_dimensions[column].width = width
        path = self.dir / name
        book.save(path)
        return path

    @needs("$soffice", "defusedxml", "lxml")
    def test_recalc(self):
        import openpyxl

        good, wrong = self.book("good.xlsx"), self.book("wrong.xlsx", formula="=B2/0")
        self.assertEqual(json.loads(self.script("recalc.py", good, 90))["status"], "success")
        self.assertEqual(openpyxl.load_workbook(good, data_only=True).active["B5"].value, 3703702.5)
        report = json.loads(self.script("recalc.py", wrong, 90))
        self.assertEqual((report["status"], report["total_errors"]), ("errors_found", 1))

    def test_layout(self):
        report = self.script("check_layout.py", self.book("narrow.xlsx"), code=1)
        self.assertIn("column A is too narrow", report)
        self.assertIn("column B is too narrow", report)
        self.script("check_layout.py", self.book("wide.xlsx", width=18, formula=3703702.5))

    def test_formula_without_a_value(self):
        self.assertIn("formulas without a value", self.script("check_layout.py", self.book("raw.xlsx", width=18), code=1))

    @needs("pandas")
    def test_french_csv_recipe(self):
        import pandas as pd

        path = self.dir / "export.csv"
        path.write_bytes("code;nom;montant;date\n00123;Élan;1 234,50;03/04/2026\n".encode("cp1252"))
        guide = (SKILL / "references" / "xlsx.md").read_text(encoding="utf-8")
        recipe = next(b for b in re.findall(r"```python\n(.*?)```", guide, re.S) if "read_csv" in b)
        scope = {"pd": pd}
        exec(recipe.replace("export.csv", str(path)), scope)
        row = scope["df"].iloc[0]
        self.assertEqual((row.code, row.nom, row.montant, row.date.month), ("00123", "Élan", 1234.5, 4))


@needs("pypdf", "reportlab")
class Pdf(Case):
    def form(self):
        from reportlab.pdfgen import canvas

        path = self.dir / "form.pdf"
        page = canvas.Canvas(str(path))
        page.drawString(50, 700, "Nom")
        page.acroForm.textfield(name="nom", x=150, y=690, width=200, height=20)
        page.save()
        return path

    def test_fill_a_form(self):
        from pypdf import PdfReader

        form, out = self.form(), self.dir / "out.pdf"
        self.assertIn("has fillable", self.script("check_fillable_fields.py", form))
        self.script("extract_form_field_info.py", form, self.dir / "info.json")
        fields = json.loads((self.dir / "info.json").read_text())
        self.assertEqual([f["field_id"] for f in fields], ["nom"])
        values = self.dir / "values.json"
        values.write_text(json.dumps([{"field_id": "nom", "description": "", "page": 1, "value": "Dupont"}]))
        self.script("fill_fillable_fields.py", form, values, out)
        self.assertEqual(PdfReader(out).get_fields()["nom"].value, "Dupont")

    @needs("$pdftotext", "$pdfimages", "PIL")
    def test_survey_and_quotes(self):
        from reportlab.pdfgen import canvas

        png(self.dir / "chart.png", 60, 40)
        path = self.dir / "report.pdf"
        page = canvas.Canvas(str(path))
        page.drawString(50, 700, "Le montant total est de 1 254 300,50 € hors")
        page.drawString(50, 685, "taxes, payable à quarante-cinq jours fin de mois.")
        page.showPage()
        page.drawString(50, 700, "Chiffre d'affaires par an et par région, en euros")
        page.drawImage(str(self.dir / "chart.png"), 50, 300, width=400, height=260)
        page.showPage()
        page.drawImage(str(self.dir / "chart.png"), 0, 0, width=590, height=800)
        page.save()
        report = self.script("pdf_pages.py", path)
        self.assertRegex(report, r"almost no text.*: 3\.")
        self.assertRegex(report, r"large image.*: 2\.")
        report = self.script("pdf_pages.py", path, "1 254 300,50 € hors taxes", "chiffre d\u2019affaires", "4 300,50", "455", code=1)
        self.assertIn('page 1: "1 254 300,50 € hors taxes"', report)
        self.assertIn('page 2: "chiffre', report)
        self.assertIn('NOT FOUND: "455"', report)

    @needs("pypdfium2", "PIL")
    def test_pages_to_images(self):
        from PIL import Image

        self.script("convert_pdf_to_images.py", self.form(), self.dir / "images")
        with Image.open(self.dir / "images" / "page_1.png") as image:
            self.assertEqual(max(image.size), 1000)


class Licenses(unittest.TestCase):
    def test_licenses_ship_with_the_skill(self):
        self.assertIn("Apache License", (SKILL / "LICENSE.txt").read_text(encoding="utf-8"))
        credits = (SKILL / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        for author in ("Anthropic", "Adobe", "Copyright (c) 2013 Steve Canny"):
            self.assertIn(author, credits)


if __name__ == "__main__":
    unittest.main()
