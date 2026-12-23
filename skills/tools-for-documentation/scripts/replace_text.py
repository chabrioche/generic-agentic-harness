"""Replace text in a Word or PowerPoint file and leave everything else as it is.

Usage:
    python3 replace_text.py contract.docx "ninety days" "sixty days" -o out.docx
    python3 replace_text.py deck.pptx --map changes.json -o out.pptx

changes.json holds a list: [{"old": "ninety days", "new": "sixty days"}, {"old": "Acme", "new": "Umbra", "all": true}]

The words a reader sees are often cut into several pieces in the file. This script finds them across
the pieces, and rewrites only the words that differ: they take the formatting of the words they
replace, and the rest of the file keeps its styles, images, fields and positions.

- A text found several times is refused: give more of the sentence around it, or --all. The words that
  "old" and "new" share are not rewritten, so a longer context costs nothing.
- A text must be within one paragraph. Quotes, apostrophes and no-break spaces match their plain forms.
- All the replacements are searched in the original text: one never applies to the result of another.
- Looks in the body, headers, footers, notes and text boxes; in slides, their notes, SmartArt and the
  titles of charts. Not in slide layouts, chart data or comments.
- If one replacement cannot be made, nothing is written.

Exits 0 when everything was replaced, 1 when nothing was written.
"""

import argparse
import json
import re
import sys
import zipfile
from difflib import SequenceMatcher
from pathlib import Path

from lxml import etree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
SPACE = "{http://www.w3.org/XML/1998/namespace}space"

WORD_PART = re.compile(r"word/(?:document|header\d*|footer\d*|footnotes|endnotes)\.xml")
DRAWING_PART = re.compile(
    r"ppt/(?:slides|notesSlides)/[^/]+\.xml|(?:ppt|word)/(?:diagrams/(?:data|drawing)|charts/chart)\d*\.xml"
)
SMARTART_COPY = re.compile(r"(?:ppt|word)/diagrams/drawing\d*\.xml")

PLAIN = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2011": "-"})


class Refused(Exception):
    pass


def text_namespace(part):
    """The namespace of the paragraphs of a part, or None if the part holds no text to edit."""
    if WORD_PART.fullmatch(part):
        return W
    return A if DRAWING_PART.fullmatch(part) else None


def parse(data):
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True))


def characters(paragraph, ns):
    """(character, text element, index in it); the element is None for what cannot be edited."""
    found = []
    for item in paragraph.iter(ns + "t", W + "tab", W + "br", W + "cr", W + "noBreakHyphen", A + "br"):
        owner = next((a for a in item.iterancestors() if a.tag == ns + "p"), None)
        if owner is not paragraph:
            continue  # a text box inside the paragraph has its own paragraphs
        if item.tag == ns + "t":
            editable = item.getparent().tag != A + "fld"  # a slide number or a date
            found += [(c, item if editable else None, i) for i, c in enumerate(item.text or "")]
        elif item.getparent().tag in (W + "r", A + "p"):  # not the tab stops of the paragraph properties
            name = etree.QName(item).localname
            found.append(({"tab": "\t", "noBreakHyphen": "-"}.get(name, "\n"), None, 0))
    return found


def field_texts(root):
    """Text elements that Word computes: {element: True for a table of contents, else False}."""
    texts, stack = {}, []
    for item in root.iter(W + "fldChar", W + "instrText", W + "t"):
        if item.tag == W + "fldChar":
            kind = item.get(W + "fldCharType")
            if kind == "begin":
                stack.append(["", False])
            elif kind == "separate" and stack:
                stack[-1][1] = True
            elif kind == "end" and stack:
                stack.pop()
        elif item.tag == W + "instrText":
            if stack:
                stack[-1][0] += item.text or ""
        else:
            codes = [code for code, shown in stack if shown]
            codes += [a.get(W + "instr", "") for a in item.iterancestors(W + "fldSimple")]
            if codes:
                texts[item] = any(code.strip().upper().startswith("TOC") for code in codes)
    return texts


def differences(found, new):
    """(start, end, text) for each group of words to rewrite in found."""
    exact = found.translate(PLAIN) != new.translate(PLAIN)
    cut = lambda s: re.findall(r"\w+|\s+|.", s, re.S)
    before, after = cut(found), cut(new)
    key = (lambda words: [w.translate(PLAIN) for w in words]) if exact else (lambda words: words)
    groups = []  # [first and last word before, first and last word after]
    for kind, a, b, c, d in SequenceMatcher(None, key(before), key(after), autojunk=False).get_opcodes():
        if kind == "equal":
            continue
        if groups and not "".join(before[groups[-1][1]:a]).strip():  # only a space between two changes
            groups[-1][1], groups[-1][3] = b, d
        else:
            groups.append([a, b, c, d])
    at = lambda n: len("".join(before[:n]))
    return [(at(a), at(b), "".join(after[c:d])) for a, b, c, d in groups]


def rewrite(chars, start, end, text):
    """Replace chars[start:end] by text, in the text element of the first character replaced."""
    removed = chars[start:end]
    if any(element is None for _, element, _ in removed):
        raise Refused("the words to change include a tab, a line break or a computed field: change the words around it")
    if removed:
        _, target, index = removed[0]
    elif start and chars[start - 1][1] is not None:
        _, target, index = chars[start - 1]
        index += 1
    elif start < len(chars) and chars[start][1] is not None:
        _, target, index = chars[start]
    else:
        raise Refused("no text to take the formatting from")
    gone = {}
    for _, element, i in removed:
        gone.setdefault(element, []).append(i)
    for element, places in gone.items():
        element.text = element.text[: places[0]] + element.text[places[-1] + 1:]
    target.text = (target.text or "")[:index] + text + (target.text or "")[index:]
    for element in {target, *gone}:
        if element.tag == W + "t" and element.text != element.text.strip():
            element.set(SPACE, "preserve")


def formatting(element):
    """The run properties, without the marks that Word and PowerPoint leave when they check the text."""
    run = element.getparent()
    properties = next((c for c in run if etree.QName(c).localname == "rPr"), None)
    if properties is None:
        return b""
    copy = parse(etree.tostring(properties, with_tail=False))
    for name in ("lang", "altLang", "dirty", "err", "smtClean"):
        copy.attrib.pop(name, None)
    for child in list(copy):
        if child.tag in (W + "lang", W + "noProof"):
            copy.remove(child)
    return etree.tostring(copy, method="c14n") if len(copy) or copy.attrib else b""


def replace(source, target, changes):
    """changes: [{"old", "new", "all"}]. Returns the lines of the report. Raises Refused."""
    for change in changes:
        old, new = change["old"], change["new"]
        if not old.strip():
            raise Refused("an empty text cannot be searched")
        if re.search(r"[\t\r\n]", new):
            raise Refused(f'"{new}": a tab or a line break cannot be added; edit the XML to add a paragraph')
        if old == new:
            raise Refused(f'"{old}": old and new are the same')

    with zipfile.ZipFile(source) as package:
        entries = [(info, package.read(info)) for info in package.infolist()]
    roots, matches, notes = {}, [[] for _ in changes], []
    for info, data in entries:
        ns = text_namespace(info.filename)
        if not ns:
            continue
        root = roots[info.filename] = parse(data)
        computed = field_texts(root) if ns == W else {}
        for paragraph in root.iter(ns + "p"):
            chars = characters(paragraph, ns)
            text = "".join(c for c, _, _ in chars)
            for n, change in enumerate(changes):
                for hit in re.finditer(re.escape(change["old"].translate(PLAIN)), text.translate(PLAIN)):
                    start, end = hit.span()
                    kinds = {computed[e] for _, e, _ in chars[start:end] if e in computed}
                    # A second copy of a text that is elsewhere: it follows, and does not count.
                    copy = (True in kinds or SMARTART_COPY.fullmatch(info.filename)
                            or next(paragraph.iterancestors(FALLBACK), None) is not None)
                    matches[n].append({"part": info.filename, "chars": chars, "start": start, "copy": bool(copy),
                                       "found": text[start:end], "toc": True in kinds, "field": False in kinds,
                                       "paragraph": paragraph})

    problems = []
    for change, hits in zip(changes, matches):
        count = sum(not hit["copy"] for hit in hits) or len(hits)
        if not hits:
            problems.append(f'"{change["old"]}": not found. Check the exact words; a text cut by the end of a paragraph, '
                            "in a slide layout or in an image cannot be replaced")
        elif count > 1 and not change.get("all"):
            parts = ", ".join(sorted({hit["part"] for hit in hits}))
            problems.append(f'"{change["old"]}": found {count} times ({parts}). Give more of the sentence, or --all')
    if problems:
        raise Refused("\n".join(problems))

    edits = {}  # paragraph: [(start, end, text)]
    for change, hits in zip(changes, matches):
        mixed = False
        for hit in hits:
            chars, base = hit["chars"], hit["start"]
            for a, b, text in differences(hit["found"], change["new"]):
                edits.setdefault(hit["paragraph"], (chars, []))[1].append((base + a, base + b, text))
                mixed |= len({formatting(e) for _, e, _ in chars[base + a:base + b] if e is not None}) > 1
        count = sum(not hit["copy"] for hit in hits) or len(hits)
        notes.append(f'"{change["old"]}" -> "{change["new"]}": {count} replaced ({", ".join(sorted({h["part"] for h in hits}))})')
        if mixed:
            notes.append("  note: the words replaced had several formats; the new ones take the first. Look at the result")
        if any(hit["toc"] for hit in hits):
            notes.append("  note: also changed in the table of contents; its page numbers are not recomputed")
        if any(hit["field"] for hit in hits):
            notes.append("  note: inside a computed field; Word can restore the old text when it updates the fields")

    for chars, places in edits.values():
        places.sort()
        if any(second[0] < first[1] for first, second in zip(places, places[1:])):
            raise Refused("two replacements change the same words: merge them into one")
        for start, end, text in reversed(places):  # from the end, so that the earlier places stay right
            rewrite(chars, start, end, text)

    changed = {hit["part"] for hits in matches for hit in hits}
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
        for info, data in entries:
            if info.filename in changed:
                data = etree.tostring(roots[info.filename].getroottree(), xml_declaration=True, encoding="UTF-8", standalone=True)
            package.writestr(info, data, compress_type=info.compress_type)
    return notes


def read_changes(args):
    if args.map:
        if args.old is not None:
            raise Refused("give either --map or a text to replace, not both")
        changes = json.loads(Path(args.map).read_text(encoding="utf-8"))
        valid = isinstance(changes, list) and changes and all(
            isinstance(c, dict) and isinstance(c.get("old"), str) and isinstance(c.get("new"), str) for c in changes)
        if not valid:
            raise Refused(f'{args.map}: expected a list such as [{{"old": "...", "new": "..."}}]')
        return [{**c, "all": c.get("all", args.all)} for c in changes]
    if args.old is None or args.new is None:
        raise Refused("give the text to replace and the new one, or --map")
    return [{"old": args.old, "new": args.new, "all": args.all}]


def main():
    parser = argparse.ArgumentParser(description="Replace text in a .docx or .pptx and leave everything else as it is.")
    parser.add_argument("file")
    parser.add_argument("old", nargs="?")
    parser.add_argument("new", nargs="?")
    parser.add_argument("--map", help="JSON file with several replacements")
    parser.add_argument("--all", action="store_true", help="replace a text that is found several times everywhere")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()
    try:
        if Path(args.file).suffix.lower() not in (".docx", ".dotx", ".docm", ".pptx", ".potx", ".pptm"):
            raise Refused("only Word and PowerPoint files (.docx, .pptx and their templates)")
        print("\n".join(replace(args.file, args.output, read_changes(args))))
        print(f"Wrote {args.output}. Next: compare_layout.py {args.file} {args.output}")
    except (Refused, OSError, ValueError, zipfile.BadZipFile, etree.XMLSyntaxError) as error:
        print(f"Error: {error}\nNothing was written.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
