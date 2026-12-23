# Output spec — format × size × detail × audience

Four dials decide what a diagram becomes. Set them **before** redrawing — they change the deliverable, layout, type ramp, node count, and wording, so retrofitting them afterwards means redrawing.

| Dial | Question it answers | Default |
|---|---|---|
| **Format** | Where does this file land? | `html` |
| **Size** | How big is the canvas, and how far away is the reader? | `doc-inline` |
| **Detail level** | Reproduce every element, or compress it? | `balanced` |
| **Audience** | How technical should the wording be? | `mixed` |

Infer choices that are clear from the request (for example, "for my deck" implies a slide preset). Ask one concise question for anything material that remains ambiguous. If the user does not care, use the defaults above and say which ones you used.

---

## 1. Format

| Format | Deliverable | Keeps | Drops |
|---|---|---|---|
| `html` | self-contained `.html` (default) | header, diagram, summary cards, footer | nothing |
| `svg` | `.svg` next to the source | the `<svg>` node, vector text | editorial wrapper; fonts substitute in offline tools |
| `png` | `.png` at `device_scale_factor` | pixels exactly as the browser renders them | vector editability |
| `pdf` | `.pdf` vector document (`export_pdf.py`) | crisp vector paths, selectable text, dark/light background | interactivity |
| `html+png` | both | — | — |

Always generate the HTML first — `svg` and `png` are produced *from* it via [`export.md`](export.md). Never hand-author an SVG file directly; the HTML is the source of truth and the only artifact the taste gate (SKILL.md §9) is written against.

Pick by destination:

| Destination | Format | Size preset |
|---|---|---|
| README or other Markdown page | `html` as the source + `svg` inserted in the page (SKILL.md §12) | `doc-inline` |
| Blog post, docs site that renders HTML | `html` (embed) or `png` | `doc-inline` |
| Keynote / PowerPoint / Google Slides | `png` @2 | `slide-16x9` |
| Figma / Illustrator / further editing | `svg` | `fit` |
| Printed handout, PDF deck | `png` @3 | `print-a4-landscape` |
| Confluence / Notion / internal wiki | `png` @2 | `doc-wide` |
| Portrait page of a Word or PDF document | `png` @3 | `doc-a4-portrait` |
| Wide diagram on a landscape page of such a document | `png` @3 | `print-a4-landscape`, or the type's own canvas up to 1280px |

---

## 2. Size

The preset sets the SVG `viewBox`. Every value below is divisible by 4, so the grid rule in SKILL.md §7 still holds.

For the `doc-*` presets, the width is fixed and the height is a maximum: end the `viewBox` 20 to 24px below the legend instead of leaving an empty band. Slides and print sheets keep their full frame.

| Preset | viewBox | Aspect | PNG @2 | Type ramp | Use |
|---|---|---|---|---|---|
| `doc-inline` (default) | `0 0 960 600` or shorter | up to 8:5 | 1920 wide | standard | Body-width diagram in a post or README |
| `doc-wide` | `0 0 1280 720` or shorter | up to 16:9 | 2560 wide | standard | Full-width docs, wiki pages |
| `doc-a4-portrait` | `0 0 784 960` or shorter | up to 49:60 | @3 → 2352 wide | print, tags 11px | Portrait A4 page of a Word or PDF document |
| `slide-16x9` | `0 0 1280 720` | 16:9 | 2560×1440 | presentation | Deck slide, projected |
| `slide-4x3` | `0 0 1024 768` | 4:3 | 2048×1536 | presentation | Legacy deck templates |
| `print-a4-landscape` | `0 0 1120 792` | ~1.41:1 | @3 → 3360×2376 | print | A4 landscape, ~10mm margins at 96dpi |
| `print-a3-landscape` | `0 0 1584 1120` | ~1.41:1 | @3 → 4752×3360 | print | A3 landscape, ~10mm margins at 96dpi |
| `print-letter-landscape` | `0 0 1056 816` | ~1.29:1 | @3 → 3168×2448 | print | US Letter landscape |
| `fit` | derived from content | any | @2 | standard | Vector hand-off; no fixed frame |

### On a page of a document

Printed pt = font px × printed width in pt ÷ viewBox width; keep it at 6 or more.
A portrait A4 text area is 16cm (454pt): 11px at 784 prints at 6.4pt. Inside the
margins, 704px are usable, for example 3 columns of 192 with 64px gaps. Register
maps, long processes and wide git graphs need a landscape page (24.7cm, 700pt);
above 1160px wide, keep all their text but bare numbers at 11px.

### Holding the canvas on a narrow screen

The SVG keeps its readable width on a phone instead of shrinking into it, so
`min-width` is **the viewBox width of the preset in use** — not a fixed number.
Pin it lower and the whole drawing scales down and takes the type ramp with it:
a 14px node name on a `doc-wide` 1280 viewBox pinned at 900 draws at 9.8px,
under the 10px minimum. `scripts/self_check.py` reports a wrong `min-width`.

A canvas that wide has to scroll somewhere. Put it in a wrapper that scrolls on
its own, or the document scrolls sideways and the right-hand nodes are gone
unless the reader thinks to look for them:

```html
<div class="diagram-container">
  <svg viewBox="0 0 960 600" …> … </svg>
</div>
```

```css
.diagram-container { width: 100%; overflow-x: auto; }
svg { width: 100%; min-width: 960px; display: block; }
```

Two shapes need extra care. A centred grid or flex item sizes itself to the
SVG's max-content width, so the wrapper's `width: 100%` resolves against the
wide item and never scrolls — give that item `max-width: 100%; min-width: 0`.
And when an ancestor is `overflow: hidden` (window chrome, a clipped card), the
SVG is cut off instead of scrolled: no scrollbar, no page overflow, and a
page-overflow check reports the file clean because the content was destroyed
rather than spilled. The wrapper has to sit **inside** that ancestor.

Paper has no scrollbar, so on a sheet the same wrapper clips instead of
scrolls. Release both in print and let the drawing scale to fit — smaller but
whole beats sharp but cut off. The rule has to come **after** the `svg` rule,
because a media query adds no specificity and a later plain rule would win:

```css
@media print {
  .diagram-container { overflow-x: visible; }
  svg { min-width: 0; }
}
```

Check it by hand: load the file at a 390px-wide viewport and confirm the page itself does not scroll sideways, the diagram scrolls inside its own wrapper, and `min-width` equals the viewBox width.

### Deriving `fit`

Round the content bounding box **up** to the next multiple of 4, then add the fixed chrome: 40px outer margin on every side, plus 60px at the bottom for the legend strip. Never let the content touch the viewBox edge.

### Type ramp per size class

Node names shrink relative to the canvas as it grows — resist that. Scale the ramp with the preset so a projected slide stays readable from the back row.

| Role | standard | presentation | print |
|---|---|---|---|
| Title (Instrument Serif) | 28 | 40 | 32 |
| Node name (Geist 600) | 14 | 18 | 14 |
| Sublabel (Geist Mono) | 11 | 14 | 11 |
| Arrow label (Geist Mono) | 11 | 14 | 11 |
| Eyebrow / tag (Geist Mono) | 10 | 12 | 10 |
| Node box min height | 48 | 64 | 48 |
| Min gap between nodes | 24 | 40 | 24 |

`doc-a4-portrait` is the exception to the print ramp: eyebrows, tags and other
10px annotation go to 11px.

**No text goes under 10px**, except a number alone such as a bit position (9px). `scripts/self_check.py` checks it. When a text does not fit, widen the box, wrap the text, or shorten the words; never shrink the type.

The families named in these tables are the default skin's. Under a custom skin, read them as the `title`, `node-name`, `sublabel`, `arrow-label`, and `eyebrow` roles from [`style-guide.md`](style-guide.md); type references write those roles as `{node-name}` and so on.

Every `font-size` is one of the role values above for the preset in use, or one of these named exceptions:

| Exception | Font | Sizes |
|---|---|---|
| Dense annotation: legend keys, axis ticks, source lines, in-box tags | Geist Mono or Geist regular | 10 to 11 |
| Bit positions and other bare numbers on a scale | Geist Mono | 9 |
| Name inside a crowded cell or lane (matrix header, swimlane step) | Geist 600 | 10 to 13 |
| Group, entity, or state heading | Geist 600 | 16 |
| Decorative watermark numerals at or under 0.08 opacity | any | any |

An exception is bound to the font beside it, weight included: Geist at 600 or heavier is the node-name voice, lighter Geist is annotation. So a Geist 600 node name cannot borrow the dense-annotation range, and a Geist Mono tick cannot borrow the 16 reserved for headings.

Anything else is a bug in the diagram, not a new size. The one standing carve-out is the closed inventory below.

### Safe areas

- **All presets:** 40px outer margin; legend strip is the bottom 60px and nothing else lives there.
- **`slide-*`:** keep the bottom 80px clear if the deck template has a footer bar; ask if unsure.

---

## 3. Detail level

How much of the source survives. This is a *count* dial — it governs how many elements make it through, not how they're worded (that's §4).

| Level | Nodes | Edges | Sublabels | What survives |
|---|---|---|---|---|
| `faithful` | ≤24, zoned | ≤32 | every port, protocol, version | Every distinct component in the source. Only exact duplicates merge. |
| `balanced` (default) | ≤9 | ≤12 | technical sublabel on ≤4 nodes | Components that carry the story; leaf clusters collapse to one node each. |
| `simplified` | ≤7 | ≤9 | none | Capabilities and their sequence. Infrastructure disappears. |

`balanced` and `simplified` sit inside the standard complexity budget (SKILL.md §7). **`faithful` deliberately exceeds it**, so use it only when the user explicitly asks for every element, or for everything on one page. It comes with conditions:

1. **Zoning is mandatory.** Above 9 nodes, every node belongs to a labeled zone (2–4 zones, hairline-bordered, `paper-2` fill, mono uppercase zone label at top-left). An unzoned 20-node diagram is a wiring diagram, not a schematic.
2. **Connector rules don't relax.** The six SKILL.md §6 rules still apply at 24 nodes. If you can't route it without overlaps, you're over the real ceiling — split.
3. **Above 24 nodes, split.** Produce an overview (zones as nodes, `balanced` grammar) plus one detail diagram per zone. Name them `<base>-overview.html`, `<base>-<zone>.html`. Never ship a 40-node single canvas.
4. **Accent stays at 2.** More nodes never buys more focal elements.

### Degrade ladder

When the source has more than the level allows, cut in this order and stop as soon as you're under budget. Never cut ad hoc.

1. **Decorative cells** — sticky notes, free-floating text, title blocks, watermarks, the source's own legend. (Notes worth keeping become annotation callouts — max 2, see [primitive-annotation.md](primitive-annotation.md).)
2. **Exact duplicates** — N identical workers/replicas/shards become one node labeled `Worker ×N`.
3. **Leaf clusters** — a container whose children are all leaves collapses to the container: `Core Services` replaces its three boxes. The extractor lists these under *collapsible groups*.
4. **Degree-1 sinks that don't change the story** — a monitoring hook, a log bucket, an archive tier.
5. **Cross-cutting infrastructure** — logging, metrics, secrets, CI. At `simplified` these go without asking; at `balanced` keep at most one, and only if the diagram is about it.
6. **Still over?** Split into overview + detail. Splitting beats shrinking.

Anything cut in steps 2–6 goes in the fidelity ledger (§5). Step 1 doesn't need reporting.

---

## 4. Audience level

Independent of the detail dial: the same 12 nodes get named differently for a platform team than for a steering committee. Detail sets *how many*; audience sets *what they're called*.

| Audience | Node names | Sublabels | Edge labels | Never |
|---|---|---|---|---|
| `engineer` | exact service / component names | protocol, port, version, image tag | `POST /v2/orders`, `SQL`, `gRPC` | Vague verbs like "connects to" |
| `mixed` (default) | component names, expanded acronyms | technology only where it changes a decision | plain verbs — `verifies`, `writes`, `notifies` | Ports, versions, internal codenames |
| `executive` | capabilities and outcomes | none | business verbs — `approves`, `pays out` | Vendor names, infrastructure, protocols |

Worked example — the same node through all three:

| Audience | Node name | Sublabel |
|---|---|---|
| `engineer` | `Auth Service` | `JWT · RS256 · :8443` |
| `mixed` | `Auth Service` | `token check` |
| `executive` | `Sign-in` | — |

Two rules that hold at every audience level:

- **Never invent detail to fill a slot.** If an input names `svc-04` but provides no explanation, keep the identifier and ask rather than guessing a business name.
- **Keep the source's vocabulary for proper nouns.** Renaming `Kafka` to `Message Bus` is fine at `executive`; renaming it to `Event Grid` (a different product) is a factual error.

---

## 5. Fidelity ledger

Any time output is smaller than input — every `balanced` and `simplified` run, and most `faithful` ones — report what you cut, in chat, after the file path. Short and specific:

```
Detail: balanced · 18 source nodes → 9 drawn
Merged:  worker-01..06 → "Ingest Worker ×6"
Collapsed: "Observability" group (Grafana, Loki, Tempo) → one node
Dropped: 2 sticky notes, CI pipeline (cross-cutting)
Kept in full: the request path (Client → Gateway → Orders → Postgres)
```

The reader of the diagram can't see what's missing. The person who asked for it needs to.

---

## 6. Checklist

Run alongside the SKILL.md §9 taste gate.

- [ ] All four dials set — explicitly requested, inferred from the destination, or defaulted and stated?
- [ ] `viewBox` matches the size preset, values divisible by 4, and no empty band above or below the drawing?
- [ ] `min-width` equals the preset's viewBox width, and the SVG sits in a local `overflow-x: auto` wrapper (inside any `overflow: hidden` ancestor)?
- [ ] `@media print` releases `min-width` and `overflow-x`, placed after the `svg` rule?
- [ ] Type ramp matches the size class — not the standard ramp on a slide?
- [ ] 40px outer margin honoured?
- [ ] Node count inside the detail level's ceiling?
- [ ] `faithful` above 9 nodes → zoned, and split above 24?
- [ ] Node names, sublabels, and edge labels all at the same audience level?
- [ ] Fidelity ledger reported for anything cut?
- [ ] Diagram `<svg>` has `role="img"`, resolving `aria-labelledby`, a non-empty first-child `<title>`, a non-empty `<desc>`, and per-diagram/variant prefixed IDs?
- [ ] Requested non-HTML formats produced via [`export.md`](export.md), not hand-authored?
