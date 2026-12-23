# Modified from https://github.com/anthropics/skills (commit c82f95b), Apache License 2.0: 
# --anchor and --nth attach a comment to a passage; replies are placed automatically.
"""Add comments to a DOCX document.

Accepts either an unpacked directory OR a .docx/.dotx file directly.

Usage:
    # Against an unpacked directory (writes satellite files in place)
    python comment.py unpacked/ "Comment text"
    python comment.py unpacked/ "Reply text" --parent 0

    # Against a .docx directly (extracts, writes satellite files, rezips)
    python comment.py contract.docx "This cap is too low" -o annotated.docx
    python comment.py contract.docx "Comment" --id 5      # explicit ID

The comment ID is auto-assigned (max existing + 1) unless --id is given.
Plain text is XML-escaped automatically; if you pass already-escaped text
(e.g. &amp;, &#x2019;) use --raw to skip escaping.

With --anchor, the comment is attached to that passage of the body and is visible at once:
    python comment.py contract.docx "Too long" --anchor "ninety days" -o annotated.docx
    python comment.py contract.docx "Too long" --anchor "ninety days" --nth 2 -o annotated.docx
    python comment.py unpacked/ "Agreed" --parent 0       # goes next to comment 0

Without --anchor, add markers to word/document.xml so the comment is visible:
  <w:commentRangeStart w:id="N"/>
  ... commented content ...
  <w:commentRangeEnd w:id="N"/>
  <w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="N"/></w:r>
"""

import argparse
import random
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import defusedxml.minidom
from xml.parsers.expat import ExpatError
from xml.sax.saxutils import escape as xml_escape

from office.helpers import opc_target, rendered_text, rezip as _rezip, safe_extract as _safe_extract

TEMPLATE_DIR = Path(__file__).parent / "templates"
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "w15": "http://schemas.microsoft.com/office/word/2012/wordml",
    "w16cid": "http://schemas.microsoft.com/office/word/2016/wordml/cid",
    "w16cex": "http://schemas.microsoft.com/office/word/2018/wordml/cex",
}

COMMENT_XML = """\
<w:comment w:id="{id}" w:author="{author}" w:date="{date}" w:initials="{initials}">
  <w:p w14:paraId="{para_id}" w14:textId="77777777">
    <w:r>
      <w:rPr><w:rStyle w:val="CommentReference"/></w:rPr>
      <w:annotationRef/>
    </w:r>
    <w:r>
      <w:rPr>
        <w:color w:val="000000"/>
        <w:sz w:val="20"/>
        <w:szCs w:val="20"/>
      </w:rPr>
      <w:t xml:space="preserve">{text}</w:t>
    </w:r>
  </w:p>
</w:comment>"""

COMMENT_MARKER_TEMPLATE = """
Add to word/document.xml (markers must be direct children of w:p, never inside w:r):
  <w:commentRangeStart w:id="{cid}"/>
  <w:r>...</w:r>
  <w:commentRangeEnd w:id="{cid}"/>
  <w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="{cid}"/></w:r>"""

REPLY_MARKER_TEMPLATE = """
Nest markers inside parent {pid}'s markers (direct children of w:p, never inside w:r):
  <w:commentRangeStart w:id="{pid}"/><w:commentRangeStart w:id="{cid}"/>
  <w:r>...</w:r>
  <w:commentRangeEnd w:id="{cid}"/><w:commentRangeEnd w:id="{pid}"/>
  <w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="{pid}"/></w:r>
  <w:r><w:rPr><w:rStyle w:val="CommentReference"/></w:rPr><w:commentReference w:id="{cid}"/></w:r>"""

PLACED = ", placed in the text"

SMART_QUOTE_ENTITIES = {
    "“": "&#x201C;",
    "”": "&#x201D;",
    "‘": "&#x2018;",
    "’": "&#x2019;",
}


def _generate_hex_id() -> str:
    return f"{random.randint(0, 0x7FFFFFFE):08X}"


def _encode_smart_quotes(text: str) -> str:
    for char, entity in SMART_QUOTE_ENTITIES.items():
        text = text.replace(char, entity)
    return text


def _append_xml(xml_path: Path, root_tag: str, content: str) -> None:
    dom = defusedxml.minidom.parseString(xml_path.read_text(encoding="utf-8"))
    root = dom.getElementsByTagName(root_tag)[0]
    ns_attrs = " ".join(f'xmlns:{k}="{v}"' for k, v in NS.items())
    wrapper_dom = defusedxml.minidom.parseString(f"<root {ns_attrs}>{content}</root>")
    for child in wrapper_dom.documentElement.childNodes:  
        if child.nodeType == child.ELEMENT_NODE:
            root.appendChild(dom.importNode(child, True))
    output = _encode_smart_quotes(dom.toxml(encoding="UTF-8").decode("utf-8"))
    xml_path.write_text(output, encoding="utf-8")


def _find_para_id(comments_path: Path, comment_id: int) -> str | None:
    dom = defusedxml.minidom.parseString(comments_path.read_text(encoding="utf-8"))
    for c in dom.getElementsByTagName("w:comment"):
        if c.getAttribute("w:id") == str(comment_id):
            for p in c.getElementsByTagName("w:p"):
                if pid := p.getAttribute("w14:paraId"):
                    return pid
    return None


def _next_comment_id(comments_path: Path) -> int:
    if not comments_path.exists():
        return 0
    dom = defusedxml.minidom.parseString(comments_path.read_text(encoding="utf-8"))
    ids = []
    for c in dom.getElementsByTagName("w:comment"):
        try:
            ids.append(int(c.getAttribute("w:id")))
        except ValueError:
            pass
    return (max(ids) + 1) if ids else 0


def _get_next_rid(rels_path: Path) -> int:
    dom = defusedxml.minidom.parseString(rels_path.read_text(encoding="utf-8"))
    max_rid = 0
    for rel in dom.getElementsByTagName("Relationship"):
        rid = rel.getAttribute("Id")
        if rid and rid.startswith("rId"):
            try:
                max_rid = max(max_rid, int(rid[3:]))
            except ValueError:
                pass
    return max_rid + 1


def _has_relationship(rels_path: Path, target: str) -> bool:
    dom = defusedxml.minidom.parseString(rels_path.read_text(encoding="utf-8"))
    return any(
        rel.getAttribute("Target") == target
        for rel in dom.getElementsByTagName("Relationship")
    )


def _has_content_type(ct_path: Path, part_name: str) -> bool:
    dom = defusedxml.minidom.parseString(ct_path.read_text(encoding="utf-8"))
    return any(
        o.getAttribute("PartName") == part_name
        for o in dom.getElementsByTagName("Override")
    )


_COMMENT_RELS = [
    ("http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments", "comments.xml"),
    ("http://schemas.microsoft.com/office/2011/relationships/commentsExtended", "commentsExtended.xml"),
    ("http://schemas.microsoft.com/office/2016/09/relationships/commentsIds", "commentsIds.xml"),
    ("http://schemas.microsoft.com/office/2018/08/relationships/commentsExtensible", "commentsExtensible.xml"),
]
_COMMENT_OVERRIDES = [
    ("/word/comments.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"),
    ("/word/commentsExtended.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.commentsExtended+xml"),
    ("/word/commentsIds.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.commentsIds+xml"),
    ("/word/commentsExtensible.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.commentsExtensible+xml"),
]


def _ensure_comment_relationships(unpacked_dir: Path) -> None:
    rels_path = unpacked_dir / "word" / "_rels" / "document.xml.rels"
    if not rels_path.exists():
        return
    dom = defusedxml.minidom.parseString(rels_path.read_text(encoding="utf-8"))
    root = dom.documentElement
    comment_types = {rel_type for rel_type, _ in _COMMENT_RELS}
    existing = set()
    for rel in dom.getElementsByTagName("Relationship"):
        if rel.getAttribute("Type") not in comment_types:
            continue
        part = opc_target(
            rel.getAttribute("Target"),
            "word/document.xml",
            rel.getAttribute("TargetMode"),
        )
        if part is not None:
            existing.add(part)
    next_rid = _get_next_rid(rels_path)
    changed = False
    for rel_type, target in _COMMENT_RELS:
        if opc_target(target, "word/document.xml") in existing:
            continue
        rel = dom.createElement("Relationship")
        rel.setAttribute("Id", f"rId{next_rid}")
        rel.setAttribute("Type", rel_type)
        rel.setAttribute("Target", target)
        root.appendChild(rel)  
        next_rid += 1
        changed = True
    if changed:
        rels_path.write_bytes(dom.toxml(encoding="UTF-8"))


def _ensure_comment_content_types(unpacked_dir: Path) -> None:
    ct_path = unpacked_dir / "[Content_Types].xml"
    if not ct_path.exists():
        return
    dom = defusedxml.minidom.parseString(ct_path.read_text(encoding="utf-8"))
    root = dom.documentElement
    existing = {
        o.getAttribute("PartName")
        for o in dom.getElementsByTagName("Override")
    }
    changed = False
    for part_name, content_type in _COMMENT_OVERRIDES:
        if part_name in existing:
            continue
        override = dom.createElement("Override")
        override.setAttribute("PartName", part_name)
        override.setAttribute("ContentType", content_type)
        root.appendChild(override)  
        changed = True
    if changed:
        ct_path.write_bytes(dom.toxml(encoding="UTF-8"))


def _elements(node, name: str) -> list:
    return list(node.getElementsByTagName(name))


def _ancestor(node, name: str):
    node = node.parentNode
    while node is not None and getattr(node, "tagName", None) != name:
        node = node.parentNode
    return node


def _child_of(paragraph, node):
    """The direct child of the paragraph that holds the node."""
    while node.parentNode is not paragraph:
        node = node.parentNode
    return node


# Same length on both sides, so that offsets stay valid.
_LOOSE = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\n": " ", "\t": " "})


def _paragraph_text(paragraph) -> tuple[str, list]:
    """The visible text, and one (w:t, start, end) per text element of this paragraph."""
    text, spans = "", []
    for t in _elements(paragraph, "w:t"):
        if _ancestor(t, "w:p") is not paragraph or _ancestor(t, "mc:Fallback") is not None:
            continue
        data = "".join(c.data for c in t.childNodes if c.nodeType in (c.TEXT_NODE, c.CDATA_SECTION_NODE))
        shown = rendered_text(data, t.getAttribute("xml:space") == "preserve")
        spans.append((t, len(text), len(text) + len(shown), shown))
        text += shown
    return text, spans


def _set_text(t, value: str) -> None:
    for child in list(t.childNodes):
        t.removeChild(child)
    t.appendChild(t.ownerDocument.createTextNode(value))
    t.setAttribute("xml:space", "preserve")


def _split_run(run, t, shown: str, offset: int):
    """Split the run before the character at offset of t. Returns the run that starts there."""
    content = [c for c in run.childNodes if c.nodeType == c.ELEMENT_NODE and c.tagName != "w:rPr"]
    if offset == 0 and content[0] is t:
        return run
    right = run.cloneNode(False)
    rpr = next((c for c in run.childNodes if getattr(c, "tagName", None) == "w:rPr"), None)
    if rpr is not None:
        right.appendChild(rpr.cloneNode(True))
    after = content[content.index(t):]
    if offset > 0:
        tail = t.cloneNode(False)
        _set_text(t, shown[:offset])
        _set_text(tail, shown[offset:])
        right.appendChild(tail)
        after = after[1:]
    for child in after:
        right.appendChild(child)
    run.parentNode.insertBefore(right, run.nextSibling)
    return right


def _marker(dom, name: str, comment_id: int):
    element = dom.createElement(name)
    element.setAttribute("w:id", str(comment_id))
    return element


def _reference_run(dom, comment_id: int):
    run = dom.createElement("w:r")
    rpr = run.appendChild(dom.createElement("w:rPr"))
    style = rpr.appendChild(dom.createElement("w:rStyle"))
    style.setAttribute("w:val", "CommentReference")
    run.appendChild(_marker(dom, "w:commentReference", comment_id))
    return run


def _insert_after(new, node) -> None:
    node.parentNode.insertBefore(new, node.nextSibling)


def _place_anchor(dom, anchor: str, nth: int | None, comment_id: int) -> None:
    wanted = anchor.translate(_LOOSE)
    matches = []
    for paragraph in _elements(dom, "w:p"):
        if _ancestor(paragraph, "mc:Fallback") is not None:
            continue
        text, spans = _paragraph_text(paragraph)
        start = text.translate(_LOOSE).find(wanted)
        while start != -1:
            matches.append((paragraph, spans, start, start + len(wanted)))
            start = text.translate(_LOOSE).find(wanted, start + len(wanted))
    if not matches:
        raise ValueError(f"anchor text not found in one paragraph of the body: {anchor!r}")
    if nth is None and len(matches) > 1:
        raise ValueError(f"anchor text found {len(matches)} times: give more context, or --nth 1 to {len(matches)}")
    if nth is not None and not 1 <= nth <= len(matches):
        raise ValueError(f"--nth {nth}: the anchor text is found {len(matches)} time(s)")

    paragraph, spans, start, end = matches[(nth or 1) - 1]
    first = next(s for s in spans if s[1] <= start < s[2])
    last = next(s for s in spans if s[1] < end <= s[2])

    # The end first: splitting there does not move the start.
    last_run = _ancestor(last[0], "w:r")
    if last_run.parentNode is paragraph:
        after_last = [c for c in last_run.childNodes if c.nodeType == c.ELEMENT_NODE]
        if end < last[2] or after_last[-1] is not last[0]:
            if end < last[2]:
                _split_run(last_run, last[0], last[3], end - last[1])
            else:
                _split_run(last_run, after_last[after_last.index(last[0]) + 1], "", 0)
            if first[0] is last[0]:
                first = (first[0], first[1], end, first[3][: end - first[1]])
    first_run = _ancestor(first[0], "w:r")
    if first_run.parentNode is paragraph:
        right = _split_run(first_run, first[0], first[3], start - first[1])
        if last_run is first_run:
            last_run = right
        first_run = right

    begin, stop = _child_of(paragraph, first_run), _child_of(paragraph, last_run)
    paragraph.insertBefore(_marker(dom, "w:commentRangeStart", comment_id), begin)
    range_end = _marker(dom, "w:commentRangeEnd", comment_id)
    _insert_after(range_end, stop)
    _insert_after(_reference_run(dom, comment_id), range_end)


def _place_reply(dom, parent_id: int, comment_id: int) -> bool:
    def of_parent(name):
        return next((e for e in _elements(dom, name) if e.getAttribute("w:id") == str(parent_id)), None)

    start, end, ref = map(of_parent, ("w:commentRangeStart", "w:commentRangeEnd", "w:commentReference"))
    if start is None or end is None or ref is None:
        return False
    _insert_after(_marker(dom, "w:commentRangeStart", comment_id), start)
    end.parentNode.insertBefore(_marker(dom, "w:commentRangeEnd", comment_id), end)
    _insert_after(_reference_run(dom, comment_id), _ancestor(ref, "w:r"))
    return True


def add_comment(
    unpacked_dir: Path | str,
    text: str,
    comment_id: int | None = None,
    author: str = "Claude",
    initials: str = "C",
    parent_id: int | None = None,
    raw: bool = False,
    anchor: str | None = None,
    nth: int | None = None,
) -> tuple[int, str, str]:
    unpacked_dir = Path(unpacked_dir)
    if not raw:
        text = xml_escape(text)
    author = xml_escape(author, {'"': "&quot;"})
    initials = xml_escape(initials, {'"': "&quot;"})
    word = unpacked_dir / "word"
    if not word.exists():
        raise FileNotFoundError(f"{word} not found (not an unpacked .docx?)")

    comments = word / "comments.xml"
    if comment_id is None:
        comment_id = _next_comment_id(comments)

    parent_para = None
    if parent_id is not None:
        parent_para = _find_para_id(comments, parent_id) if comments.exists() else None
        if not parent_para:
            raise ValueError(f"parent comment {parent_id} not found")

    # Place the markers in memory first: an anchor that is not found leaves the files as they were.
    document = word / "document.xml"
    placed, dom = False, None
    if anchor is not None or parent_id is not None:
        dom = defusedxml.minidom.parseString(document.read_bytes())
        if anchor is not None:
            _place_anchor(dom, anchor, nth, comment_id)
            placed = True
        else:
            placed = _place_reply(dom, parent_id, comment_id)

    para_id, durable_id = _generate_hex_id(), _generate_hex_id()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if not comments.exists():
        shutil.copy(TEMPLATE_DIR / "comments.xml", comments)
    _ensure_comment_relationships(unpacked_dir)
    _ensure_comment_content_types(unpacked_dir)
    _append_xml(
        comments,
        "w:comments",
        COMMENT_XML.format(
            id=comment_id, author=author, date=ts, initials=initials,
            para_id=para_id, text=text,
        ),
    )

    ext = word / "commentsExtended.xml"
    if not ext.exists():
        shutil.copy(TEMPLATE_DIR / "commentsExtended.xml", ext)
    if parent_para is not None:
        _append_xml(
            ext, "w15:commentsEx",
            f'<w15:commentEx w15:paraId="{para_id}" w15:paraIdParent="{parent_para}" w15:done="0"/>',
        )
    else:
        _append_xml(
            ext, "w15:commentsEx",
            f'<w15:commentEx w15:paraId="{para_id}" w15:done="0"/>',
        )

    ids = word / "commentsIds.xml"
    if not ids.exists():
        shutil.copy(TEMPLATE_DIR / "commentsIds.xml", ids)
    _append_xml(
        ids, "w16cid:commentsIds",
        f'<w16cid:commentId w16cid:paraId="{para_id}" w16cid:durableId="{durable_id}"/>',
    )

    extensible = word / "commentsExtensible.xml"
    if not extensible.exists():
        shutil.copy(TEMPLATE_DIR / "commentsExtensible.xml", extensible)
    _append_xml(
        extensible, "w16cex:commentsExtensible",
        f'<w16cex:commentExtensible w16cex:durableId="{durable_id}" w16cex:dateUtc="{ts}"/>',
    )

    if placed:
        document.write_bytes(dom.toxml(encoding="UTF-8"))

    action = "reply" if parent_id is not None else "comment"
    return comment_id, para_id, f"Added {action} id={comment_id} (paraId={para_id})" + (PLACED if placed else "")


def main() -> None:
    p = argparse.ArgumentParser(description="Add a comment to a DOCX (directory or .docx file).")
    p.add_argument("input", help="Unpacked DOCX directory OR a .docx/.dotx file")
    p.add_argument("text", help="Comment text (plain text; XML-escaped automatically)")
    p.add_argument("--raw", action="store_true",
                   help="Treat text as pre-escaped XML (skip automatic escaping)")
    p.add_argument("--id", type=int, dest="comment_id",
                   help="Comment ID (default: auto-assign as max existing + 1)")
    p.add_argument("--author", default="Claude", help="Author name")
    p.add_argument("--initials", default="C", help="Author initials")
    p.add_argument("--parent", type=int, help="Parent comment ID (makes this a reply)")
    p.add_argument("--anchor", help="Passage of the body to attach the comment to (within one paragraph)")
    p.add_argument("--nth", type=int, help="Which occurrence of --anchor, from 1, when there are several")
    p.add_argument("-o", "--output",
                   help="Output .docx path (only used when input is a .docx; default: overwrite input)")
    args = p.parse_args()
    if args.anchor is not None and args.parent is not None:
        p.error("--anchor does not go with --parent: a reply is placed next to its parent")
    if args.anchor is not None and not args.anchor.strip():
        p.error("--anchor is empty")
    if args.nth is not None and args.anchor is None:
        p.error("--nth needs --anchor")

    src = Path(args.input)

    try:
        if src.is_dir():
            if args.output:
                print("Warning: --output ignored for directory input", file=sys.stderr)
            cid, _, msg = add_comment(
                src, args.text, comment_id=args.comment_id,
                author=args.author, initials=args.initials,
                parent_id=args.parent, raw=args.raw,
                anchor=args.anchor, nth=args.nth,
            )
            print(msg)
        elif src.is_file() and src.suffix.lower() in (".docx", ".dotx"):
            out = Path(args.output) if args.output else src
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                with zipfile.ZipFile(src) as zf:
                    _safe_extract(zf, tmp_path)
                cid, _, msg = add_comment(
                    tmp_path, args.text, comment_id=args.comment_id,
                    author=args.author, initials=args.initials,
                    parent_id=args.parent, raw=args.raw,
                    anchor=args.anchor, nth=args.nth,
                )
                _rezip(tmp_path, out)
            print(msg)
            print(f"Wrote {out}")
        else:
            print(f"Error: {src} is neither a directory nor a .docx/.dotx file", file=sys.stderr)
            sys.exit(1)
    except (FileNotFoundError, ValueError, zipfile.BadZipFile, ExpatError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if msg.endswith(PLACED):
        return
    print("Not visible yet: its place in the text is not marked.")
    if args.parent is not None:
        print(REPLY_MARKER_TEMPLATE.format(pid=args.parent, cid=cid))
    else:
        print(COMMENT_MARKER_TEMPLATE.format(cid=cid))


if __name__ == "__main__":
    main()
