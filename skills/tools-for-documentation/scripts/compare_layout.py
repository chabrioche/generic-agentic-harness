"""Show what changed between two versions of a Word or PowerPoint file, and which pages moved.

Usage:
    python3 compare_layout.py before.docx after.docx [--images folder]

Three comparisons:
- the files: each part is identical, changed in its text only, or changed in another way, which is
  described: rows added, formatting of a paragraph. Pieces of text cut in another way (merge_runs.py) count as text only;
- the layout: what check_layout.py finds in the new version and not in the old one, such as a text that
  overflows its box;
- the pages, rendered by LibreOffice: their number, and those that look different, with the area that
  changed. --images writes these pages side by side, before and after, to look at them.

Exits 0 when only texts changed, with no new finding and the same number of pages, 1 otherwise, 2 on an
error.
A changed page is normal where a text was changed: look for a change elsewhere.
"""

import argparse
import re
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from lxml import etree

from check_layout import findings
from office.soffice import run_soffice
from replace_text import SPACE, W, characters, formatting, parse, text_namespace

DPI = 72
VISIBLE = 40  # difference of a color channel, out of 255
SHOWN = 20


def short(text, limit=70):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def pair(old, new):
    """The part that differs, with a few words around it."""
    start = next((i for i, (x, y) in enumerate(zip(old, new)) if x != y), min(len(old), len(new)))
    start = 0 if start < 30 else old.rfind(" ", 0, start - 15) + 1
    lead = "…" if start else ""
    return f'"{lead}{short(old[start:])}" -> "{lead}{short(new[start:])}"'


def content(data, ns):
    """(texts of the paragraphs, the tree without its texts) of a part."""
    root = parse(data)
    texts = ["".join(c for c, _, _ in characters(p, ns)) for p in root.iter(ns + "p")]
    for run in list(root.iter(ns + "r")):
        texts_only = [c for c in run if etree.QName(c).localname != "rPr"]
        if not texts_only:  # an empty piece shows nothing
            run.getparent().remove(run)
            continue
        for name in [n for n in run.attrib if "rsid" in n]:
            del run.attrib[name]
        for text in run.iter(ns + "t"):
            text.text = ""
            text.attrib.pop(SPACE, None)
        previous = run.getprevious()
        # Two neighbours with the same formatting that hold only text are one piece for the reader.
        if (previous is not None and previous.tag == run.tag and texts_only
                and all(c.tag == ns + "t" for c in texts_only)
                and all(c.tag == ns + "t" for c in previous if etree.QName(c).localname != "rPr")
                and any(c.tag == ns + "t" for c in previous)
                and formatting(texts_only[0]) == formatting(next(c for c in previous if c.tag == ns + "t"))):
            run.getparent().remove(run)
        else:
            for extra in texts_only[1:]:
                if extra.tag == ns + "t" and extra.getprevious().tag == ns + "t":
                    run.remove(extra)
    return texts, root


BLOCKS = {"tbl": "tables", "tr": "table rows", "tc": "table cells", "drawing": "images or shapes", "pic": "pictures",
          "sp": "shapes", "graphicFrame": "tables or charts", "sectPr": "sections"}


def label(element):
    """An element and its attributes, as short as possible."""
    name = etree.QName(element).localname
    attributes = " ".join(f'{etree.QName(k).localname}="{short(v, 30)}"' for k, v in sorted(element.attrib.items()))
    return f"{name} {attributes}".strip()


def gap(old, new):
    """The elements that one tree has and not the other."""
    old, new = (Counter(label(e) for e in tree.iter(etree.Element)) for tree in (old, new))
    words = [f"{sign} {name}" for sign, extra in (("-", old - new), ("+", new - old)) for name in extra]
    # A block of properties says nothing beside the properties themselves.
    words = [w for w in words if w[2:] not in ("rPr", "pPr")] or words
    return ", ".join(words[:6]) + (f" and {len(words) - 6} more" if len(words) > 6 else "") if words else "order changed"


def structure_changes(name, ns, old_texts, old, new_texts, new):
    """What changed in a part apart from its texts, as lines."""
    canonical = lambda element: etree.tostring(element, method="c14n", with_tail=False)
    if canonical(old) == canonical(new):
        return []
    lines = []
    count = lambda tree: Counter(etree.QName(e).localname for e in tree.iter(etree.Element))
    before, after = count(old), count(new)
    before["p"], after["p"] = len(old_texts), len(new_texts)
    for tag, title in {"p": "paragraphs", **BLOCKS}.items():
        if before[tag] != after[tag]:
            lines.append(f"{name}: {title}: {before[tag]} -> {after[tag]}")
    values = lambda tree: [e.text for e in tree.iter("{*}v")]
    if "/charts/" in name and values(old) != values(new):
        lines.append(f"{name}: values of the chart changed")

    # Paragraphs with the same text, or that took the place of one another, but not the same formatting.
    old_paragraphs, new_paragraphs = list(old.iter(ns + "p")), list(new.iter(ns + "p"))
    for kind, i, j, k, m in SequenceMatcher(None, old_texts, new_texts, autojunk=False).get_opcodes():
        if j - i == m - k:
            for x, y, text in zip(old_paragraphs[i:j], new_paragraphs[k:m], new_texts[k:m]):
                if canonical(x) != canonical(y):
                    lines.append(f'{name}: formatting of "{short(text, 40)}": {gap(x, y)}')

    # Around the paragraphs: margins, widths, positions. A row added like the others brings nothing new here.
    around = lambda tree: {label(e) for e in tree.iter(etree.Element)
                           if e.tag != ns + "p" and next(e.iterancestors(ns + "p"), None) is None}
    before, after = around(old), around(new)
    lines += [f"{name}: - {x}" for x in sorted(before - after)] + [f"{name}: + {x}" for x in sorted(after - before)]
    return lines or [f"{name}: {gap(old, new)}"]


def compare_files(before, after):
    """(changes of text, changes of structure) as lines."""
    with zipfile.ZipFile(before) as a, zipfile.ZipFile(after) as b:
        old = {n: a.read(n) for n in a.namelist() if not n.endswith("/")}
        new = {n: b.read(n) for n in b.namelist() if not n.endswith("/")}
    texts, structure = [], []
    structure += [f"{name}: removed" for name in sorted(old.keys() - new.keys())]
    structure += [f"{name}: added" for name in sorted(new.keys() - old.keys())]
    for name in sorted(old.keys() & new.keys()):
        if old[name] == new[name]:
            continue
        ns = text_namespace(name)
        if ns is None:
            same = name.endswith((".xml", ".rels")) and (
                etree.tostring(parse(old[name]), method="c14n") == etree.tostring(parse(new[name]), method="c14n"))
            if not same:
                structure.append(f"{name}: changed")
            continue
        (old_texts, old_tree), (new_texts, new_tree) = content(old[name], ns), content(new[name], ns)
        for kind, i, j, k, m in SequenceMatcher(None, old_texts, new_texts, autojunk=False).get_opcodes():
            if kind == "replace" and j - i == m - k:
                texts += [f"{name}: {pair(x, y)}" for x, y in zip(old_texts[i:j], new_texts[k:m])]
            elif kind != "equal":
                texts += [f'{name}: paragraph removed: "{short(x)}"' for x in old_texts[i:j] if x.strip()]
                texts += [f'{name}: paragraph added: "{short(y)}"' for y in new_texts[k:m] if y.strip()]
        structure += structure_changes(name, ns, old_texts, old_tree, new_texts, new_tree)
    return texts, structure


def render(source, folder):
    """The pages of a file as images."""
    folder.mkdir()
    copy = folder / ("file" + Path(source).suffix)
    copy.write_bytes(Path(source).read_bytes())
    run_soffice(["--headless", "--convert-to", "pdf", "--outdir", str(folder), str(copy)],
                capture_output=True, timeout=180, check=False)
    if not (folder / "file.pdf").exists():
        raise RuntimeError(f"LibreOffice could not render {source}")
    subprocess.run(["pdftoppm", "-r", str(DPI), str(folder / "file.pdf"), str(folder / "page")], check=True, timeout=180)
    return sorted(folder.glob("page*"), key=lambda p: int(re.search(r"(\d+)\.\w+$", p.name).group(1)))


def compare_pages(before, after, images):
    """(lines of the report, whether the number of pages is the same)"""
    from PIL import Image, ImageChops

    lines = []
    with tempfile.TemporaryDirectory(prefix="compare_") as temp:
        with ThreadPoolExecutor(2) as pool:
            old, new = pool.map(render, (before, after), (Path(temp) / "before", Path(temp) / "after"))
        if len(old) != len(new):
            lines.append(f"number of pages: {len(old)} -> {len(new)}")
        for number, (a, b) in enumerate(zip(old, new), 1):
            with Image.open(a) as x, Image.open(b) as y:
                if x.size != y.size:
                    lines.append(f"page {number}: another size")
                    continue
                box = ImageChops.difference(x, y).point(lambda v: 255 if v > VISIBLE else 0).getbbox()  # any channel
                if not box:
                    continue
                top, bottom = (round(100 * v / x.height) for v in (box[1], box[3]))
                lines.append(f"page {number}: looks different between {top}% and {bottom}% of its height")
                if images:
                    images.mkdir(parents=True, exist_ok=True)
                    both = Image.new("RGB", (x.width * 2 + 12, x.height))
                    both.paste(x, (0, 0))
                    both.paste(y, (x.width + 12, 0))
                    both.save(images / f"compare-{number}.png")
        if not lines:
            lines.append(f"no visible difference in the {len(old)} page(s)")
        return lines, len(old) == len(new)


def show(title, lines):
    print(f"{title}:")
    print("\n".join(f"  - {line}" for line in lines[:SHOWN]))
    if len(lines) > SHOWN:
        print(f"  … and {len(lines) - SHOWN} more")


def main():
    parser = argparse.ArgumentParser(description="Compare the content and the pages of two versions of a file.")
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--images", type=Path, help="folder for the changed pages, side by side")
    args = parser.parse_args()
    try:
        texts, structure = compare_files(args.before, args.after)
        show("Texts", texts or ["no change"])
        show("Everything else in the file", structure or ["no change"])
        layout, known = findings(Path(args.after)), findings(Path(args.before))
        for finding in known:
            if finding in layout:
                layout.remove(finding)
        show("New layout findings", layout or ["none"])
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, etree.XMLSyntaxError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(2)
    try:
        pages, same_number = compare_pages(args.before, args.after, args.images)
    except (OSError, RuntimeError, ImportError, subprocess.SubprocessError) as error:
        print(f"Pages not compared: {error}", file=sys.stderr)
        sys.exit(2)
    show("Pages (LibreOffice render)", pages)
    sys.exit(0 if same_number and not structure and not layout else 1)


if __name__ == "__main__":
    main()
