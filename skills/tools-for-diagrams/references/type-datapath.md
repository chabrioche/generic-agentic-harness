# Datapath

**Best for:** the micro-architecture of one RTL function — counters, address generators, accumulators, CRC or checksum units, a pipeline stage's logic — where the reader needs to see which registers, muxes, and arithmetic units the data goes through, how wide each bus is, and which control signal steers each choice.

**Not this type:**

- Block-level structure of an IP (sub-blocks, ports, interface buses) → **IP block diagram** ([`type-block.md`](type-block.md)). A datapath sits *inside* one of those blocks.
- The control logic that drives `load`, `sel`, or `en` → **State machine** ([`type-state.md`](type-state.md)), RTL FSM variant. Draw the FSM separately and name its outputs on the datapath's control wires.
- Cycle-by-cycle values on the wires → **Timing diagram** ([`type-timing.md`](type-timing.md)).
- Gate-level logic (AND/OR/XOR gates, latches, single flip-flops, synchronizers, clock gates) → **Logic schematic** ([`type-logic.md`](type-logic.md)). A datapath stops at registers, muxes, and arithmetic units; the gates behind a control signal belong in their own logic schematic.

## Layout conventions

- **Data flows left → right.** Inputs enter on the left edge as named port stubs; outputs leave on the right edge. Feedback (next-state) paths are the only right → left runs: route them in a band below or above their own row, never through other symbols.
- **Control enters from the top or the bottom**, never from the left. Control wires are dashed (`4,3`), stroke 1, `muted`, and land on a mux select slope or on a register's `EN` pin (top edge). When two data rows are stacked, give them the same orientation (feedback band below each row) and feed each row's control from the gap above it: control never crosses a feedback band, and both muxes number their inputs in the same order.
- **Registers align on pipeline columns.** Every register clocked in the same stage shares one `x`. A register in the next stage sits one column to the right. A reader should find a pipeline boundary by scanning a vertical line.
- **Clock and reset are annotated, not routed.** Each register carries a clock triangle on its left edge; state the clock and reset once (an eyebrow line at the top right, e.g. `ALL REGISTERS · CLK_DMA 200 MHZ · ASYNC RST_N`). An asynchronous reset is stated in that eyebrow; draw the bubbled `R` pin on a register's bottom edge only when the registers of one figure differ (some reset, some not). Route a clock only when the figure is about a gated or divided clock.
- **Bus width on every multi-bit wire**, once per net: a slash mark across the wire with the width above it. Single-bit wires get no slash and a thinner stroke.
- **Forks are explicit.** A bus that feeds two symbols reaches a junction dot first (plain line, no marker), then leaves the dot as two arrowed wires. Two wires starting from the same register edge is a shared port and fails §6 rule 4.
- **Port and net names in the mono**, exactly as in the RTL (`cfg_src_addr`, `m_axi_araddr`, `len_q`). Register names inside the box in the sans at 600, the width (`[31:0]`) as a mono sublabel.
- **Accent on 1–2 elements**: the unit the text is about (the terminal-count comparator, the critical adder) and at most one wire leaving it.
- Keep the 40px outer margin; the legend strip takes the bottom 60px.

## Wire treatments

| Wire | Stroke | Width | Marker |
|---|---|---|---|
| Data bus (multi-bit) | `muted` | 1.6 | `arrow` at the input it feeds, slash + width once per net |
| Single-bit data | `muted` | 1.2 | `arrow` |
| Control (select, enable, load) | `muted`, dashed `4,3` | 1 | `arrow` at the select or enable pin |
| Headline wire (≤1) | `accent` | as above | `arrow-accent` |
| Register output to a junction | `muted` | as the bus | none |

Every wire obeys the §6 connector rules: orthogonal with `r=8` bends, fanned attach points, no stacking, no transit behind a symbol.

## Symbols

All coordinates are on the 4px grid. `X`, `Y` are the symbol's top-left corner; `CY` its centre line. Draw every wire first, then the symbols on top.

In a page, wrap each symbol in `<g class="sym" transform="translate(X,Y)">` so its coordinates become local (`X`, `Y` = 0), give its outline `class="body"`, and give every wire `class="wire"`: the geometry checker then treats symbols as nodes and wires as connectors. The register and mux snippets below are written that way; the full gate and flip-flop library is in [`primitive-logic.md`](primitive-logic.md).

### Register

The datapath register of [`primitive-logic.md`](primitive-logic.md): an 80×64 box with square corners (`rx=2`), no pin stubs. `D` and `Q` letters sit on the centre line `CY = Y+32`, where the data wires attach to the left and right edges. The clock is the dynamic-indicator triangle inside the **left** edge, below `D` (`Y+42…Y+54`). An enable lands on the top edge at `X+40`, labeled `EN`. The register name (sans 12/600) and width (mono 9) are centred between them; 80 wide holds an 8-character name.

```svg
<g class="sym" transform="translate(X,Y)">
  <rect class="body" x="0" y="0" width="80" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <polyline points="0,42 8,48 0,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <text x="4" y="35" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="76" y="35" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
  <text x="40" y="10" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="middle">EN</text>
  <text x="40" y="30" fill="{ink}" font-size="14" font-weight="600"
        font-family="{node-name}" text-anchor="middle">addr_q</text>
  <text x="40" y="44" fill="{muted}" font-size="11"
        font-family="{sublabel}" text-anchor="middle">[31:0]</text>
</g>
<!-- D at (X, Y+32), Q at (X+80, Y+32), EN at (X+40, Y); the en control arrow ends on (X+40, Y) -->
```

Leave out the `EN` letter when the register loads every cycle. For a per-register asynchronous reset, add the bubble and letter below; the reset pin tip is `(X+40, Y+72)`:

```svg
  <circle cx="40" cy="68" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="40" y="60" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="middle">R</text>
```

An enable is often `load || step` (load a new value, or advance by one step); name it `en` on the wire and give the expression once beside the name. Never draw the clock triangle on the bottom edge, and never leave `D` and `Q` unlabeled.

### Mux

A trapezoid, tall side on the inputs: the body of the library MUX 2:1 in [`primitive-logic.md`](primitive-logic.md), without pin stubs, since datapath wires attach to the edge. 32 wide, 80 tall on the input side, 48 on the output side, for two inputs. Number each input inside the shape with the select value that picks it, **input 0 at the top**, in the mono at 8px.

```svg
<g class="sym" transform="translate(X,Y)">
  <polygon class="body" points="0,0 32,16 32,64 0,80"
           fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="4" y="23" fill="{muted}" font-size="10" font-family="{sublabel}">0</text>
  <text x="4" y="63" fill="{muted}" font-size="10" font-family="{sublabel}">1</text>
</g>
<!-- input 0 at (X, Y+20), input 1 at (X, Y+60), output at (X+32, Y+40),
     select enters the top slope at (X+16, Y+8) or the bottom slope at (X+16, Y+72) -->
```

For 3–4 inputs, grow the input side by 40px per input, number them 0, 1, 2, 3 from the top, and keep the slopes at 16px. With input 0 on top, a feedback path from a band below crosses the external input on its way up: let the external input hop over it (the bridge of SKILL.md §6), as in the example.

### Adder / ALU

The ALU outline with a notch between the two operands. 48 wide, 80 tall. Put the operator (`+`, `−`, `ALU`) inside in the sans at 600. Operand A enters the upper input, B the lower one, so `−` reads `A − B`.

```svg
<polygon points="X,Y X+48,Y+20 X+48,Y+60 X,Y+80 X,Y+48 X+12,Y+40 X,Y+32"
         fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<text x="X+30" y="Y+44" fill="{ink}" font-size="14" font-weight="600"
      font-family="{node-name}" text-anchor="middle">+</text>
<!-- A at (X, Y+20), B at (X, Y+60), result at (X+48, Y+40);
     an ALU op select enters the bottom slope at (X+24, Y+70) -->
```

### Comparator

A 48×48 box with the relation (`==`, `<`, `>=`) inside. Operand A enters the left edge at the centre line; B enters from the bottom when it is a constant, from the left (second port) when it is a signal. The 1-bit result leaves the right edge.

```svg
<rect x="X" y="Y" width="48" height="48" rx="2" fill="{paper}"/>
<rect x="X" y="Y" width="48" height="48" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<text x="X+24" y="Y+28" fill="{ink}" font-size="14" font-weight="600"
      font-family="{node-name}" text-anchor="middle">==</text>
```

As the focal unit, swap the fill to `{accent-tint}` and the stroke to `{accent}`.

### Constant input

A small tag in the `input` treatment, the value in the mono as written in the RTL or in plain decimal when the width is obvious (`64`, `16'd1`, `32'h10`). 32×16 holds four characters.

```svg
<rect x="X" y="Y" width="32" height="16" rx="2"
      fill="{muted @ 0.10}" stroke="{soft}" stroke-width="0.8"/>
<text x="X+16" y="Y+11" fill="{ink}" font-size="11"
      font-family="{sublabel}" text-anchor="middle">64</text>
```

### Bus-width slash

A short 8×12 slash across the wire and the width centred on the slash, its baseline 12px above the wire. Place it on a straight run, clear of markers and bends.

```svg
<line x1="SX-4" y1="WY+6" x2="SX+4" y2="WY-6" stroke="{ink}" stroke-width="1"/>
<text x="SX" y="WY-12" fill="{muted}" font-size="10"
      font-family="{sublabel}" text-anchor="middle">32</text>
```

### Junction dot and port stub

```svg
<!-- junction where a bus forks -->
<circle cx="JX" cy="JY" r="3" fill="{muted}"/>
<!-- input port: name right-aligned 8px before the stub; output port: name 8px after the arrowhead -->
<text x="SX-8" y="WY+3" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">cfg_src_addr</text>
<line x1="SX" y1="WY" x2="MUX_X" y2="WY" stroke="{muted}" stroke-width="1.6" marker-end="url(#arrow)"/>
```

### Control wire

```svg
<line x1="CX" y1="TOP" x2="CX" y2="PIN_Y" stroke="{muted}" stroke-width="1"
      stroke-dasharray="4,3" marker-end="url(#arrow)"/>
<text x="CX" y="TOP-8" fill="{muted}" font-size="11" font-family="{arrow-label}"
      text-anchor="middle" letter-spacing="0.06em">load</text>
```

Control names stay in the RTL's case (`load`, `en`), unlike arrow labels in other types. When a control is a simple expression of other signals, give it once beside its name (`en = load || adv · adv = arvalid && arready`).

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "datapath". Registers, muxes, adders, ALUs, comparators, and constants count as symbols; junction dots, slashes, and port stubs do not. Each feedback path has its own band. Past the limits, split by pipeline stage or by data row (one figure per register group) and keep the control FSM in its own State machine figure.

## Anti-patterns

- Control wires entering from the left among the data inputs — the reader can no longer tell data from steering.
- A clock net routed to every register — annotate the clock once and draw the triangle.
- Registers of the same stage at different `x` — the pipeline boundary disappears.
- A bus with no width, or the width repeated on every segment of one net.
- Two wires leaving the same point of a register without a junction dot.
- A feedback path drawn through a symbol or on top of another feedback path — give each its own band, 12px or more apart.
- Generic rounded boxes for muxes and adders — the standard shapes are the vocabulary hardware readers scan for.
- Every unit in accent. One comparator or one adder is the story; the rest is ink.
- Drawing gate-level logic (AND/OR trees) inside a datapath — collapse it to one named control signal, and draw the gates in a logic schematic if they matter.
- A register with the clock triangle on its bottom edge, or without `D` and `Q` letters — use the 80×64 register above.
- Mux inputs numbered 1 on top — input 0 goes at the top.

## Examples

- `assets/example-datapath.html` — DMA read channel address generator: address and burst-count registers loaded from configuration, a +64 address step and a −1 count, and a zero compare registered as `done`
