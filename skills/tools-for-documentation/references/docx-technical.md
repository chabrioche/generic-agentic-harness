# Manuals and long technical documents

> Read [docx.md](docx.md) first. This page adds what `assets/docx-starter.js` does for a manual, a
> specification or a datasheet. [The technical documentation template](docx-template.md)
> can replace the starter: its guide says which to choose.

## Helpers

```js
// SETTINGS: numberedHeadings: true, tocDepth: 2
function content() {
  return [
    toc(), pageBreak(),
    h1("Integration", "integ"),
    p("Set `CTRL` **before** the first frame (see {ref:regs} and {ref:ports})."),
    warning("Do not write `CTRL` while `BUSY` is 1."),
    ...codeFile("src/driver.c", { from: "void spi_start", to: "void spi_stop" }),
    ...code("set_max_delay -datapath_only 4.0"),
    landscape(() => [                       // no spread: one item of the array
      h2("Registers", "regs"),
      caption("table", "Ports", "ports"),
      ...table({ header: ["Port", "Width", "Role"], widths: [2, 1, 6],
        rows: [{ group: "Clock and reset" }, ["`pclk`", "1", "Bus clock."]] }),
    ]),
  ];
}
```

- **Inline markup** (`` `code` ``, `**bold**`, `{ref:key}`) works in `p`, lists, cells, captions,
  footnotes, notes and warnings. Headings take plain text. For a
  literal `**`, pass a `TextRun`.
- **References:** give a key to `h1`/`h2`/`h3`, `caption` or `figure(file, title, alt, share, key)`.
  `{ref:key}` becomes a link reading "section 2.1", "figure 3" or "table 1"; without numbered
  headings, the heading title. An unknown or duplicate key stops the build.
- **Code** is literal. `codeFile` keeps the lines from the one holding `from` (included) to the one
  holding `to` (excluded); each marker must be on exactly one line (`to`: one line after `from`), so
  the document follows the source. Up to 30 lines stay on one page. Fix a "too long" warning in the
  source, or move the block to a landscape section.
- **`note(text)`, `warning(text)`:** one paragraph. Keep them rare, or they are not read.
- **Tables:** `{ group: "…" }` is a title row across the table. Up to 9 rows, a table stays on one
  page with its caption; a longer one repeats its header.
- **French** (`language: "fr-…"`): no-break spaces replace your spaces; write the spaces.
- **Labels** ("Note", "Warning", "section"…) are in `SETTINGS.labels`: set them in the language of
  the text.

## Pages

- Do not start every chapter on a new page: it leaves pages nearly empty. Break before a chapter only
  where the render shows a heading stranded at the foot of a page.
- When a header word is cut, or the build warns that it is wider than its column, widen the column
  (take the share from a text column) instead of shortening or cutting the word.
- Wide content (register maps, port tables with many columns, long code lines, wide diagrams) goes
  in `landscape(() => [...])`, which starts and ends its own pages.
- Check the printed size of the text inside images: font size in px × printed width in points ÷ image
  width in px, at least 6 pt. The portrait A4 text area is 454 pt wide, the landscape one 700 pt. A
  10 px label in a 1200 px image prints at 3.8 pt in portrait: redraw it narrower or with larger text.
- References and their numbers are computed when the file is built: they do not follow headings or
  figures that the reader adds or moves in Word. Change the script and build again.
