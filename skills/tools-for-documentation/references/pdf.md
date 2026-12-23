# PDF creation, editing, and analysis

<!-- Rewritten from https://github.com/anthropics/skills (commit c82f95b), Apache License 2.0: see ../LICENSE.txt.
     "Extracting what matters" adapts ideas of the adobe-document-review skill of
     https://github.com/adobe/skills (commit ea723eb), Apache License 2.0. -->

> Read [SKILL.md](../SKILL.md) first: it holds the rules and checks common to every format. Script
> paths are relative to the skill's directory.

A PDF describes placed ink, not a text flow. If the source file exists (Word, PowerPoint, HTML),
edit the source and export it again rather than editing the PDF.

| Task | Tool |
|---|---|
| Read, summarize, extract information | [Reading](#reading), then [Extracting what matters](#extracting-what-matters) |
| Read text | `pdftotext in.pdf -` in reading order, `pdftotext -layout in.pdf -` as printed (`-f 1 -l 5` for pages 1 to 5) |
| Find the page of a text | `python3 scripts/pdf_pages.py in.pdf "text"` |
| Text with coordinates | `pdfplumber` (`page.chars`, `page.within_bbox(...)`) or `pdftotext -bbox-layout in.pdf out.xml` |
| Extract tables | `pdfplumber` (`page.extract_tables()`) |
| Create | `reportlab` Platypus, or build a Word file and convert it |
| Merge, split, rotate, crop, watermark, encrypt | `pypdf`, or `qpdf` on the command line |
| Fill in a form | [pdf-forms.md](pdf-forms.md) |
| Pages to images | `pdftoppm -png -r 150 in.pdf out/page`, or `python3 scripts/convert_pdf_to_images.py in.pdf out/` |
| Embedded images | `pdfimages -list in.pdf`, then `pdfimages -all in.pdf out/img` |
| OCR a scan | `pdftoppm`, then `tesseract` (see below) |

## Reading

```bash
python3 scripts/pdf_pages.py in.pdf        # number of pages, and those whose content is not in the text
pdftotext in.pdf text.txt                  # reading order; a form feed separates the pages
pdftotext -layout in.pdf layout.txt        # lines as printed, for tables and forms
```

- **Read the whole document** before you answer about it. When it is too long for one read, go
  through it in parts (`-f`, `-l`) and note what you find with its page. Do not answer from the first
  pages or from a search.
- **Look at the pages the survey names,** and at every page with a chart, a diagram, a stamp or
  handwriting: `pdftoppm -png -r 150 -f 3 -l 3 in.pdf page`, then open the image. The figures drawn
  in an image are not in the text, and nothing warns you that they are missing.
- **Almost no text means a scan.** Go to [OCR](#ocr). `(cid:12)` sequences mean a font without a
  character map: the text can only be recovered by OCR too.
- **Columns:** without `-layout`, `pdftotext` reads them one after the other; with it, their lines are
  mixed. If the order is still wrong, crop each one with `page.crop((x0, top, x1, bottom))` in
  pdfplumber.
- **Footnotes, headers and footers** come in the middle of the text. A footnote often holds the
  exception to the figure it follows: read it with it.
- **Coordinates:** pdfplumber counts `top` from the top of the page; pypdf and reportlab count `y`
  from the bottom.

### Tables

- **With ruled lines:** `page.extract_tables()` of pdfplumber.
- **Without them:** `pdftotext -layout`, then cut each line at two spaces or more
  (`re.split(r"\s{2,}", line.strip())`). Do not use the `"text"` strategies of pdfplumber: they guess
  the columns, and cut words and amounts in two (`1 25` and `4 300,50` for `1 254 300,50`).
- To see what pdfplumber detected:
  `page.to_image(resolution=150).debug_tablefinder(settings).save("debug.png")`.
- A table that spans pages comes back in pieces, often with its header repeated: join the pieces and
  drop the repeats. Cells may be `None`.
- Check the row count and one total against the page before you deliver the data.

## Extracting what matters

1. **Settle what to look for.** If the user named it, look for that only. If the request is broad
   ("what matters in this?"), and nothing tells you which, offer three angles: the essentials, the
   risks and obligations, or the dates and amounts. If you cannot ask, take the essentials and say so.
2. **Look for this in any document:** who is involved; dates, deadlines and durations; amounts and
   quantities, with their unit and what they include; what each one must do; conditions and
   exceptions ("unless", "except", "subject to"); reference numbers; penalties and warnings; decisions
   and conclusions.
3. **Then for what its type calls for:**

   | Document | Also look for |
   |---|---|
   | Contract, terms, lease | parties and who signs, start, term, renewal and notice, price and its revision, payment terms, penalties, liability and its cap, data and their return at the end, early termination, confidentiality, intellectual property, exclusivity, clauses that one party can change alone, law and courts |
   | Invoice, quote, statement | number, issue and due dates, totals without and with tax, tax rates, payment terms, late fees, what was already paid |
   | Report, study | question asked, main results with their figures, method and sample, limits, recommendations |
   | Technical document | requirements ("shall", "must"), limits and tolerances, versions, safety warnings |
   | Medical document | patient, dates, drugs and doses, values outside their range, follow-up. Report what is written, do not interpret it |
   | Administrative letter, form | deadline to answer, documents to send, decision and ways to appeal it, signature |

   A list is a reminder, not a form: leave out what does not apply. Say so only when its absence
   matters, such as a contract without an end date.
4. **Quote, then check.** Keep for each item the exact words of the document, and check them all:

   ```bash
   python3 scripts/pdf_pages.py in.pdf --file quotes.txt      # one quote per line; prints the page of each
   ```

   A quote that is not found was misread, reworded or read in an image: go back to the page. The check
   does not show what you left out, nor that an amount is in the right column: look at the tables.
5. **Check the figures that depend on each other:** the sum of each row and column, percentages, end
   date and term. Report a contradiction in the document, do not settle it.
6. **Turn the durations into dates.** "Six months before the end" is useful as a date: compute it, say
   that it is your calculation, and compare it and the other dates with today's.

In your answer, start with the few points that count for the user, then the rest. Give the page of
every item. Keep apart what is written, what you deduce, and what you did not find. For a legal,
medical or tax document, say what it contains, not what to decide.

## Creating

For a text document (report, letter, memo), building it as Word and converting it gives better
typography, and an editable source. Use reportlab for precise placement (labels, invoices,
certificates) or for generated series.

- **Set `pagesize` explicitly.** reportlab defaults to A4; many examples import `letter`.
- **The built-in fonts cover Western European text only.** Characters such as `→`, `✓`, `≤`, `₂`, `²⁺`
  or non-Latin scripts can come out as black boxes. Register a TrueType font that has them:
  `pdfmetrics.registerFont(TTFont("Body", "/path/font.ttf"))`.
- **Subscripts and superscripts:** `<sub>` and `<super>` in a `Paragraph`, not Unicode characters. On
  a canvas, move and resize the text yourself.
- **`Paragraph` parses its text as XML:** escape `&`, `<` and `>` in data
  (`xml.sax.saxutils.escape`).
- **Table cells do not wrap plain strings.** Put a `Paragraph` in each cell that holds text, set
  `colWidths`, and pass `repeatRows=1` so that the header follows on each page.
- **Keep a heading with what follows:** `keepWithNext=1` in its style, or `KeepTogether([...])`.
- **Page numbers and footers:** `doc.build(story, onFirstPage=f, onLaterPages=f)`.
- **Metadata:** pass `title=` and `author=` to `SimpleDocTemplate`.

## Changing pages

- **Start from the whole document** to keep bookmarks, links and form fields:
  `PdfWriter(clone_from="in.pdf")`, and `writer.append("other.pdf")` to merge. Copying pages one by
  one with `add_page` loses bookmarks, and can break forms.
- **Rotate:** `page.rotate(90)`, clockwise, in multiples of 90. It adds to the existing rotation.
- **Crop:** changing `mediabox` or `cropbox` only hides what is outside. The content stays in the
  file.
- **Watermark:** `page.merge_page(mark)` draws over the content; `over=False` draws under it, where
  an opaque background hides it. Check the page size and rotation first: a mark made for A4 is
  misplaced on another size.
- **Redaction:** a black rectangle hides nothing, since the text can still be copied. Rebuild the
  page from an image, then check with `pdftotext` that the text is gone.
- **Signed PDFs:** any change invalidates the signature. Tell the user first.

```bash
qpdf --empty --pages a.pdf 1-3 b.pdf 5,7-z -- merged.pdf      # z is the last page
qpdf in.pdf --pages . 1-5 -- first.pdf
qpdf --split-pages=3 in.pdf group-%d.pdf
qpdf in.pdf out.pdf --rotate=+90:1
qpdf --linearize in.pdf web.pdf
qpdf in.pdf repaired.pdf                                      # rewrites a damaged file when it can
```

## Passwords

- **Encrypt:** `writer.encrypt(user_password="...", owner_password="...", algorithm="AES-256")`, or
  `qpdf --encrypt USER OWNER 256 -- in.pdf out.pdf`. Set the algorithm: the pypdf default is the old
  RC4. pypdf needs the `cryptography` package for AES.
- **Open:** `PdfReader("in.pdf", password="...")`, or `qpdf --password=... --decrypt in.pdf out.pdf`.
  Ask the user for the password; do not try to guess it.

## OCR

```bash
pdftoppm -png -r 300 scan.pdf render/scan
for f in render/scan-*.png; do tesseract "$f" "${f%.png}" -l fra+eng pdf txt; done
```

This gives a searchable PDF and a text file per page; merge the PDFs in page order. Name the
languages of the document (`tesseract --list-langs` shows those installed): the default is English
only. OCR misreads short figures most (`11` read as `LL`, `1er` as `Ler`) and can skip those of a
chart: compare every name, figure and date you use with the image, and tell the user that the text
comes from OCR. `pdf_pages.py` works on the searchable PDF, but it finds what was read, errors included.

## Check the result

Render and look at the pages, as in [SKILL.md](../SKILL.md#4-check-the-result) (skip the conversion
step). Then check:

- the page count, with `pdfinfo out.pdf`;
- the text, with `pdftotext out.pdf -`: accents and symbols intact, nothing missing;
- the fonts of a file you created, with `pdffonts out.pdf`: every font except the built-in ones is
  embedded;
- after a merge or a split, that the page totals add up.

## Dependencies

`pypdf`, `pdfplumber`, `pypdfium2`, `reportlab`, `Pillow`, `cryptography` (pip) · Poppler
(`pdftotext`, `pdftoppm`, `pdfimages`) · `qpdf` · `tesseract`. Check them with
`python3 scripts/check_deps.py pdf`.
