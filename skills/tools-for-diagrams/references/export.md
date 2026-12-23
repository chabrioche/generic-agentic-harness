# Export to SVG, PNG, or PDF

Turn a finished diagram HTML file into a portable `.svg`, `.png`, or `.pdf` beside it.

## When to export

- The user asks to export, save, convert, or download a diagram as an image, an SVG, or a PDF. A request that names no format gets `.svg` + `.png`; a PDF only when asked.
- The diagram goes into a Markdown page: export the SVG and insert it (see [SKILL.md § 12](../SKILL.md)).

Otherwise do not produce export files. The preview PNG of the render-and-look step goes to a temporary folder.

An export holds **the diagram only**: the first `<svg>` of the page. The page header, cards, and footer stay in the HTML. `export_png.py` and `export_pdf.py` take `--full-page` when the user wants them too.

## Commands

Run them by absolute path, with the user's folder as the working directory, so relative paths resolve there. Never reimplement what a script does, and never edit an exported file: fix the HTML and export again.

```bash
python3 <skill-dir>/scripts/export_svg.py <src.html> [<out.svg>]
python3 <skill-dir>/scripts/export_png.py <src.html> <out.png> [scale]
python3 <skill-dir>/scripts/export_pdf.py <src.html> [<out.pdf>] [--page-size a4|a3|letter]
```

Name the output after the source (`auth-flow.html` → `auth-flow.png`) and write it beside the source, unless the user gives a path.

| Script | Needs | Result |
|---|---|---|
| `export_svg.py` | Python only | Standalone SVG: page CSS carried in, ids prefixed with the file slug (several exports can share one page), accessible `<title>` / `<desc>` kept, no remote font |
| `export_png.py` | A browser | Transparent background, viewBox size × scale |
| `export_pdf.py` | A browser | One vector page, selectable text; the page is the viewBox, or a landscape sheet with 10 mm margins with `--page-size` |

**Browser.** The PNG and PDF scripts use Playwright when Python has it, and otherwise run an installed Chrome, Chromium, or Edge directly. `CHROME_PATH` points to a browser installed elsewhere. `--full-page` needs Playwright. When neither exists the script says so and exits 2: relay the message, offer the SVG, and never install a browser or a package yourself.

All three exit 2 with a message, and write nothing, when the source has no usable diagram.

## PNG size

Pixels = viewBox × scale.

| Destination | Scale | From a 1280×720 viewBox |
|---|---|---|
| Thumbnail, email | 1 | 1280×720 |
| Docs, wiki, slides (default) | 2 | 2560×1440 |
| Print | 3 | 3840×2160 |

For an exact width, use `scale = target width / viewBox width`; fractions work (960 wide at 1200 px is `1.25`). Stay between 1 and 4: outside that range, redraw at another size preset. When the target has another aspect ratio, offer to redraw. Do not pad or crop.

## Tell the user

- An SVG uses the fonts of the machine that shows it, so text widths can shift slightly. For an identical picture everywhere, use the PNG.
- PowerPoint can ignore the CSS inside an SVG. If the picture looks wrong there, use the PNG.
- Pass on any warning a script prints.

## Edge cases

| Situation | Do |
|---|---|
| Several diagrams in the file (`assets/icons.html`) | Ask which one. The scripts take the first. |
| No `<svg>` in the file | Say that it is not a diagram file. Write nothing. |
| Fonts differ from the examples | Expected: the editorial faces are not installed. Never add a web-font link. |
