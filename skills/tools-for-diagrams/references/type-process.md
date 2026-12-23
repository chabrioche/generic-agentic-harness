# Process

**Best for:** a sequential process run by several teams, where the reader needs to see *who* does *what*, *what data* enters and leaves each step, and *which tools* are used: responsibility audits, cross-team handoffs, end-to-end workflows.

Prefer **Swimlane** when the data types and tools don't matter. Use **Data flow** when the subject is a data pipeline across roles; it shares the grid of this file.

The layout is computed, not judged by eye: list the inputs of §1, then apply the formulas of §2.

---

## 1. Inputs

```yaml
lanes:                              # top to bottom; name on 1 or 2 lines
  - { name: ["CUSTOMER"],  key: "CUS" }
  - { name: ["SUPPORT"],   key: "SUP" }
  - { name: ["WAREHOUSE"], key: "WHS" }

steps:                              # left to right; exactly one is focal
  - { number: "1", label: "ORDER" }
  - { number: "2", label: "VERIFY" }
  - { number: "3", label: "ALLOCATE", focal: true }

nodes:                              # one per (lane, step) cell with work
  - { lane: "CUS", step: 0, title: "Place order",    sub: "cart → order",      tool: "storefront",   chips: {in: null, out: "DB"} }
  - { lane: "SUP", step: 1, title: "Verify order",   sub: "order → cleared",   tool: "service desk", chips: {in: "DB", out: "DB"}, color: "#5a7d9a" }
  - { lane: "WHS", step: 2, title: "Allocate stock", sub: "order → pick list", tool: "inventory",    chips: {in: "DB", out: "LS"}, focal: true }

arrows:                             # every edge, with its style (§3)
  - { from: ["CUS", 0], to: ["SUP", 1], style: "normal" }
  - { from: ["SUP", 1], to: ["WHS", 2], style: "focal" }
```

- `lanes[k].key`: 3-letter code, repeated as the tag of every node in the lane, so a node cut out of the figure still says who owns it.
- `steps[j].focal` and `nodes[i].focal`: exactly one of each. If the user did not say which, pick the step that carries the diagram's point and say so in your report.
- `chips`: codes from §6. No input chip on the first step, no output chip on the last.
- `color`: optional override, §4.

Text that fits: step label 10 characters, title 14, sub and tool 18. Shorten the words past that; never shrink the type.

---

## 2. Geometry

```
label_col_w  = 120
node_w       = 136        node_h = 96
step_slot_w  = 160                                   # node + 24px corridor
lane_h       = 112
header_h     = 44
right_pad    = 16
legend_h     = 84, or 106 with a CONCERN row (§5)

viewBox_w    = label_col_w + n_steps * step_slot_w + right_pad     # 8 steps → 1416, 5 steps → 936
viewBox_h    = header_h + n_lanes * lane_h + legend_h              # 4 lanes → 576, 3 lanes → 464

lane_top(k)  = header_h + k * lane_h                 # 44, 156, 268, 380
lane_mid(k)  = lane_top(k) + 56                      # 100, 212, 324, 436
step_cx(j)   = label_col_w + 76 + j * step_slot_w    # 196, 356, 516, 676
node_x(j)    = step_cx(j) - 68
node_y(k)    = lane_top(k) + 8
legend_top   = header_h + n_lanes * lane_h
```

`min-width` on the svg equals `viewBox_w`.

**Background.** Paper over the whole viewBox. Lanes 0, 2, 4 get an `ink @ 0.018` fill from `label_col_w` to the right edge. Hairlines (`ink @ 0.12`, 0.8) at every lane top and at `legend_top`. A vertical hairline (`ink @ 0.20`) at `x = label_col_w`, from `header_h` to `legend_top`.

**Step header.** Number pill 22×18, `rx=9`, at `(step_cx - 11, 4)`; number 10px, weight 600, baseline `y=17`. Label under it, 10px `eyebrow` role, baseline `y=36`. Default: pill `ink @ 0.08`, number `ink`, label `muted`. Focal: pill `accent-tint` with an `accent` stroke of 0.8, number and label `accent`.

**Lane label.** 10px `eyebrow` role, `muted`, centered at `x=60`. One line: baseline `lane_mid + 4`. Two lines: `lane_mid - 3` and `lane_mid + 11`.

**Node**, from `(x, y) = (node_x, node_y)`:

| Part | Position | Type |
|---|---|---|
| Lane tag | rect 28×14, `rx=2`, at `(x+8, y+6)`; text centered at `(x+22, y+17)` | 10px mono |
| Title | centered, baseline `y+38` | 14px `node-name`, 600, `ink` |
| Sub (in → out) | centered, baseline `y+54` | 11px `sublabel`, `muted` |
| Tool | centered, baseline `y+69` | 11px `sublabel`, `soft` |
| Input chip | rect 24×14, `rx=2`, at `(x+8, y+77)`; text centered at `(x+20, y+88)` | 10px mono, 600, white |
| Output chip | rect 24×14, `rx=2`, at `(x+104, y+77)`; text centered at `(x+116, y+88)` | 10px mono, 600, white |

Default node: `#ffffff` fill, `ink @ 0.25` stroke (dark skin: `ink @ 0.04` and `ink @ 0.20`). Focal node: `accent-tint` fill, `accent` stroke 1.2, `accent` lane tag; its title stays `ink`. An opaque paper rect goes under every node. An empty cell renders nothing.

---

## 3. Connectors

| `style` | Stroke | Width | Dash | Marker | When |
|---|---|---|---|---|---|
| `normal` | `muted` | 1.2 | none | `arrow` | Standard handoff |
| `focal` | `accent` | 1.4 | none | `arrow-accent` | The critical handoff into the focal node, and the one out of it when it matters as much |
| `trigger` | `muted` | 1.2 | `4,3` | `arrow` | Orchestration: a scheduler, a manual override |

The markers are the ones in the `<defs>` of `assets/template.html`. All connectors are drawn before the nodes.

One bend, always the same way: leave the **right edge** at `lane_mid`, run to the target's center, enter its **top** (target below) or **bottom** (target above).

```svg
<!-- Target lane below -->
<path d="M {x1},{mid} H {cx-8} Q {cx},{mid} {cx},{mid+8} V {node_y(target)}" fill="none" stroke="…" stroke-width="…" marker-end="…"/>
<!-- Target lane above -->
<path d="M {x1},{mid} H {cx-8} Q {cx},{mid} {cx},{mid-8} V {node_y(target)+96}" fill="none" stroke="…" stroke-width="…" marker-end="…"/>
<!-- Same lane, next step -->
<path d="M {x1},{mid} H {node_x(target)}" fill="none" stroke="…" stroke-width="…" marker-end="…"/>
```

A handoff that jumps over a step in the same lane, or two arrows that would share a corridor: change the step order, or split the diagram.

**Labels.** Arrows carry none by default: the step number and the lane already say it. For a concept that is not a step (a retry, an escalation), put a label of 9 characters at most on the horizontal run: mask 14px high at `lane_mid - 22`, text 11px, baseline `lane_mid - 11`.

---

## 4. Color override

A node, a lane, or a step may take a `color: "#hex"` to flag a concern.

| Where | Effect |
|---|---|
| Node | fill `rgba(C, 0.06)`, stroke `C` at 0.6, lane tag stroke `C` at 0.6 |
| Step | pill fill `rgba(C, 0.20)` |
| Lane | lane tint `rgba(C, 0.04)` |

- **The text keeps its role color** (`ink`, `muted`, `soft`). Mid-tone colors are too pale for small text on a light ground, and `self_check.py` reports them.
- Never on a focal element, never on an arrow.
- Every color used has its entry in the CONCERN row of the legend.

Suggested palette: `#b85450` security and governance · `#5a7d9a` quality and monitoring · `#7a8c47` publication · `#8c6d3f` backup and archive.

---

## 5. Legend

Rows at `legend_top + 22`, `+44`, `+66` (and `+88`). Category label at `x=16` (10px `eyebrow` role), items from `x=128` (10px), 24px apart.

1. **STEP**: one sentence that says the steps read left to right and which one matters.
2. **DATA**: one chip per code used, with its meaning, then `left chip: in · right chip: out`.
3. **CONCERN**: only with color overrides; one swatch per color with its meaning.
4. **FLOW**: one segment per arrow style used.

---

## 6. Data chips

| Code | Fill | Meaning |
|---|---|---|
| `LS` | `#5f7153` | List, task, stream |
| `DB` | `#4c6a8c` | Dataset, records |
| `TB` | `#8a6526` | Table ready for analysis |
| `FL` | `#8a5a41` | File, document, report |
| `WB` | `#6e6479` | Web, public release |

These fills hold white text at 4.5:1; keep them in both skins. A chip says the *format* of the payload; a color override says the *concern*. A node may have both.

---

## 7. Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "process". Past them, split into two diagrams (overview + detail).

## 8. Anti-patterns

- A placeholder box in an empty cell.
- An arrow that enters from the left in another lane, or leaves from the top or bottom.
- More than one focal step or focal node.
- All arrows in one style when some are triggers.
- A tint on every lane.

## 9. Example

- `assets/example-process.html`: order fulfillment, 8 steps, 4 teams.
