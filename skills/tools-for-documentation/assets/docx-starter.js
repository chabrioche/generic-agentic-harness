// Starting point for a new Word document, written with docx (npm).
//
// Copy this file to the user's workspace, then replace SETTINGS and content(). Keep the helpers:
// each one avoids a defect that validate.py does not report. Run it with:
//
//   node my-document.js <this skill's directory> output.docx
//
// It builds the document three times: to collect the headings and the reference keys, then to be
// rendered to find their pages, then to write them in the table of contents. Without LibreOffice or
// pdfinfo, the entries have no page numbers.

const PYTHON = process.platform === "win32" ? "python" : "python3";

const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");
const {
  AlignmentType, BookmarkEnd, BookmarkStart, BorderStyle, Document, FootnoteReferenceRun, Footer, Header, HeadingLevel,
  ImageRun, InternalHyperlink, LevelFormat, LineRuleType, Packer, PageBreak, PageNumber, PageOrientation, Paragraph, ShadingType,
  SimpleField, TabStopType, Table, TableCell, TableOfContents, TableRow, TextRun, VerticalAlign, WidthType,
} = require("docx");

// ---------------------------------------------------------------- settings

const SETTINGS = {
  title: "Rapport d'étape",
  author: "Équipe projet",
  language: "fr-FR",                     // spell-checking and hyphenation: the language of the text
  labels: { toc: "Sommaire", figure: "Figure", table: "Tableau", page: "Page", of: "sur",
            section: "section", note: "Note", warning: "Attention",     // "Warning" in English
            colon: "\u00a0: " },        // ": " in English
  numberedHeadings: false,               // true: headings numbered 1, 1.1, 1.1.1
  tocDepth: 3,                           // heading levels in the table of contents: 1 to 3
  font: "Calibri",
  colors: { text: "222222", accent: "1F4E79", muted: "595959", line: "BFBFBF", warning: "B5401D", shade: "F2F4F7" },
  page: { width: 11906, height: 16838 }, // A4, in DXA (1440 = 1 inch). US Letter: 12240 x 15840
  margin: 1418,                          // 2.5 cm
};
const textArea = (width, height) => ({ width: width - 2 * SETTINGS.margin, height: height - 2 * SETTINGS.margin });
const { width: PAGE_WIDTH, height: PAGE_HEIGHT } = SETTINGS.page;
const AREA = { portrait: textArea(PAGE_WIDTH, PAGE_HEIGHT), landscape: textArea(PAGE_HEIGHT, PAGE_WIDTH) };

// ---------------------------------------------------------------- the document

// Strings given to p, lists, table cells, captions and footnotes take `code`, **bold** and
// {ref:key}; a TextRun is taken as it is (use it for literal text). h1, h2, h3 take plain text.
// Keys are set by h1(title, key), caption(kind, text, key) and figure(file, title, alt, share, key).
// Also: code(text), codeFile(file, { from, to }), note(text), warning(text), landscape(() => [...]) and,
// among the rows of a table, { group: "title" }.
function content() {
  return [
    ...cover("Projet Atlas", "21 décembre 2026"),
    toc(), pageBreak(),
    h1("Contexte"),
    p("Le projet réduit les délais de traitement de 25\u00a0% d'ici la fin de l'année."),
    p(["Les délais ont déjà baissé de ", bold("8 jours"), " depuis mars", footnote(1), "."]),
    ...bullets(["Une équipe par région", "Un point chaque semaine"]),
    h2("Étapes"),
    ...numbered(["Recueillir les besoins", "Valider le périmètre"]),
    h1("Coûts"),
    caption("table", "Coût par lot"),
    ...table({
      header: ["Lot", "Description", "Coût (€)"],
      widths: [15, 60, 25],              // shares of the text width
      align: ["left", "left", "right"],  // numbers to the right
      rows: [["A", "Reprise des données", "12\u00a0500"], ["B", "Formation des équipes", "8\u00a0000"]],
    }),
    // ...figure("chart.png", "Évolution des délais", "Courbe : de 40 jours en mars à 32 en décembre"),
    leader("Total", "20\u00a0500\u00a0€"),
  ];
}

// Footnotes by number, used by footnote(n).
const FOOTNOTES = { 1: "Source\u00a0: suivi interne, novembre 2026." };

// ---------------------------------------------------------------- helpers

// What one pass collects. previous is the pass before it: references and the table of contents read
// its labels and headings, which may come later in the document.
let pass;
const newPass = (previous) => ({
  previous, headings: [], labels: new Map(), levels: [0, 0, 0], counters: {}, bookmarks: 0, lists: 0, images: 0,
  area: AREA.portrait, warnings: [],
});

// French: no-break spaces, only in place of spaces that are there.
const UNITS = "bits?|[kMG]bit|[kMG]?B|octets?|[kKMG]?o|cycles?|[kMG]?Hz|[mµnp]?s|min|h|[mcµnk]?m|[kmµ]?g|"
  + "[mµ]?V|[mµn]?A|[mkMµ]?W|[µnp]?F|[kM]?Ω|J|K|°C|°F|dB|ppm|[Ll]";
const UNIT_SPACE = new RegExp(`(\\d) (?=(?:${UNITS})(?![\\p{L}\\d]))`, "gu");
function typography(text) {
  if (!SETTINGS.language.startsWith("fr")) return text;
  return text
    .replace(/ (?=[:;!?%»€])/g, "\u00a0")
    .replace(/« /g, "«\u00a0")
    .replace(/(?<!\d)(\d{1,3}) (?=\d{3}(?!\d))/g, "$1\u00a0") // 12 500
    .replace(UNIT_SPACE, "$1\u00a0");
}

const MARKUP = /(`[^`]+`|\*\*(?:`[^`]*`|[^`])+?\*\*|\{ref:[^{}]+\})/;

// The text that rich() shows, as a string: for alternative texts.
const plain = (text, mono = (code) => code) => text.split(MARKUP).map((part, i) => {
  if (i % 2 === 0) return typography(part);
  if (part[0] === "`") return mono(part.slice(1, -1));
  return part[0] === "*" ? plain(part.slice(2, -2), mono) : lookup(part.slice(5, -1)).text;
}).join("");

function rich(text, options = {}) {
  return text.split(MARKUP).flatMap((part, i) => {
    if (i % 2 === 0) return part ? [new TextRun({ ...options, text: typography(part) })] : [];
    if (part[0] === "`") return [new TextRun({ ...options, text: part.slice(1, -1), font: "Courier New", noProof: true })];
    if (part[0] === "*") return rich(part.slice(2, -2), { ...options, bold: true });
    return [reference(part.slice(5, -1), options)];
  });
}

function lookup(key) {
  if (!pass.previous) return { text: "?" }; // the first pass knows no label yet
  const target = pass.previous.labels.get(key);
  if (!target) throw new Error(`unknown reference key: "${key}"`);
  return target;
}

function reference(key, options) {
  const { anchor, text } = lookup(key);
  if (!anchor) return new TextRun({ ...options, text });
  return new InternalHyperlink({ anchor, children: [new TextRun({ color: SETTINGS.colors.accent, ...options, text })] });
}

function define(key, anchor, text) {
  if (pass.labels.has(key)) throw new Error(`duplicate reference key: "${key}"`);
  pass.labels.set(key, { anchor, text });
}

// BookmarkStart and BookmarkEnd, not Bookmark: docx 9.7 gives every Bookmark the same number.
function bookmark(name, children) {
  const n = ++pass.bookmarks;
  return [new BookmarkStart(name, n), ...children, new BookmarkEnd(n)];
}

const runs = (x, options) => (Array.isArray(x) ? x : [x]).flatMap((v) => (typeof v === "string" ? rich(v, options) : [v]));
const bold = (text) => new TextRun({ text, bold: true });
const footnote = (n) => new FootnoteReferenceRun(n);
const p = (text, options = {}) => new Paragraph({ children: runs(text), ...options });
const pageBreak = () => Object.assign(new Paragraph({ children: [new PageBreak()] }), { isPageBreak: true });

// Code is literal: no markup, no typography. Up to 30 lines stay on one page.
function code(text, file = "code", first = 1) {
  const lines = text.replace(/[\r\n]+$/, "").split(/\r?\n/);
  const fit = Math.floor((pass.area.width - 60) / 102); // Courier New 8.5 pt: 102 DXA per character
  return lines.map((raw, i) => {
    const line = raw.split("\t").reduce((out, part) => out + " ".repeat(4 - (out.length % 4)) + part);
    const long = `${file}, line ${first + i}: too long for the text width (${line.length} characters, ${fit} fit)`;
    if (line.length > fit) pass.warnings.push(long);
    const end = i === lines.length - 1, spacing = { before: i ? 0 : 60, after: end ? 180 : 0 };
    return new Paragraph({ style: "Code", keepNext: lines.length <= 30 && !end, spacing,
      children: [new TextRun({ text: line, noProof: true })] });
  });
}
// Lines of a file, from the one that holds `from` up to the one before that holds `to`.
function codeFile(file, { from, to } = {}) {
  const lines = fs.readFileSync(file, "utf8").replace(/^\uFEFF/, "").split(/\r?\n/);
  const find = (marker, start) => {
    const found = lines.flatMap((line, i) => (i >= start && line.includes(marker) ? [i] : []));
    if (found.length === 1) return found[0];
    throw new Error(`${file}: marker "${marker}" ${found.length ? `is on ${found.length} lines` : "not found"}`);
  };
  const begin = from === undefined ? 0 : find(from, 0);
  const end = to === undefined ? lines.length : find(to, from === undefined ? 0 : begin + 1);
  return code(lines.slice(begin, end).join("\n"), file, begin + 1);
}

const leftBorder = (color) => ({ left: { style: BorderStyle.SINGLE, size: 24, space: 8, color } });
const boxed = (label, text, color) => new Paragraph({ style: "Note", border: leftBorder(color),
  children: [new TextRun({ text: label + SETTINGS.labels.colon, bold: true, color }), ...runs(text)] });
const note = (text) => boxed(SETTINGS.labels.note, text, SETTINGS.colors.accent);
const warning = (text) => boxed(SETTINGS.labels.warning, text, SETTINGS.colors.warning);

// In the array of content(): what make() returns goes on landscape pages.
function landscape(make) {
  if (pass.area === AREA.landscape) throw new Error("landscape() inside landscape()");
  pass.area = AREA.landscape;
  const result = { landscape: make().flat() };
  pass.area = AREA.portrait;
  return result;
}
// Runs of pages of one orientation: none is empty. A change of section needs no page break and no space after a table.
function byOrientation(items) {
  const groups = [];
  for (const item of items) {
    const wide = Boolean(item.landscape);
    if (groups.at(-1)?.wide !== wide) groups.push({ wide, children: [] });
    groups.at(-1).children.push(...(item.landscape ?? [item]));
  }
  const used = groups.filter(({ children }) => children.some((child) => !child.isPageBreak));
  used.forEach(({ children }, i) => {
    while (i > 0 && children[0].isPageBreak) children.shift();
    while (i < used.length - 1 && (children.at(-1).isPageBreak || children.at(-1).isSpacer)) children.pop();
  });
  return used;
}

function heading(level, title, key) {
  const text = typography(title);
  let number = "";
  if (SETTINGS.numberedHeadings) {       // the same number as the list that Word draws
    if (pass.levels.slice(0, level - 1).includes(0)) { // Word and LibreOffice would number it otherwise
      throw new Error(`skipped heading level: h${level} "${title}" needs an h${level - 1} before it`);
    }
    pass.levels[level - 1]++;
    pass.levels.fill(0, level);
    number = pass.levels.slice(0, level).join(".");
  }
  const id = `heading_${pass.headings.length + 1}`; // headingPages looks for this name
  pass.headings.push({ level, text: number ? `${number} ${text}` : text, id });
  if (key) define(key, id, number ? `${SETTINGS.labels.section}\u00a0${number}` : text);
  return new Paragraph({
    heading: HeadingLevel[`HEADING_${level}`],
    ...(number ? { numbering: { reference: "headings", level: level - 1 } } : {}),
    children: bookmark(id, [new TextRun(text)]),
  });
}
const h1 = (text, key) => heading(1, text, key);
const h2 = (text, key) => heading(2, text, key);
const h3 = (text, key) => heading(3, text, key);

const cover = (subtitle, date) => [
  new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun(SETTINGS.title)] }),
  p(subtitle, { style: "Subtitle" }), p(`${SETTINGS.author}, ${date}`, { style: "Muted" }),
];

// The headings come after the table of contents, so its entries are those of the previous pass.
function toc() {
  const entries = (pass.previous?.headings ?? [])
    .filter(({ level }) => level <= SETTINGS.tocDepth)
    .map(({ level, text, id, page }) => ({ title: text, level, href: id, ...(page ? { page } : {}) }));
  const range = `1-${SETTINGS.tocDepth}`;
  return new TableOfContents(SETTINGS.labels.toc, { hyperlink: true, headingStyleRange: range, cachedEntries: entries });
}

const bullets = (items) => items.map((text) => p(text, { style: "ListItem", numbering: { reference: "bullets", level: 0 } }));

// Each call is a new instance: without it, the second list goes on from the first one.
function numbered(items) {
  const instance = ++pass.lists;
  return items.map((text) => p(text, { style: "ListItem", numbering: { reference: "numbers", level: 0, instance } }));
}

// The number is a real field, with its value written in, so it shows before any update.
function caption(kind, text, key) {
  const number = (pass.counters[kind] = (pass.counters[kind] || 0) + 1);
  const label = SETTINGS.labels[kind];
  const field = new SimpleField(`SEQ ${label} \\* ARABIC`, String(number));
  let children = [new TextRun(`${label} `), field, new TextRun(SETTINGS.labels.colon), ...rich(text)];
  if (key) {
    const id = `${kind}_${number}`;
    define(key, id, `${label.toLowerCase()}\u00a0${number}`);
    children = bookmark(id, children);
  }
  // A table caption stays with the table below it.
  return new Paragraph({ style: "Caption", keepNext: kind === "table", children });
}

const fill = (color) => ({ type: ShadingType.CLEAR, color: "auto", fill: color }); // never SOLID: black
// Estimated width in DXA of a word of a header cell (10 pt bold). \x01 precedes each character of code (Courier New).
const wordWidth = (word) => [...word].reduce((sum, c, i, all) =>
  sum + (c === "\x01" ? 0 : all[i - 1] === "\x01" ? 120 : /[Iijlft.,:;'|!()[\]]/.test(c) ? 70 : /[mwMW@%]/.test(c) ? 170 : /\p{Lu}/u.test(c) ? 130 : 105), 0);

// A row is a list of cells, or { group: "title" }: one cell across the table, kept with the next row.
function table({ header, widths, align = [], rows }) {
  const { width } = pass.area, total = widths.reduce((a, b) => a + b, 0);
  const columns = widths.map((w) => Math.floor((w / total) * width));
  columns[columns.length - 1] += width - columns.reduce((a, b) => a + b, 0);
  header.forEach((text, i) => {
    if (typeof text !== "string") return;    // a TextRun is not measured
    const words = plain(text, (code) => code.replace(/[^ \t\n-]/g, "\x01$&")).split(/[ \t\n-]+/);
    const word = words.find((w) => wordWidth(w) > columns[i] - 200); // 200: cell margins
    if (word) pass.warnings.push(`table: the header word "${word.replaceAll("\x01", "")}" is probably wider than its column`);
  });
  const line = { style: BorderStyle.SINGLE, size: 4, color: SETTINGS.colors.line };
  const none = { style: BorderStyle.NONE, size: 0, color: "auto" };
  const short = rows.length <= 9;        // kept on one page, with its caption
  const row = (cells, isHeader, keepNext) =>
    new TableRow({
      ...(isHeader ? { tableHeader: true } : {}), // repeated at the top of each page
      cantSplit: true,                   // a row is not cut between two pages
      children: cells.group !== undefined ? [new TableCell({
        columnSpan: columns.length, width: { size: width, type: WidthType.DXA }, shading: fill(SETTINGS.colors.shade),
        children: [new Paragraph({ style: "TableText", keepNext: true, children: runs(cells.group, { bold: true }) })],
      })] : cells.map((text, i) => new TableCell({
        width: { size: columns[i], type: WidthType.DXA },
        verticalAlign: isHeader ? VerticalAlign.BOTTOM : VerticalAlign.TOP,
        ...(isHeader ? { shading: fill(SETTINGS.colors.accent) } : {}),
        children: [new Paragraph({
          style: "TableText", keepNext,
          alignment: { left: AlignmentType.LEFT, right: AlignmentType.RIGHT, center: AlignmentType.CENTER }[align[i] || "left"],
          children: runs(text, isHeader ? { bold: true, color: "FFFFFF" } : {}),
        })],
      })),
    });
  const below = new Paragraph({ spacing: { before: 0, after: 0, line: 200, lineRule: LineRuleType.EXACT } });
  return [new Table({
    width: { size: width, type: WidthType.DXA }, columnWidths: columns,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    borders: { top: line, bottom: line, left: none, right: none, insideHorizontal: line, insideVertical: none },
    rows: [row(header, true, true), ...rows.map((cells, i) => row(cells, false, short && i < rows.length - 1))],
  }), Object.assign(below, { isSpacer: true })]; // space below
}

// PNG or JPEG, scaled to fit the text area. alt describes the picture for a screen reader.
function figure(file, title, alt, share = 1, key) {
  const data = fs.readFileSync(file);
  const { type, width, height } = imageSize(data, file);
  const maxWidth = (pass.area.width / 15) * share;       // 15 DXA = 1 pixel at 96 dpi
  const maxHeight = (pass.area.height / 15) * 0.8;
  const scale = Math.min(maxWidth / width, maxHeight / height, 1);
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({
        type, data,
        transformation: { width: Math.round(width * scale), height: Math.round(height * scale) },
        // id: docx 9.7 gives every image the number 1, and Word expects different ones.
        altText: { id: String(++pass.images), name: plain(title), title: plain(title), description: plain(alt) },
      })],
    }),
    caption("figure", title, key),
  ];
}

function imageSize(data, file) {
  if (data.toString("latin1", 1, 4) === "PNG") {
    return { type: "png", width: data.readUInt32BE(16), height: data.readUInt32BE(20) };
  }
  if (data[0] === 0xff && data[1] === 0xd8) {
    for (let i = 2; i + 9 < data.length; i += 2 + data.readUInt16BE(i + 2)) {
      while (data[i + 1] === 0xff) i++;
      const m = data[i + 1];
      if (m >= 0xc0 && m <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(m)) {
        return { type: "jpg", width: data.readUInt16BE(i + 7), height: data.readUInt16BE(i + 5) };
      }
    }
  }
  throw new Error(`${file}: not a PNG or JPEG image`);
}

// "Total ........ 20 500 €": a tab stop, which LibreOffice draws too (it ignores PositionalTab).
const leader = (left, right) =>
  p(`${left}\t${right}`, { tabStops: [{ type: TabStopType.RIGHT, position: pass.area.width, leader: "dot" }] });

// ---------------------------------------------------------------- styles

function buildDocument(previous) {
  pass = newPass(previous);
  const { font, colors, labels } = SETTINGS;
  const headingStyle = (size, before, after) => ({ run: { font, size, bold: true, color: colors.accent },
    paragraph: { spacing: { before, after }, keepNext: true, keepLines: true },
  });
  const style = (id, name, runOptions, paragraph) =>
    ({ id, name, basedOn: "Normal", quickFormat: true, run: { font, ...runOptions }, paragraph });
  const indent = { left: 567, hanging: 283 };
  const listLevel = (format, text) => ({ level: 0, format, text, alignment: AlignmentType.LEFT,
    style: { paragraph: { indent } } });
  const tocStyle = (level) => style(`TOC${level}`, `toc ${level}`, {},
    { spacing: { before: level === 1 ? 80 : 0, after: 40 }, indent: { left: (level - 1) * 284 } });

  const document = new Document({
    title: SETTINGS.title, creator: SETTINGS.author,
    styles: {
      default: {
        document: {
          run: { font, size: 22, color: colors.text, language: { value: SETTINGS.language } },
          // lineRule "auto" is needed: without it, LibreOffice crops images to one line.
          paragraph: { spacing: { after: 120, line: 264, lineRule: "auto" } },
        },
        title: headingStyle(56, 0, 120),
        heading1: headingStyle(32, 360, 120),
        heading2: headingStyle(26, 240, 80),
        heading3: headingStyle(23, 200, 60),
        footnoteText: { run: { font, size: 18 }, paragraph: { spacing: { after: 40 } } },
      },
      paragraphStyles: [
        style("Subtitle", "Subtitle", { size: 30, color: colors.muted }, { spacing: { after: 80 } }),
        style("Muted", "Muted", { size: 20, color: colors.muted }, { spacing: { after: 480 } }),
        style("PageNumber", "Page Number Line", { size: 18, color: colors.muted }, { spacing: { after: 0 } }),
        style("Caption", "caption", { size: 19, italics: true, color: colors.muted }, { spacing: { before: 120, after: 120 } }),
        style("ListItem", "List Item", {}, { spacing: { after: 60 } }),
        style("TableText", "Table Text", { size: 20 }, { spacing: { before: 0, after: 0 } }),
        style("Code", "Code", { font: "Courier New", size: 17 }, { shading: fill(colors.shade), keepLines: true,
          spacing: { line: 240, lineRule: "auto" }, indent: { left: 60 } }),
        style("Note", "Note", {}, { spacing: { before: 120, after: 180 }, indent: { left: 200 }, keepLines: true }),
        tocStyle(1), tocStyle(2), tocStyle(3),
      ],
    },
    numbering: {
      config: [
        { reference: "headings", levels: ["%1", "%1.%2", "%1.%2.%3"].map((text, level) => ({
          level, format: LevelFormat.DECIMAL, text, alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 567 + 142 * level, hanging: 567 + 142 * level } } },
        })) },
        { reference: "bullets", levels: [listLevel(LevelFormat.BULLET, "•")] },
        { reference: "numbers", levels: [listLevel(LevelFormat.DECIMAL, "%1.")] },
      ],
    },
    footnotes: Object.fromEntries(Object.entries(FOOTNOTES).map(([n, text]) =>
      [n, { children: [p(text, { style: "FootnoteText" })] }])),
    sections: byOrientation(content().flat()).map(({ wide, children }, i) => ({
      properties: {
        titlePage: i === 0,              // no header or footer on the first page of the document
        page: {
          size: { ...SETTINGS.page, ...(wide ? { orientation: PageOrientation.LANDSCAPE } : {}) },
          margin: { top: SETTINGS.margin, bottom: SETTINGS.margin, left: SETTINGS.margin, right: SETTINGS.margin },
        },
      },
      headers: { default: new Header({ children: [p(SETTINGS.title, { style: "Muted" })] }) },
      // Sized by the style: LibreOffice ignores the run's size on fields.
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, style: "PageNumber",
        children: [new TextRun({ children: [`${labels.page} `, PageNumber.CURRENT, ` ${labels.of} `,
          PageNumber.TOTAL_PAGES] })] })] }) },
      children,
    })),
  });
  return { document, pass };
}

// ---------------------------------------------------------------- build

// Pages of the headings: LibreOffice exports each bookmark as a named destination of the PDF. This
// is exact, where a search for the text of the headings would also find it elsewhere.
function headingPages(skillDir, docx, dir, headings) {
  try {
    const filter = 'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}';
    execFileSync(PYTHON, [path.join(skillDir, "scripts/office/soffice.py"),
      "--headless", "--convert-to", filter, "--outdir", dir, docx], { stdio: "ignore", timeout: 120000 });
    const list = execFileSync("pdfinfo", ["-dests", docx.replace(/\.docx$/, ".pdf")], { encoding: "utf8" });
    const found = {};                    // lines such as:   4 [ XYZ   71  769 null ] "heading5F1"
    for (const [, page, n] of list.matchAll(/^\s*(\d+) \[.*\] "heading(?:_|5F)(\d+)"/gm)) found[n] = Number(page);
    if (headings.some((_, i) => !found[i + 1])) throw new Error("some headings were not found in the PDF");
    return headings.map((h, i) => ({ ...h, page: found[i + 1] }));
  } catch (error) {
    console.warn(`No page numbers in the table of contents: ${error.message.split("\n")[0]}`);
    return headings.map((h) => ({ ...h }));
  }
}

// Word has refused a file with folder entries in its ZIP when opened through a co-editing service.
function dropFolderEntries(file) {
  const code = `import os, sys, zipfile
src = sys.argv[1]
with zipfile.ZipFile(src) as a, zipfile.ZipFile(src + ".tmp", "w", zipfile.ZIP_DEFLATED) as b:
    for i in a.infolist():
        if not i.is_dir():
            b.writestr(i.filename, a.read(i))
os.replace(src + ".tmp", src)`;
  execFileSync(PYTHON, ["-c", code, file]);
}

async function main() {
  const [skillDir, output] = process.argv.slice(2);
  if (!skillDir || !output) throw new Error("usage: node my-document.js <skill directory> output.docx");
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "docx-"));
  try {
    const draft = path.join(dir, "draft.docx");
    const first = buildDocument().pass;
    // The draft has every entry, with a page number of the usual width, so that the pages do not shift.
    const second = buildDocument({ ...first, headings: first.headings.map((h) => ({ ...h, page: 88 })) });
    fs.writeFileSync(draft, await Packer.toBuffer(second.document));
    const headings = headingPages(skillDir, draft, dir, second.pass.headings);
    const final = buildDocument({ ...second.pass, headings });
    fs.writeFileSync(output, await Packer.toBuffer(final.document));
    for (const text of new Set(final.pass.warnings)) console.warn(`Warning: ${text}`);
    dropFolderEntries(output);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  console.log(`Wrote ${output}`);
}

main().catch((error) => { console.error(error.message); process.exit(1); });
