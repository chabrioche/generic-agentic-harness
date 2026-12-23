# Logic schematic (gate level)

**Best for:** small gate-level circuits in an RTL spec, a design note, or a review: a full adder, a mux built from gates, a decoder, an arbiter's grant equations, an edge detector, a reset synchronizer, a pulse synchronizer, a latch-based clock gate, an LFSR, a Gray-code pointer. The reader should be able to write the RTL, or check it, from the figure alone: every gate, every flip-flop pin, every net name, and the clock and reset that drive each flop.

**Not this type:**

- RTL-level micro-architecture (registers, muxes, adders and comparators on multi-bit buses, steered by named control signals) → **Datapath** ([`type-datapath.md`](type-datapath.md)). If the gates only compute one `en` or `sel`, collapse them into that named control signal on a datapath instead.
- Which blocks run on which clock and where signals cross between them → **Clock & reset domains** ([`type-clock-domains.md`](type-clock-domains.md)). That figure shows each synchronizer as a glyph on a domain boundary; this one draws the flops inside one synchronizer when the circuit itself is the subject.
- Cycle-by-cycle behavior of the nets → **Timing diagram**. Pair it with the schematic when the circuit is sequential (edge detector, pulse synchronizer).

## Symbols

Every gate, bubble, latch, flip-flop and block comes from the symbol library in [`primitive-logic.md`](primitive-logic.md): copy the snippet and place it with a translate only (`<g class="sym" transform="translate(X,Y)">`, `X` and `Y` on the 4px grid). Read the pin tips from its [pin table](primitive-logic.md#pin-table): a wire starts or ends exactly on a pin tip. The gallery `assets/logic-symbols.html` draws every symbol. Do not redraw, scale or rotate a symbol in an example.

- **One shape standard per document:** IEEE 91 distinctive shapes by default; the IEC 60617 rectangles only when the document already uses them ([IEC 60617 alternative](primitive-logic.md#iec-60617-alternative)). Never both.
- **Flip-flops** carry the clock triangle inside the left edge on the clock pin, D and Q letters, and asynchronous set on the top edge and reset on the bottom edge, with a bubble when active low. A latch has no triangle.
- **Inversion** is a hollow bubble on the pin. Use an input bubble for `a & !b`; draw a separate NOT only when the inverted net feeds more than one pin or has its own name in the RTL.
- **Inverted output** is written Q with a drawn overbar, never with `text-decoration`.
- **Instance names** as in the RTL, above each flop (`sync_q[0]`, `lfsr_q[3]`). Gates are anonymous unless the text refers to one.

## Layout conventions

- **Signal flow left → right.** Input ports in one column on the left, output ports in one column on the right. A wire runs right → left only when it is a feedback path (below).
- **Columns by logic level.** Place each gate in the column of its logic depth from the nearest input or flop output: level 1 next to the inputs, level 2 after it, and so on. Keep at least 32px of straight wire between an output pin tip and the next column's input pin tips, so bends and junction dots have room.
- **Flops aligned on columns.** Every flop of one register stage shares one `x`; a synchronizer chain or a shift register reads as flops in successive columns on one row. A reader should find the register boundary by scanning a vertical line.
- **Rows.** Stack symbols with at least 24px between bodies. Parallel wires run 12px or more apart and never share a stroke.
- **Feedback** (a flop output back to the logic that feeds it: toggle flop, LFSR tap, counter increment) runs in its own band above the row, 16px or more above the tallest body, and enters the target pin from the left. Never route feedback through the clock and reset band.
- **Clock and reset band.** Clocks and resets are the subject of a gate-level figure, so they are routed, in a dedicated band under the flops (see below). In a figure with two clock domains, give each domain its own band under its own flops, the second band's tracks below the first's, and label each band with its clock name (see [Two clock domains](#two-clock-domains)). A figure with one clock domain has one band and no band label.
- **Accent on 1–2 elements:** the element the text is about (the pulse output of an edge detector, the latch of a clock gate, the feedback XOR of an LFSR) and at most one wire leaving it.
- Keep the 40px outer margin on every side: port names, port wires and symbols all sit inside it (see [Module ports](#module-ports)). The legend strip takes the bottom 60px; one notes line states the function (the equations, the polynomial, the reset behavior).

## Wire treatments

| Wire | Stroke | Width | Marker |
|---|---|---|---|
| Internal net | `muted` | 1.2 | none: the symbol shape gives the direction |
| Module input port | `muted` | 1.2 | `arrow` on the pin it feeds, or on the start of the internal net |
| Module output port | `muted` | 1.2 | `arrow` after the driving pin |
| Clock and reset nets | `muted` | 1.2 | none inside the band; `arrow` at their input port only |
| Headline net (≤1) | `accent` | 1.2 | `arrow-accent` when it is an output port, else none |

Every wire is a `<path class="wire">` (or `<line class="wire">`) with `fill="none"`: orthogonal segments only, `r=8` bends written as a quadratic (`Q`) at each corner, the 4px grid at every end and bend. A wire leaves a pin straight for at least 8px before its first bend. The geometry checker reads `class="wire"` as a connector and each `class="body"` as a node: a wire may only touch a body at a pin tip.

The snippets below share one layout, so they also draw one clean figure together: a synchronized rising-edge detector with a DFF `sig_q` at `translate(168,72)` and a DFF `d_q` at `translate(288,72)` (both with active-low asynchronous reset), an AND2 with input B inverted at `translate(416,96)` (`rise_o = sig_q & !d_q`), and a DFF `b_q` of a second clock domain (`clk_b`, `b_rst_n`) at `translate(608,72)`. The longest input name, `b_rst_n`, has 7 characters, so the names right-align at x=80 and the port wires start at x=88 (see [Module ports](#module-ports)). The content spans x=40 to the Q tip of `b_q` at x=672, so the viewBox is 712 wide.

### Pin-to-pin wire

```svg
<!-- DFF d_q at translate(288,72): Q tip (352,88). AND2, B inverted, at translate(416,96): B̅ tip (416,120) -->
<path class="wire" d="M352,88 H368 Q376,88 376,96 V112 Q376,120 384,120 H416"
      fill="none" stroke="{muted}" stroke-width="1.2"/>
```

### Junction dot

A filled `r=3` dot, `muted`, on every T connection, drawn after the wires. The branch is its own path starting at the dot. Never join four wires at one point: move one branch 8px or more along the trunk so the point becomes two T junctions. A filled dot never means an inversion.

```svg
<!-- net sig_q: Q tip (232,88) of sig_q to D tip (288,88) of d_q; the branch passes 24px above d_q
     (clear of its body and instance name) to the AND2 A tip (416,104) -->
<path class="wire" d="M232,88 H288" fill="none" stroke="{muted}" stroke-width="1.2"/>
<path class="wire" d="M264,88 V56 Q264,48 272,48 H392 Q400,48 400,56 V96 Q400,104 408,104 H416"
      fill="none" stroke="{muted}" stroke-width="1.2"/>
<circle cx="264" cy="88" r="3" fill="{muted}"/>
```

### Crossing (hop)

Two nets that cross without connecting: one hops over the other with an 8px-radius arc centred on the crossing, and there is no dot. The hop goes on the less important net (the reset under a clock, a feedback net under a data net), and the same kind of net hops everywhere in the figure. When hops pile up, rearrange the columns instead.

```svg
<!-- the reset riser of sig_q, from its junction on the reset track (y=200) up to the R̅ tip (200,144),
     hops over the clock trunk at (200,176); the trunk is in the band snippet below and stays straight -->
<path class="wire" d="M200,200 V184 A8,8 0 0 0 200,168 V144" fill="none" stroke="{muted}" stroke-width="1.2"/>
```

### Module ports

Arrowheads appear only at module ports, with the `arrow` marker from the `<defs>` of `assets/template.html` (`arrow-accent` for the headline output). Input names, mono 11px `ink`, right-aligned 8px before the start of the wire, in the left port column; output names start 8px after the end of the wire (the arrowhead overhangs it by 1px), in the right port column. Names end in `_i` / `_o` (or whatever the RTL uses), spelled as in the RTL.

The input-name column lives inside the content area, never in the 40px margin. Right-align the names at x = 40 + the width of the longest input name (about 6.7px per character at 11px mono), rounded up to the 4px grid; every input wire starts 8px after that. When the longest name is `rst_n` (5 characters, 34px), the names right-align at x=80 and the wires start at x=88; for `b_rst_n` (7 characters, 47px), at x=88 and x=96. The symbols, the band risers and the band junctions shift right with the column, so the port wires keep their length. On the right, the output names end 40px or more before the right edge of the viewBox: widen the viewBox rather than move a name into the margin.

```svg
<!-- input port straight onto the D tip (168,88) of sig_q; names right-aligned at x=80, wires from x=88 -->
<text x="80" y="91" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">sig_i</text>
<path class="wire" d="M88,88 H168" fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<!-- headline output from the AND2 Y tip (464,112) -->
<path class="wire" d="M464,112 H520" fill="none" stroke="{accent}" stroke-width="1.2" marker-end="url(#arrow-accent)"/>
<text x="528" y="115" fill="{ink}" font-size="11" font-family="{sublabel}">rise_o</text>
```

When an input fans out, the port wire's arrowhead lands on the start of the internal net and the first junction dot sits 16px or more after it, so arrowhead and dot never touch. The port limit is in [layout-budget.md](layout-budget.md#complexity-budget-per-diagram).

### Net labels

The net name as written in the RTL (`d_q`, `meta_q`, `b[2]`, `fb`), mono 10px `muted`, baseline 4px above the wire, starting 8px after the wire's start or last bend, on its longest straight run. Label each named net once; label every net the notes line or the text refers to. A schematic is bit level: name each bit (`g[1]`), and keep multi-bit buses with width slashes for a datapath.

```svg
<!-- sig_q on the longest run of its branch (bend ends at x=272); d_q after the last bend
     of the pin-to-pin wire (x=384), clear of the B̅ bubble at x=416 -->
<text x="280" y="44" fill="{muted}" font-size="10" font-family="{sublabel}">sig_q</text>
<text x="392" y="116" fill="{muted}" font-size="10" font-family="{sublabel}">d_q</text>
```

### Constant tie-off

A pin tied to a constant gets the constant tag of [`primitive-logic.md`](primitive-logic.md#constant-tie-off) (`1'b1`, `1'b0`), wired to the pin with a short `class="wire"`. Never a bare `1` beside a pin, and no supply-rail symbol.

### Clock and reset band

A horizontal band under the lowest flop, its top 16px or more below the lowest pin tip. The clock track runs above the reset track, 24px apart. Each flop's clock pin is fed by a riser 16px left of the pin tip that bends into the pin; each reset pin drops straight down to the reset track. The two tracks cross only where a reset riser meets the clock trunk: the reset riser hops over it (the crossing snippet above). The clock and reset input ports sit in the left port column at the height of their track.

```svg
<!-- clock tips (168,120) and (288,120); R̅ bubble tips (200,144) and (320,144) -->
<text x="80" y="179" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">clk</text>
<path class="wire" d="M88,176 H136" fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<path class="wire" d="M136,176 H264 Q272,176 272,168 V128 Q272,120 280,120 H288" fill="none" stroke="{muted}" stroke-width="1.2"/>
<path class="wire" d="M152,176 V128 Q152,120 160,120 H168" fill="none" stroke="{muted}" stroke-width="1.2"/>
<circle cx="152" cy="176" r="3" fill="{muted}"/>

<text x="80" y="203" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">rst_n</text>
<path class="wire" d="M88,200 H136" fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<path class="wire" d="M136,200 H312 Q320,200 320,192 V144" fill="none" stroke="{muted}" stroke-width="1.2"/>
<!-- the riser of sig_q to (200,144) is the hop of the crossing snippet -->
<circle cx="200" cy="200" r="3" fill="{muted}"/>
```

**More than 4 flops on one clock or reset net:** drop the routed tree and end a 16px net-label stub at each pin with the net name right-aligned 4px before it ([net-label stub](primitive-logic.md#net-label-stub)). Same name means same net; the port still appears once in the port column.

### Two clock domains

Each domain gets its own band under its own flops, the second domain's flops to the right of the first's. Both bands keep their ports in the left port column, so the second band's tracks sit lower: its clock track 24px or more below the first band's lowest track (on the 4px grid), and its port wires run under the first band to the left port column without crossing a riser. Label each band with its clock name, mono 11px `muted` weight 500, 4px above its clock track and 8px right of its first riser; band labels appear only when the figure has two or more domains. Name the second domain's ports after the domain, as the RTL does: `clk_b` and `b_rst_n` here (`clk_core` and `core_rst_n` in a real design), the active-low reset ending in `_n`. A net that crosses from one domain to the other runs above the bands, never through them.

```svg
<!-- DFF b_q (clk_b domain, active-low reset) at translate(608,72): clock tip (608,120), R̅ tip (640,144).
     Band 1's lowest track is rst_n at y=200, so clk_b runs at y=224 and b_rst_n at y=248. -->
<text x="160" y="172" fill="{muted}" font-size="11" font-weight="500" font-family="{sublabel}">clk</text>
<text x="600" y="220" fill="{muted}" font-size="11" font-weight="500" font-family="{sublabel}">clk_b</text>

<text x="80" y="227" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">clk_b</text>
<path class="wire" d="M88,224 H136" fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<path class="wire" d="M136,224 H584 Q592,224 592,216 V128 Q592,120 600,120 H608" fill="none" stroke="{muted}" stroke-width="1.2"/>

<text x="80" y="251" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">b_rst_n</text>
<path class="wire" d="M88,248 H136" fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<path class="wire" d="M136,248 H632 Q640,248 640,240 V144" fill="none" stroke="{muted}" stroke-width="1.2"/>
```

### Focal element

```svg
<!-- the accent goes on the body; pins, letters and bubbles keep their ink -->
<path class="body" d="M8,0 H24 A16,16 0 0 1 24,32 H8 Z" fill="{accent-tint}" stroke="{accent}" stroke-width="1"/>
```

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "logic schematic". Gates, latches, flops, and blocks count as symbols; junction dots, net labels, constant tags, and port wires do not. Past the limits, split the circuit at a register stage (one figure per stage, the crossing nets named on both), or replace a repeated slice with one drawn bit and a note (`× 4, i = 0…3`).

## Anti-patterns

- A clock triangle on the bottom edge of a flop, or a latch drawn with a triangle.
- A flip-flop with unlabeled D and Q, or an inverted output written `/Q` or with `text-decoration`.
- Arrowheads on internal wires: the gate shape already gives the direction; arrowheads belong to module ports.
- A wire that ends inside a body, on a body edge away from a pin, or short of the pin tip.
- A filled dot used as an inversion, or a T connection without a dot, or four wires meeting at one dot.
- Two nets crossing with no hop, so the reader cannot tell a crossing from a missing junction.
- Diagonal wires, or a wire drawn behind a gate body.
- Mixing IEEE 91 shapes and IEC 60617 rectangles in one document.
- Clocks and resets drawn as floating names on some flops and routed on others: route them in the band, or use net-label stubs on every pin of that net.
- An RTL-level datapath drawn as gates: an adder or a comparator on a bus is one symbol in a datapath, not a sea of XORs.
- Net names prettified or upper-cased (`Data Q`): spell them as in the RTL.

## Examples

- `assets/example-logic-full-adder.html` — one-bit full adder: `S = A ^ B ^ CI` and `CO = A·B + CI·(A ^ B)` from two XOR, two AND and one OR
- `assets/example-logic-mux2-gates.html` — 2:1 multiplexer built from a NOT, two AND and an OR, beside the equivalent mux symbol
- `assets/example-logic-decoder-2to4.html` — 2:4 decoder with enable from NOT and AND3 gates
- `assets/example-logic-priority-arbiter.html` — three-request fixed-priority arbiter (`gnt1 = req1 & !req0`, `gnt2 = req2 & !req1 & !req0`) with input bubbles
- `assets/example-logic-edge-detector.html` — rising-edge detector: a DFF delay and an AND with an inverted input; the pulse output in accent
- `assets/example-logic-reset-sync.html` — reset synchronizer: two DFFs with active-low asynchronous clear and D tied to `1'b1`, asynchronous assert and synchronous deassert
- `assets/example-logic-pulse-sync.html` — pulse synchronizer: toggle flop and XOR in the source domain, 2-FF chain and XOR edge detect in the destination domain, two labeled clock bands
- `assets/example-logic-icg.html` — latch-based clock gate: `EN | SE` into a latch transparent while `CK` is low, ANDed with `CK` to give `GCK`; the latch in accent
- `assets/example-logic-lfsr.html` — 4-bit Fibonacci LFSR for x^4 + x^3 + 1, one XOR feedback tap in its own band, seed and reset noted
- `assets/example-logic-gray-pointer.html` — 4-bit binary counter (CTR symbol and DFF row) with a binary-to-Gray XOR row, `g[i] = b[i] ^ b[i+1]`, `g[3] = b[3]`
