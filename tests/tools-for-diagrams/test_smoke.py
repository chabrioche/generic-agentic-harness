"""Smoke tests for skills/tools-for-diagrams: checkers, imports, examples, exports.

    python3 -m unittest discover -s tests/tools-for-diagrams -v

No network. The files are created on the fly. An export test is skipped when no browser is
installed: read the skipped tests before calling a run complete.
"""

import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "tools-for-diagrams"
SCRIPTS = SKILL / "scripts"
ASSETS = SKILL / "assets"
sys.path.insert(0, str(SCRIPTS))
import browser  # noqa: E402

BOX = '<rect x="{x}" y="{y}" width="160" height="64" rx="6" fill="#ffffff" stroke="#2d3142"/>'
NAME = '<text x="{x}" y="{y}" font-size="14" font-weight="600" fill="#2d3142" text-anchor="middle">{text}</text>'
ARROW = '<line x1="280" y1="232" x2="{end}" y2="232" stroke="#4f5d75" marker-end="url(#arrow)"/>'


def box(x, y, text):
    return BOX.format(x=x, y=y) + NAME.format(x=x + 80, y=y + 37, text=text)


GOOD = ARROW.format(end=400) + box(120, 200, "Web app") + box(400, 200, "Order API")


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def run_script(self, name, *args, env=None):
        done = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)],
                              capture_output=True, text=True, cwd=self.dir, timeout=180, env=env)
        return done.returncode, done.stdout + done.stderr

    def page(self, body, **changes):
        """The light template, filled in with one body."""
        text = (ASSETS / "template.html").read_text(encoding="utf-8")
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        for old, new in (("[diagram-slug]", "sample"), ("[Diagram title]", "Order flow"),
                         ("[Type] · [Project]", "Architecture · Shop"),
                         ("[One sentence describing what the diagram shows]",
                          "The web app calls the order API.")):
            text = text.replace(old, new)
        text = text.replace("</svg>", body + "</svg>")
        for old, new in changes.get("replace", ()):
            self.assertIn(old, text)
            text = text.replace(old, new)
        path = self.dir / "sample.html"
        path.write_text(text, encoding="utf-8")
        return path

    def extract(self, script, name, source):
        path = self.dir / name
        path.write_text(source, encoding="utf-8")
        code, output = self.run_script(script, path, "--json")
        self.assertEqual(code, 0, output)
        return json.loads(output)["diagrams"][0]


class Checkers(Case):
    def content(self, path):
        return self.run_script("self_check.py", "--offline", path)

    def geometry(self, path):
        return self.run_script("verify_geometry.py", path)

    def refused(self, check, body, message, **changes):
        code, output = check(self.page(body, **changes))
        self.assertNotEqual(code, 0, output)
        self.assertRegex(output, message)

    def test_clean_page_passes(self):
        path = self.page(GOOD)
        for check in (self.content, self.geometry):
            code, output = check(path)
            self.assertEqual(code, 0, output)

    def test_placeholder(self):
        self.refused(self.content, GOOD.replace("#2d3142", "{ink}", 1), "placeholder")

    def test_small_text(self):
        self.refused(self.content, GOOD.replace('font-size="14"', 'font-size="7"', 1), "7(\\.0)? ?px")

    def test_pale_text(self):
        pale = NAME.format(x=200, y=237, text="Web app")
        self.refused(self.content, GOOD.replace(pale, pale.replace("#2d3142", "#cccccc")), "contrast")

    def test_line_through_text(self):
        body = GOOD + '<text x="300" y="236" font-size="11" fill="#4f5d75">PLACE ORDER</text>'
        self.refused(self.content, body, "PLACE ORDER")

    def test_text_past_the_edge(self):
        body = GOOD + '<text x="900" y="400" font-size="14" fill="#2d3142">A very long closing remark</text>'
        self.refused(self.content, body, "past the right edge")

    def test_min_width(self):
        self.refused(self.content, GOOD, "min-width", replace=[("min-width: 960px", "min-width: 500px")])

    def test_boxes_touching(self):
        self.refused(self.geometry, GOOD + box(440, 268, "Stock API"), "4px apart")

    def test_aligned_rounded_boxes_touching(self):
        self.refused(self.geometry, box(400, 200, "Read") + box(400, 264, "Write"), "touch")

    def test_cells_sharing_a_full_edge_are_a_table(self):
        cells = (box(400, 200, "Read") + box(400, 264, "Write")).replace(' rx="6"', "")
        code, output = self.geometry(self.page(cells))
        self.assertEqual(code, 0, output)

    def test_boxes_overlapping(self):
        self.refused(self.geometry, GOOD + box(480, 232, "Stock API"), "Stock API")

    def test_arrow_ending_in_empty_space(self):
        self.refused(self.geometry, GOOD.replace('x2="400"', 'x2="340"'), "empty space|ends")

    def test_diagonal(self):
        body = GOOD.replace('x2="400" y2="232"', 'x2="400" y2="250"')
        self.refused(self.geometry, body, "(?i)diagonal|slant|orthogonal")

    def test_too_many_boxes_is_only_a_note(self):
        many = "".join(box(40 + 220 * (n % 4), 40 + 120 * (n // 4), f"Service {n}") for n in range(12))
        code, output = self.geometry(self.page(many))
        self.assertEqual(code, 0, output)
        self.assertIn("note:", output)


class Presets(Case):
    def table(self):
        """Preset name -> viewBox cell, from the size table of output-spec.md."""
        text = (SKILL / "references" / "output-spec.md").read_text(encoding="utf-8")
        section = text.split("## 2. Size")[1].split("###")[0]
        return dict(re.findall(r"^\| `([\w-]+)`[^|]*\| ([^|]+)\|", section, re.M))

    def test_skill_and_spec_name_the_same_presets(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        row = re.search(r"^\| \*\*Size\*\* \|([^|]+)\|", text, re.M).group(1)
        self.assertEqual(set(re.findall(r"`([\w-]+)`", row)), set(self.table()))

    def test_every_viewbox_is_on_the_grid(self):
        for name, cell in self.table().items():
            if name != "fit":
                with self.subTest(preset=name):
                    sizes = re.search(r"`0 0 (\d+) (\d+)`", cell).groups()
                    self.assertEqual([int(size) % 4 for size in sizes], [0, 0])

    def test_portrait_page_text_is_readable(self):
        width = int(re.search(r"0 0 (\d+)", self.table()["doc-a4-portrait"]).group(1))
        points = 16 / 2.54 * 72  # a 16cm text width
        self.assertGreaterEqual(11 * points / width, 6)

    def test_portrait_page_passes_the_checkers(self):
        view = ('viewBox="0 0 960 600"', 'viewBox="0 0 784 960"')
        path = self.page(GOOD, replace=[view, ("min-width: 960px", "min-width: 784px")])
        for script, options in (("self_check.py", ["--offline"]), ("verify_geometry.py", [])):
            code, output = self.run_script(script, *options, path)
            self.assertEqual(code, 0, output)
        code, output = self.run_script("self_check.py", "--offline", self.page(GOOD, replace=[view]))
        self.assertNotEqual(code, 0, output)
        self.assertIn("min-width", output)


class Examples(Case):
    def test_every_example_passes_both_checkers(self):
        examples = sorted(ASSETS.glob("example-*.html")) + [ASSETS / "logic-symbols.html"]
        self.assertGreater(len(examples), 26)
        for path in examples:
            for script, options in (("self_check.py", ["--offline"]), ("verify_geometry.py", [])):
                with self.subTest(example=path.name, script=script):
                    code, output = self.run_script(script, *options, path)
                    self.assertEqual(code, 0, output)

    def test_links_and_script_names_exist(self):
        for page in [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]:
            text = page.read_text(encoding="utf-8")
            prose = re.sub(r"`[^`\n]*`", "", re.sub(r"```.*?```", "", text, flags=re.S))
            for target in re.findall(r"\]\(([^)#\s]+)", prose):
                if "://" not in target:
                    self.assertTrue((page.parent / target).exists(), f"{page.name}: {target}")
            for script in re.findall(r"scripts/(\w+\.py)", text):
                self.assertTrue((SCRIPTS / script).exists(), f"{page.name}: {script}")

    def test_licences_ship_with_the_skill(self):
        for name in ("LICENSE.txt", "THIRD_PARTY_LICENSES.md"):
            self.assertTrue((SKILL / name).is_file(), name)

    def test_every_icon_has_a_known_license(self):
        text = (SKILL / "references" / "primitive-icons.md").read_text(encoding="utf-8")
        credits = (SKILL / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        known = {"Tabler Icons": "MIT", "Simple Icons": "CC0", "Devicon": "MIT", "log-z/logos": "MIT"}
        icons = re.split(r"^### ", text, flags=re.M)[1:]
        for icon in icons:
            name = icon.split("\n", 1)[0]
            source = re.search(r"^Source: (.+?) / `[^`]+` \((\w+)\)$", icon, re.M)
            self.assertIsNotNone(source, f"{name}: no source with a license")
            self.assertEqual(known.get(source[1]), source[2], name)
        for library in known:
            self.assertIn(f"## {library}\n", credits)
        gallery = (ASSETS / "icons.html").read_text(encoding="utf-8")
        self.assertEqual(gallery.count('class="cell"'), len(icons))


class Imports(Case):
    def plantuml(self, source):
        return self.extract("plantuml_extract.py", "in.puml", f"@startuml\n{source}\n@enduml\n")

    def pairs(self, diagram):
        return {(edge["source"], edge["target"]) for edge in diagram["edges"]}

    def labels(self, diagram):
        return {node["label"] for node in diagram["nodes"]}

    def test_plantuml_class_inheritance(self):
        got = self.plantuml("interface Drawable\nabstract class Shape\n"
                            "class Circle extends Shape implements Drawable {\n  r: int\n}")
        self.assertEqual(self.pairs(got), {("Circle", "Shape"), ("Circle", "Drawable")})

    def test_plantuml_component(self):
        got = self.plantuml('[Web UI] as ui\ndatabase "PostgreSQL" as db\nui --> [Core] : HTTPS\n[Core] ..> db : SQL')
        self.assertLessEqual({"Web UI", "PostgreSQL", "Core"}, self.labels(got))
        self.assertEqual({edge["label"] for edge in got["edges"]}, {"HTTPS", "SQL"})

    def test_plantuml_deployment(self):
        got = self.plantuml("node server {\n  artifact app.war\n}\ncloud Net\nNet --> app.war")
        self.assertLessEqual({"app.war", "Net", "server"}, self.labels(got))
        self.assertEqual(len(got["edges"]), 1)

    def test_plantuml_state(self):
        got = self.plantuml("[*] --> Idle\nIdle --> Run : start\nRun --> [*]")
        self.assertLessEqual({"Idle", "Run"}, self.labels(got))
        self.assertEqual(len(got["edges"]), 3)
        self.assertIn("start", {edge["label"] for edge in got["edges"]})

    def test_mermaid_entity_on_one_line(self):
        got = self.extract("mermaid_extract.py", "in.mmd",
                           "erDiagram\n  USER ||--o{ ORDER : places\n  ORDER { int id PK }\n")
        self.assertEqual(self.labels(got), {"USER", "ORDER"})
        self.assertIn("int id PK", json.dumps(got))


def has_browser():
    try:
        return browser.find_browser() is not None
    except browser.BrowserError:
        return False


class Exports(Case):
    def without_playwright(self, **more):
        """An environment where importing Playwright fails, whatever is installed."""
        block = self.dir / "block" / "playwright"
        block.mkdir(parents=True)
        (block / "__init__.py").write_text("raise ImportError('blocked by the test')\n")
        return {**os.environ, "PYTHONPATH": str(block.parent), **more}

    def test_svg(self):
        code, output = self.run_script("export_svg.py", self.page(GOOD))
        self.assertEqual(code, 0, output)
        self.assertIn("<svg", (self.dir / "sample.svg").read_text(encoding="utf-8"))

    @unittest.skipUnless(has_browser(), "missing: an installed Chrome, Chromium or Edge")
    def test_png_and_pdf_without_playwright(self):
        path, env = self.page(GOOD), self.without_playwright()
        code, output = self.run_script("export_png.py", path, self.dir / "out.png", 1, env=env)
        self.assertEqual(code, 0, output)
        self.assertEqual(struct.unpack(">II", (self.dir / "out.png").read_bytes()[16:24]), (960, 600))
        code, output = self.run_script("export_pdf.py", path, self.dir / "out.pdf", env=env)
        self.assertEqual(code, 0, output)
        self.assertTrue((self.dir / "out.pdf").read_bytes().startswith(b"%PDF"))

    def test_no_browser_says_so(self):
        found = [path for path in browser.KNOWN_PATHS if Path(path).is_file()]
        if found:
            self.skipTest(f"a browser is installed in a fixed folder: {found[0]}")
        env = self.without_playwright(PATH=str(self.dir))
        env.pop("CHROME_PATH", None)
        for script in ("export_png.py", "export_pdf.py"):
            code, output = self.run_script(script, self.page(GOOD), self.dir / "out", env=env)
            self.assertNotEqual(code, 0)
            self.assertIn("no browser to render with", output)
            self.assertNotIn("Traceback", output)


if __name__ == "__main__":
    unittest.main()
