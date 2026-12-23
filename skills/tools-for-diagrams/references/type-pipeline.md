# Pipeline

**Best for:** showing how items move through the stages of a hardware pipeline cycle by cycle: a CPU core's fetch–decode–execute stages, an AXI read pipeline, a DSP filter chain, a packet-processing datapath. The figure answers *which stage holds which item in which cycle*, where the pipeline stalls, and which forwarding path resolves a hazard.

**Not this type:**
- The registers, muxes, and adders that implement the stages → **Datapath** ([type-datapath.md](type-datapath.md)).
- Signal levels and handshakes on a shared clock grid → **Timing diagram** ([type-timing.md](type-timing.md)).
- Messages between actors with no fixed cycle grid → **Sequence** ([type-sequence.md](type-sequence.md)).
- A software build or data pipeline (jobs, queues, owners) → **Data flow** ([type-data-flow.md](type-data-flow.md)).

## Orientation

**Canonical: items as rows, cycles as columns.** Each row is one instruction or transaction, in issue order, top to bottom. Each column is one clock cycle, left to right. A cell names the stage the item occupies in that cycle (`IF`, `ID`, `EX`, `MEM`, `WB`). The diagonal staircase shows the overlap at a glance, and a forwarding path is a short arrow between two items, so hazards read directly.

**Variant: reservation table, stages as rows.** Each row is one stage, each column one cycle, and a cell names the item in that stage (`I2`, or `bubble`). Use it when the question is resource usage (which stage is idle, how a multi-cycle unit blocks the next issue) rather than one item's path. Draw forwarding arrows in this variant only when they fit the same routing rules below; otherwise list them under the table.

Pick one orientation per figure and say which in the `<desc>`. Never mix them.

## Layout conventions

- **Cycle axis** across the top: cycle numbers in the `sublabel` role (mono, 11px), one per column, centered on the column; a `CYCLE` eyebrow above the first number. A hairline (`ink @ 0.12`) under the header row.
- **Item labels** on the left, in a fixed column ending at least 24px before the first cycle: a short tag (`I1`, `T3`) in the `eyebrow` role, then the instruction or transaction in mono (`lw x5, 0(x10)`, `AR id=2 len=4`). An `INSTRUCTION` (or `TRANSACTION`) eyebrow heads the column.
- **Cells** sit on one fixed grid: every cell has the same width and height, every column the same pitch. A cell's x is `x0 + (cycle - 1) * pitch`; never shift a cell to make room for a label.
- **Gaps:** 8–16px between columns; 40–48px between rows, because forwarding paths run in the row gaps and need room for a label above the stroke.
- **Occupied cell:** `backend` treatment (white fill, `muted` stroke 1, `rx=4`), stage name in the `node-name` role, centered.
- **Stall or bubble:** hatched fill, dashed stroke (`4,3`), and a short mono label on a paper chip inside (`stall`, `bubble`, `flush`). In the canonical orientation a stall cell is the stage that is **held** (the item stays in `ID`); the bubble it sends downstream is implied. In the reservation-table variant the bubble is a cell of its own in the downstream stage rows.
- **Empty cell:** draw nothing. Do not outline idle cells: the empty space is the information.
- **Forwarding path:** an orthogonal arrow from the bottom edge of the producing cell, through the row gap, into the top edge of the consuming cell. Label it with the pipeline register it reads from (`EX/MEM`, `MEM/WB`), above the horizontal segment, on a paper mask.
- **Accent on the hazard:** the forwarding arrow that resolves it and the stall it costs. That is the 1–2 accent elements; every other path stays `muted`.
- One editorial callout at most, in the bottom margin, stating the hazard in one sentence.

## Primitives

### Occupied cell

```svg
<rect x="X" y="Y" width="64" height="40" rx="4" fill="{paper}"/>
<rect x="X" y="Y" width="64" height="40" rx="4" fill="#ffffff" stroke="{muted}" stroke-width="1"/>
<text x="X+32" y="Y+24" fill="{ink}" font-size="14" font-weight="600"
      font-family="{node-name}" text-anchor="middle">EX</text>
```

### Stall hatch (define once in `<defs>`)

```svg
<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
  <line x1="0" y1="0" x2="0" y2="6" stroke="{ink @ 0.18}" stroke-width="1.5"/>
</pattern>
```

### Stall cell

```svg
<rect x="X" y="Y" width="64" height="40" rx="4" fill="{paper}"/>
<rect x="X" y="Y" width="64" height="40" rx="4" fill="url(#hatch)"
      stroke="{ink @ 0.40}" stroke-width="1" stroke-dasharray="4,3"/>
<!-- Paper chip keeps the label readable over the hatch -->
<rect x="X+8" y="Y+13" width="48" height="14" rx="2" fill="{paper}"/>
<text x="X+32" y="Y+23" fill="{muted}" font-size="11"
      font-family="{sublabel}" text-anchor="middle">stall</text>
```

For the stall caused by the hazard, use `stroke="{accent}"`, `stroke-width="1.2"`, and an `{accent}` label.

### Forwarding path

From the producing cell (bottom-edge center `SX, SY`) to the consuming cell (top-edge center `TX, TY`), with the horizontal run at `HY = SY + 32` in the row gap:

```svg
<path d="M SX SY L SX HY-8 A 8 8 0 0 0 SX+8 HY L TX-8 HY A 8 8 0 0 1 TX HY+8 L TX TY"
      fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<!-- Label: mask 8px above the horizontal run, centered between the two legs -->
<rect x="MID_X-20" y="HY-22" width="40" height="14" rx="2" fill="{paper}"/>
<text x="MID_X" y="HY-11" fill="{soft}" font-size="11" font-family="{arrow-label}"
      text-anchor="middle" letter-spacing="0.06em">EX/MEM</text>
```

The hazard path uses `stroke="{accent}"`, `marker-end="url(#arrow-accent)"`, and an `{accent}` label. Draw every forwarding path **before** the cells.

### Cycle header

```svg
<text x="X0" y="HEAD_Y-24" fill="{muted}" font-size="10" font-weight="500"
      font-family="{eyebrow}" letter-spacing="0.18em">CYCLE</text>
<text x="CELL_CX" y="HEAD_Y" fill="{muted}" font-size="11"
      font-family="{sublabel}" text-anchor="middle">4</text>
<line x1="40" y1="HEAD_Y+8" x2="GRID_RIGHT" y2="HEAD_Y+8"
      stroke="{ink @ 0.12}" stroke-width="0.8"/>
```

## Routing rules

- A forwarding path leaves the **bottom** edge of the producer and enters the **top** edge of the consumer, so it always points down and to the right: data flows forward in time, never back. An arrow that points to an earlier cycle is a bug in the schedule, not in the drawing.
- Route only through the gaps. A path never crosses a cell it does not start or end at. When the consumer is more than one row below the producer, turn into the first row gap, run to the nearest column gap, descend there, and turn again in the row gap just above the consumer.
- Two paths in the same row gap run at different heights, 12px or more apart (connector rule 3).
- Keep the label between the two legs with at least 6px clear of each leg; a label that cannot fit means the pitch is too tight, so widen the columns rather than shrinking the label.

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "pipeline". The accent goes to the hazard path and its stall. Past the limits, draw one figure per hazard, each showing only the items it involves.

## Anti-patterns

- Cells of different widths, or a cell nudged off its column to fit a label: the column is the cycle.
- Outlining every idle cell into a full grid: it buries the staircase.
- A stall drawn as an empty gap: the reader cannot tell a stall from an idle stage. Hatch it and label it.
- A forwarding arrow pointing up or left (back in time).
- A forwarding arrow drawn across other cells instead of through the row gaps.
- Accent on every forwarding path: only the hazard is focal.
- Mixing both orientations in one figure.
- Stage names in mono: they are names, so they go in the sans. Instructions and register names (`x5`, `EX/MEM`) go in the mono.

## Examples

- `assets/example-pipeline.html` — five-stage RV32I core: a load-use hazard costs one stall and is resolved by forwarding from `MEM/WB`; the next instruction gets an `EX/MEM` forward with no stall.
