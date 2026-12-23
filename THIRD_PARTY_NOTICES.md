# Credits and third-party notices

The [MIT license](LICENSE) of this repository covers its original content only. The content below
keeps its own terms.

## methods-for-memory

Author: [chabrioche](https://github.com/chabrioche)

`skills/methods-for-memory` is original content, under the MIT License (see [`LICENSE.txt`](skills/methods-for-memory/LICENSE.txt)).

## tools-for-documentation

Author: [Anthropic](https://github.com/anthropics/skills), adapted by chabrioche

`skills/tools-for-documentation` merges the `docx`, `pptx`, `xlsx` and `pdf` skills of [anthropics/skills](https://github.com/anthropics/skills) (commit c82f95b) by Anthropic, under the Apache License 2.0 (see [`LICENSE.txt`](skills/tools-for-documentation/LICENSE.txt)). Its other sources, Adobe and python-docx (Steve Canny), are in its [`THIRD_PARTY_LICENSES.md`](skills/tools-for-documentation/THIRD_PARTY_LICENSES.md). Changes made here:

- one skill instead of four: a short `SKILL.md` with the common rules, one guide per format in `references/`, and a single copy of the scripts the formats share;
- the PDF guide was rewritten, and `convert_pdf_to_images.py` renders with `pypdfium2`;
- `check_deps.py`, `check_layout.py` and `docx-starter.js` were added, and the Word guide was reorganized;
- for technical manuals, `docx-starter.js` has inline code and bold, French no-break spaces, numbered headings, cross-references, code listings and file extracts, note and warning boxes, landscape sections, and tables with group rows that stay on one page when short (guide: `references/docx-technical.md`);
- `merge_runs.py` also processes headers, footers and notes, and `comment.py` can attach a comment to a passage;
- `replace_text.py` (change words without touching the layout), `compare_layout.py` (what changed between two versions) and `pdf_pages.py` (pages to look at, page of a quote) were added;
- the PDF guide adapts ideas of `adobe-document-review`, from [adobe/skills](https://github.com/adobe/skills) (commit ea723eb), also under the Apache License 2.0;
- `apply_theme.js` repairs the table cells that pptxgenjs writes wrongly, `validate.py` finds elements that are out of place in slides, `accept_changes.py` checks its result, and LibreOffice is found on macOS;
- `fill_template.py` (build a Word document from a template and a Markdown file), the template `assets/technical-documentation.docx` and its guide `references/docx-template.md` were added. The base of the template's theme file comes from the default template of python-docx (MIT, Copyright (c) 2013 Steve Canny);
- each modified file says so at its top. The other scripts are unchanged and keep their names, so that they can be compared with the original.

## tools-for-diagrams

Author: [Cathryn Lavery](https://github.com/cathrynlavery/diagram-design), adapted by chabrioche

`skills/tools-for-diagrams` (called `diagram-design` upstream) comes from [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design) (commit ff5f21a) by Cathryn Lavery, under the MIT License (see [`LICENSE.txt`](skills/tools-for-diagrams/LICENSE.txt)). Its icons come from Tabler Icons (Paweł Kuna, MIT), Simple Icons (CC0), Devicon (konpa, MIT) and log-z/logos (log-Z, MIT): see its [`THIRD_PARTY_LICENSES.md`](skills/tools-for-diagrams/THIRD_PARTY_LICENSES.md). Changes made here: its frontmatter was reduced to `name` and `description`, and it was trimmed for technical documentation. It keeps 18 of the original diagram types (architecture, flows, data models and code), the draw.io, Mermaid and PlantUML importers, and the export helpers, and adds 8 types for hardware / RTL IP documentation (IP block diagram, timing diagram, register map, memory map, clock and reset domains, pipeline, datapath, logic schematic), a logic symbol library (gates, latches, flip-flops) with a gallery, an RTL FSM variant of the state machine, and a WaveDrom importer, for 26 types in all. A `doc-a4-portrait` size preset keeps a diagram readable on a portrait A4 page of a document. Charts, business and specialised types, animation, interactive and decorative variants, brand presets, onboarding and five icons without a known license were removed. Diagrams use system font stacks instead of Google Fonts, so they render with no network access. Text is larger, the checkers cover more defects (`readability.py` was added), and the PNG and PDF exports also work with an installed browser (`browser.py`).
