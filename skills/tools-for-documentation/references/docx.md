# DOCX creation, editing, and analysis

<!-- Modified from https://github.com/anthropics/skills (commit c82f95b), Apache License 2.0: see ../LICENSE.txt. -->

> Read [SKILL.md](../SKILL.md) first: it holds the rules and checks common to every format. Script
> paths are relative to the skill's directory.

A `.docx` is a ZIP archive of XML files. Pick the path that fits the task:

| Task | Path |
|---|---|
| **Read** content | `pandoc -t markdown file.docx` |
| **Create** a new document | [Creating](#creating): start from `assets/docx-starter.js` |
| **Create** a technical document in English | [Technical documentation template](docx-template.md): Markdown to Word |
| **Change the words** of an existing document | [Replacing text](#replacing-text): the layout is not touched |
| **Change** anything else in it | [Editing](#editing): unpack, edit the XML, zip (docx-js cannot open files) |
| **Fill in** a template | [Templates](#templates) |
| **Review** with tracked changes or comments | [Reviewing](#reviewing) |

Whatever the path, end with [Checks](#checks).

## Creating

For a technical document in English, read [docx-template.md](docx-template.md) first: it says when to use the template instead.

Copy `assets/docx-starter.js` to the user's workspace, replace its `SETTINGS` and `content()`, and run `node my-document.js <this skill's directory> output.docx`. It handles what is easy to get wrong: language, styles, spacing, a table of contents that is filled in, numbered headings, cross-references, inline code and bold, French no-break spaces, independent lists, tables over several pages, images at the right size, captions, code blocks, notes, landscape pages, headers and footers. Add helpers for what it lacks, delete what the document does not need (a letter has no cover and no table of contents), and change its fonts and colors to suit the subject or the user's brand.

For a manual or another long technical document, read [docx-technical.md](docx-technical.md) too.

Before writing, settle the outline and the length: one idea per section, headings that say what the section shows, a table only for what readers compare. Put the conclusion or the request on the first page.

### docx-js gotchas

The model knows the API; these are the footguns:

- **Declare the language** in the default run style (`language: { value: "fr-FR" }`). Without it, Word checks the spelling in the reader's own language. In French, put a no-break space (`\u00a0`) before `:` `;` `!` `?` `%` `€`, inside `« »`, and in numbers (`12 500`).
- **Page size defaults to A4.** For US Letter set `page: { size: { width: 12240, height: 15840 } }` (DXA; 1440 = 1″).
- **Landscape:** pass portrait dimensions and `orientation: PageOrientation.LANDSCAPE` — docx-js swaps width/height internally. For one wide table, put it in its own landscape section.
- **Spacing:** set `after` and `line` in the default paragraph style, never with empty paragraphs. Give `lineRule: "auto"` along with `line`: without it, LibreOffice crops images to one line.
- **Headings:** style every level you use (`title`, `heading1`, `heading2`…) in `styles.default`: `heading1: { run: { font: "Arial", size: 32, bold: true }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true } }`. Every level needs its own font (even with a document default), `before` and `after` (even if 0) and `keepNext`: the built-in styles set none of them.
- **Table of contents:** headings must use built-in `HeadingLevel.*`; custom heading styles need `outlineLevel` set or they won't appear. The field is empty until Word updates it, so pass `cachedEntries: [{ title, level, page, href }]`, and define the `TOC1` to `TOC3` styles. The starter finds the pages by rendering a first pass.
- **`Bookmark` gives every bookmark the same number** (docx 9.7), which `validate.py` rejects as soon as there are two: use `BookmarkStart(name, n)` and `BookmarkEnd(n)` with your own numbers.
- **Lists:** never insert `•` literally; use a `numbering` config with `LevelFormat.BULLET`. **Give each numbered list its own `instance`**, or the second one goes on from the first (3, 4…).
- **Tables need dual widths:** set `columnWidths` on the table AND `width` on every cell, both in `WidthType.DXA` (PERCENTAGE breaks in Google Docs). Column widths must sum to the table width.
- **Tables over several pages:** `tableHeader: true` on the header row, `cantSplit: true` on every row. Set `margins` on the table: cells have none by default. Align numbers to the right.
- **Table shading:** use `ShadingType.CLEAR`, never `SOLID` (renders black).
- **Images:** `ImageRun` requires `type:` (`"png"`, `"jpg"`, …). `transformation` is in pixels at 96 dpi and nothing limits it to the page: scale the image to the text width (page width minus margins, in DXA, divided by 15) and keep its proportions. Always give `altText` with a `description`, and a different `id` for each image (`"1"`, `"2"`…): docx 9.7 gives them all the same one.
- **Captions:** use the `Caption` style and `new SimpleField("SEQ Figure \\* ARABIC", "1")`. The second argument is the number shown before the fields are updated; `SequentialIdentifier` has none and shows nothing.
- **`PageBreak` must be inside a `Paragraph`.**
- **Never use `\n`** — use separate `Paragraph` elements.
- **Don't use a table as a horizontal rule** — use a paragraph bottom border instead.
- **Dot leader, or text on the right of the same line:** a right tab stop (`tabStops: [{ type: "right", position: <text width>, leader: "dot" }]`) and `\t` in the text, not literal `.` or spaces. `PositionalTab` works in Word, but LibreOffice does not draw it, so the preview is wrong.

## Replacing text

To change words, figures, names or dates, start here, not with the XML:

```bash
python3 scripts/replace_text.py contract.docx "within ninety days" "within sixty days" -o out.docx
python3 scripts/replace_text.py contract.docx --map changes.json -o out.docx   # [{"old": "…", "new": "…"}, …]
python3 scripts/compare_layout.py contract.docx out.docx --images compare      # what changed, which pages moved
```

- It finds the text even when Word has cut it into pieces, and rewrites only the words that differ. They take the formatting of the words they replace; everything else in the file stays as it was.
- Look for the words in the headers, footers and notes too: `pandoc` does not show headers and footers. `replace_text.py` covers them, and names the parts it changed.
- Give a whole sentence rather than one word: a text found several times is refused, unless `--all`. A name or a term defined once is a case for `--all`.
- Keep the new text about as long as the old one when the layout matters. A longer one can push lines and pages down, which no tool can prevent: `compare_layout.py` shows it. Tell the user which pages moved.
- It does not mark the change. When the user wants to see it in Word, use [tracked changes](#tracked-changes).
- With `--map`, put `"all": true` on the entries that need it, rather than `--all` for the whole list.
- For what it refuses (a text over two paragraphs, a tab) or cannot do (a new row or paragraph), replace the texts first, then edit that output as in [Editing](#editing). Run `compare_layout.py` between the source and the final file: under "Everything else in the file", it must name only what you meant to change. It exits with 1 as soon as there is something to look at, which is normal after such an edit.

Then follow the change through the document, as [SKILL.md](../SKILL.md#3-rules-for-every-format) asks: a total, an amount in words, a reference to the old value.

## Editing

Legacy `.doc` files must be converted first: `python3 scripts/office/soffice.py --headless --convert-to docx file.doc`.

```bash
python3 -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall('unpacked')" doc.docx   # not unzip, which restores symlinks — docx from external parties is untrusted
python3 scripts/merge_runs.py unpacked/   # coalesce fragmented runs so text is findable
# edit the XML in place — do NOT reformat or pretty-print
(cd unpacked && rm -f ../out.docx && zip -XrDy ../out.docx .)
python3 scripts/office/validate.py out.docx --original doc.docx   # XSD checks; --auto-repair fixes common issues
```

Word splits text across many `<w:r>` runs (revision ids, spell-check markers), so a phrase you can see in the document often doesn't exist as a contiguous string in the XML. `merge_runs.py` merges adjacent identically-formatted runs in the body, headers, footers and notes, without changing content or rendering; it also accepts a `.docx` directly (`python3 scripts/merge_runs.py doc.docx -o merged.docx`). A phrase that is partly bold stays split, and so do fields (page number, date) and images.

- **Look for the text everywhere:** `grep -l "phrase" unpacked/word/*.xml`. It may be in the body (`document.xml`), a header, a footer, a note or a text box, and a text box is often stored twice (`mc:Choice` and `mc:Fallback`): change both.
- **New content takes the styles of its neighbours.** Copy the `<w:pPr>` and `<w:rPr>` of a similar paragraph, and use the style ids of `styles.xml`, which are translated in some documents (`Titre1`). No direct formatting where a style exists.
- **A new table row or paragraph** is a copy of its neighbour, so that it looks like it:

  ```python
  import copy
  from lxml import etree

  W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
  path = "unpacked/word/document.xml"
  tree = etree.parse(path)

  def copy_after(model, texts):
      """Copy a row (one text per cell) or a paragraph (one text) after itself."""
      new = copy.deepcopy(model)
      for element in list(new.iter()):
          for name in [n for n in element.attrib if n.endswith(("}paraId", "}textId"))]:
              del element.attrib[name]                      # these ids must stay unique
          if element.tag in (W + "bookmarkStart", W + "bookmarkEnd"):
              element.getparent().remove(element)
      for block, text in zip(new.findall(W + "tc") or [new], texts, strict=True):
          first, *others = block.iter(W + "t")              # keeps the formatting of the first piece
          first.text = text
          for piece in others:
              piece.text = ""
      model.addnext(new)
      return new

  rows = list(tree.iter(W + "tr"))
  copy_after(rows[-1], ["Weekend cover", "On call", "6,000 €"])
  tree.write(path, xml_declaration=True, encoding="UTF-8", standalone=True)
  ```

  Choose a model without a merged cell, an image, a comment or a tracked change. If the last row is a total, copy the one above it.
- **A new numbered list** needs its own `<w:num>`, with `<w:lvlOverride><w:startOverride w:val="1"/></w:lvlOverride>`; reusing a `numId` continues the other list.
- **Replacing an image:** overwrite the file in `word/media/` when the format and the proportions are the same; otherwise also change the relationship, the content type, and `cx`/`cy` in **both** `wp:extent` and `a:ext`.
- **After moving headings or figures,** the table of contents and the cross-references are out of date: tell the user to update them (Ctrl+A, F9).

## Templates

To build a whole document on the technical documentation template shipped here, see [docx-template.md](docx-template.md); the steps below fill the fields of a template.

1. List the fields: `python3 scripts/check_layout.py template.docx` names the `{{FIELD}}`, `TODO` and `[insert …]` texts left in the body, headers, footers and notes. Look also for content controls (`<w:sdt>`), merge fields (`MERGEFIELD`) and example text, often in grey or in brackets.
2. Match them with the data. Ask the user for what is missing; do not make it up.
3. Unpack, run `merge_runs.py`, then replace each field in **every** part that holds it. Escape `&`, `<` and `>` in the values. When every field takes a short text, `replace_text.py --all --map` does this whole step.
4. A field with several values (rows, clauses): copy the whole `<w:tr>` or `<w:p>`, never add line breaks inside one.
5. A block that does not apply: delete the whole paragraph, row or section, not only its text.
6. Run `check_layout.py` again: no field may be left.

Keep the template's extension in mind: a filled-in `.dotx` must be saved as a real `.docx`, with the main part's content type changed from `…template.main+xml` to `…document.main+xml` in `[Content_Types].xml`.

## Reviewing

### Tracked changes

Validate with `--author`:

```bash
python3 scripts/office/validate.py out.docx --original doc.docx --author "<the name you redlined under>"
```

Change the smallest part that says it: replace the words that differ, not the whole paragraph, so that the reader sees what moved. Keep the formatting of the runs you split.

`--author` (needs `--original`) reports any text you changed without a `<w:ins>`/`<w:del>` around it, which is easy to do by accident and invisible in the accepted view. Wrap runs in `<w:ins>`/`<w:del>` with `w:id`, `w:author`, `w:date` attributes. Inside `<w:del>`, the text element is `<w:delText>`, not `<w:t>`. A deleted paragraph mark (`<w:pPr><w:rPr><w:del w:id=".." w:author=".." w:date=".."/></w:rPr></w:pPr>`) means "merge this paragraph into the next" — so deleting a paragraph outright is that plus a `<w:del>` around every run. The `<w:del/>` must come before the rPr's other children; their order is schema-enforced.

To produce a clean copy with all tracked changes accepted: `python3 scripts/accept_changes.py in.docx out.docx`. LibreOffice rewrites the whole file, so details of the layout may change: compare the render with the source, and keep the source.

Accepting a deleted paragraph mark should join that paragraph to the one below it, so a paragraph whose runs are *all* deleted vanishes. Word does this; `accept_changes.py` and `pandoc --track-changes=accept` don't always. Both fail the same way — they strip the deleted text but leave the emptied paragraph behind, which reads as a stray empty bullet when it was auto-numbered:

- `pandoc --track-changes=accept` never joins the paragraphs.
- `accept_changes.py` (LibreOffice) joins them correctly, except when the deleted paragraph is followed by an empty spacer paragraph.

An empty bullet in either view is an artifact of that view, not a defect in the document. Check paragraph deletions in the XML.

### Comments

```bash
python3 scripts/comment.py contract.docx "This period is too long" --anchor "ninety days" -o annotated.docx
python3 scripts/comment.py annotated.docx "Agreed" --parent 0           # a reply, placed next to comment 0
python3 scripts/comment.py unpacked/ "Cap is too low" --anchor "fees & expenses"   # also works on an unpacked directory
```

`--anchor` attaches the comment to a passage of the body. The passage must be within one paragraph; quotes, apostrophes and no-break spaces match their plain forms. If it is found several times, the script says so: give more context, or `--nth 2`. Without `-o`, a `.docx` is rewritten in place. `--author` sets the name (default: Claude).

The script writes the six linked files that comments need, and assigns the ids. Without `--anchor`, it prints the markers to add to `word/document.xml` by hand, for a table cell range or several paragraphs: until they are there, the comment exists but nobody sees it.

## Checks

```bash
python3 scripts/office/validate.py output.docx      # will Word open it? add --original for an edited file
python3 scripts/check_layout.py output.docx         # defects validate.py does not see; --original leaves out those of the source
```

`check_layout.py` reports an empty table of contents, lists that go on from another, tables without a repeated header, images that are too wide, have no alternative text or share a number, a missing language, invisible comments and leftover fields. Each finding is a probable defect: fix it, or keep it knowingly. In a document you only edit, leave the author's own defects alone and mention them.

If `validate.py` notes folder entries in the ZIP, remove them (`zip -d output.docx '*/'`): Word has refused such a file when opened through a cloud co-editing service.

Then render the pages and look at them, as in [SKILL.md](../SKILL.md#4-check-the-result).

## Dependencies

`docx` (npm) · `defusedxml`, `lxml` (pip) · `pandoc` · LibreOffice (`soffice`) · `pdftoppm` (Poppler). Check them with `python3 scripts/check_deps.py docx`.
