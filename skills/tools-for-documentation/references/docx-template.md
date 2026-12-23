# Technical documents, from the template

> Read [docx.md](docx.md) first. `assets/technical-documentation.docx` and a Markdown file give a whole
> document: cover, contents, headers, lists, page numbers. The layout is set: do not redesign it.

Use the template for technical documentation in English that has no template of its own, or when the
user asks for it. Use [the starter](docx.md#creating) for any other look (letters, memos, reports)
and for another language than English. The template is neutral: it has no logo and no company name.

```bash
python3 scripts/fill_template.py assets/technical-documentation.docx content.md -o out.docx
```

It exits with 1 and writes nothing when something cannot be done. Read its warnings, then run the
[checks](docx.md#checks). To change words later, use [replace_text.py](docx.md#replacing-text); for
more, change the Markdown and build again.

## Content

The five entries at the top are required. Images are found from the Markdown file's folder:
`block.png` stands for a PNG or JPEG of yours.

````markdown
---
title: "Driver of the SPI controller"
reference: "UM1234"
type: "User manual"
revision: "Rev 2 - March 2031"
history:
  - {date: "05-Mar-2031", revision: "2", changes: "Added the `STATUS` register."}
---

# Introduction {.front}

What the driver does. Start with [](#start).

# Getting started {#start}

Set `CTRL` **before** the first frame, as [](#diagram) and [](#ports) show[^clock].

[^clock]: The bus clock must be running.

1. Reset the block.
2. Wait for the ready flag:
    - read it twice.

::: note
Useful, but the reader can skip it.
:::

::: caution
A possible mistake and its consequence.
:::

![Block diagram](block.png){#diagram alt="The driver between bus and pins" width=80%}

| Port   | Description | Width |
|:-------|:------------|------:|
| `pclk` | Bus clock.  |     1 |

: Ports of the block {#ports}

::: source
Values of the simulation model.
:::

```c
spi_start(&handle);
```

::: landscape

## Registers

| Offset | Name | Description          |
|--------|------|----------------------|
| 0x00   | CTRL | Starts the transfer. |

: Register map

:::

# Glossary {.appendix}

Terms of [](#start).
````

- `[](#key)` reads "Table 1", "Figure 1", "section 1.1" or "Appendix A": do not write that word
  before it. `[words](#key)` links your words. Write each key as `{#key}`: headings get none alone.
- Quote the values at the top: unquoted, `Y`, `No`, `on` or `true` is refused, `1.10` prints as 1.1
  and ` #` cuts the rest of the line.
- A table may have no caption, and is then not listed. An image needs one. Right-aligned columns
  get the number style. `width` is a share of the text area.

## Limits

- Refused: a numbered list inside another list, a third bullet level, lists numbered with letters, a
  fourth heading level, quotes, math, merged cells, horizontal rules, struck-out text, superscript,
  subscript, an image inside a line or a cell, a web link without text.
- A list item is one paragraph, then lists. A note, caution or source is one paragraph.
- `::: landscape` goes in chapters only. An appendix has no numbered heading and no chapter after.
- HTML tags and comments, and LaTeX commands, are printed as text.
- More than 26 appendices is not supported: the letters run out, with no error.

## Restyle in Word

1. Open `assets/technical-documentation.docx` and change its **styles**: the sample text is dropped, with
   any formatting applied to it by hand.
2. Keep the style names, the sample text and one sample of each section (introduction, chapter,
   landscape, appendix, revision history). The script names what is missing.
3. After changing the margins, also resize the table at the top of the cover, and move the right tab
   stops of the header, footer, contents and list styles.
4. Save from Word: LibreOffice loses the white text of the table headers when it saves.
5. Build the example above with it, run the checks and look at every page. In the repository that
   holds this skill, run its tests too.

To add a logo, in Word: insert it in the empty cell at the top left of the cover.

**Not checked in Word** (only LibreOffice has rendered these files): that Word opens them without a
repair, that a translated Word keeps the style names, and that updating the fields (Ctrl+A, F9)
keeps the headers and "Appendix A" references right. Page numbers come from LibreOffice: F9 corrects
them.
