# Layout grid, per-type budgets, page layout, and summary cards

Routed from SKILL.md §7 and §8. SKILL.md keeps the grid rule in one line, the universal complexity limits, and the split rule. This file holds the full grid table, every per-type budget row, the page layout, and the summary card pattern.

## Layout & Spacing

### 4px grid

**Structural geometry, divisible by 4:** node origins, widths, heights, gaps, padding. Off-grid by design: type sizes (role ramp in `references/output-spec.md`), radii, data-derived positions, text baselines, arrow markers, `.5` offsets that keep 1px strokes crisp, stroke widths, opacity, and the 22×22 dot-pattern.

| Category | Allowed values |
|---|---|
| Node width / height | 80, 96, 112, 120, 128, 140, 144, 160, 180, 200, 240, 320 |
| Gap between nodes | 20, 24, 32, 40, 48 |
| Padding inside boxes | 8, 12, 16 |
| Border radius | 4, 6, 8 |

### Complexity budget (per diagram)

This table is the only place that sets limits. Read your type's row; a number it does not give comes from the first row. Where another file states a limit, this table wins. A semantic pattern's own budget in [semantic-patterns.md](semantic-patterns.md) can only tighten a row.

A few types go past 9 nodes or 12 arrows because their parts are read along an axis or a grid, not as a web of boxes: dependency, timing, register map, memory map, pipeline, datapath, logic schematic, git graph. Every type keeps 2 coral elements and 2 annotation callouts at most.

| Type and what is counted | Limit |
|---|---|
| Any type without its own number: nodes / arrows / coral elements / annotation callouts | 9 / 12 / 2 / 2 |
| Max unique components / relationships / ledger entries (architecture delta) | 8 / 10 / 8 |
| Max admin bands / traffic scopes / nodes (architecture containment) | 2 / 4 / 8 |
| Max lifelines (sequence) | 5 |
| Max combined fragments (sequence) | 1 (default); 2 only if each is single-region `opt`/`loop` |
| Max `alt` regions (sequence) | 2 |
| Max fragment nesting (sequence) | 1 |
| Max lanes (swimlane) | 5, at least 2 |
| Max lanes / commits / coral (git graph) | 5 / 16 / 2 |
| Max entities (ER) | 8 |
| Max nesting levels (nested) | 6 |
| Max depth / nodes per level (tree) | 4 / 5 |
| Max layers (layer stack) | 6 |
| Max zones / nodes / paths (deployment) | 3 / 6 / 8, 9 artifacts |
| Max nodes / edges (dependency) | 9 / 14, 4 ranks, 1 cycle |
| Max classes / relationships (UML class) | 7 / 8, 5 members per compartment |
| Max tables / columns / FKs (db schema) | 5 / 8 shown / 6 |
| Max sub-blocks / boundary ports / internal connectors (IP block) | 6 / 10 (a bus counts as one) / 8 |
| Max signals / cycles / causality arrows (timing) | 8 (clock included) / 16 / 3 |
| Max registers / cells per register (register map) | 6 / 10, 32-bit registers only |
| Max regions / zoom sub-regions / zooms (memory map) | 10 / 6 / 1, reserved gaps included |
| Max domains / crossings / blocks (clock & reset domains) | 4 / 6 / 6, one reset synchronizer per domain |
| Max stages / cycles / items / forwarding paths (pipeline) | 6 / 12 / 6 / 4 |
| Max lanes / steps / labelled arrows (data flow) | 4 / 6 / 1, 2 data chips per node, 3 custom-colored elements |
| Max lanes / steps / labelled arrows (process) | 6 / 8 / 1, 2 data chips per node, 3 custom-colored elements |
| Max exits per decision (flowchart) | 3 |
| Max flat zones (architecture) | 3 |
| Max states / transitions (RTL FSM, state machine) | 8 / 12, self-loops included |
| Max symbols / registers / data rows (datapath) | 12 / 6 on 3 pipeline columns / 3, 6 control wires, 3 feedback paths |
| Max symbols / flip-flops and latches / logic levels / module ports (logic schematic) | 12 / 6 / 4 between flops / 8 |

### Past the limit

1. Say so, and split: one overview with the groups as nodes, then one detail diagram per group.
2. If the user explicitly asks for everything on one page, draw it on one page with labeled zones: the `faithful` detail level in [output-spec.md § 3](output-spec.md#3-detail-level) (24 nodes and 32 arrows at most). Say that the split version would be easier to read.
3. Above 24 nodes, split in every case.

`scripts/verify_geometry.py` prints a `note:` above 9 boxes. A note is a reminder, not a failure.

### Page layout

1. **Header** — `eyebrow` role, `title` role, optional subtitle (`node-name` family, `muted`).
2. **Diagram container** — default: **clean, borderless**, no background — the SVG sits directly on the page paper. Optional *framed* variant (for card-heavy layouts or hero placements): `paper-2` bg + 1px `rule` border + 8px radius + `1.5rem` padding + `overflow-x: auto`.
3. **Summary cards** — 2–3 col grid with *varied* widths (e.g., `1.1fr 1fr 0.9fr`).
4. **Footer** — colophon in the `sublabel` role, `muted`, hairline top border.

## Summary Card Pattern

Don't use 3 identical generic cards. Vary the treatment:

```html
<div class="card">
  <p class="eyebrow">SECTION LABEL</p>
  <div class="card-header">
    <span class="card-dot coral"></span>
    <h3>Card Title</h3>
  </div>
  <ul><li>Item</li></ul>
</div>
```

Rules:

- `background: #ffffff` (not paper — slight lift without shadow)
- `border: 1px solid` the `rule` color
- `border-radius: 6px`, `padding: 1.25rem`
- **No `box-shadow`**
- Card dots: 7px, `border-radius: 50%` — ink / muted / coral / link / soft variants
