# Clock & reset domains (CDC / RDC)

**Best for:** the clocking chapter of an IP spec, a CDC review, or an integration guide: which blocks run on which clock, every signal that crosses from one clock to another and the synchronizer that makes it safe, and how the reset reaches each domain. The reader should be able to list every crossing, with its kind, from this figure alone.

**Not this type:**
- The IP's ports, sub-blocks, and interfaces on one clock → [`type-block.md`](type-block.md). A block diagram names the clocks on their pins; this figure explains them.
- The cycle-by-cycle behavior of one crossing (req/ack phases, FIFO pointers) → [`type-timing.md`](type-timing.md).
- Software or system components grouped by trust zone or tier → [`type-architecture.md`](type-architecture.md).

## Layout conventions

- **One IP boundary, partitioned into domains.** Draw the boundary as in the block diagram: a single rect, `rx=8`, fill `ink @ 0.02`, solid stroke `ink @ 0.45` at 1.2px, IP name on a `paper` mask over the top edge. Inside it, each clock domain is a zone: a region separated from its neighbours by a **dashed** partition line (`ink @ 0.30`, `4,4`). The module edge is solid, a clock boundary is dashed: the two must never look alike.
- **Domains share edges.** Lay the zones out so that every pair of domains with a crossing touches along one straight boundary. Two to four zones fit as a row, a column, or one band over two (the canonical example). A domain pair that crosses but does not touch forces a crossing across a third domain: rearrange the zones instead.
- **Alternate tints, optional.** One zone may carry a slightly stronger wash (`ink @ 0.035`) so neighbours read apart in greyscale. The dashed line and the header still carry the meaning; a tint alone never does.
- **Domain header:** the clock name as written in the RTL and its frequency, `clk_core · 400 MHz`, in the `sublabel` role at weight 500, `muted`, in the zone's top-left corner. Never upper-case a clock name: the reader greps for it.
- **Blocks** inside their domain: the standard node box (tag, name in the `node-name` role, instance name in the `sublabel` role). A block that genuinely runs on two clocks does not exist in this figure: split it at the synchronizer.
- **Every crossing is one connector through one glyph.** The connector runs straight from the source block to the destination block, perpendicular to the boundary; the synchronizer glyph is drawn after it, centered on the boundary line, so the line seems to enter and leave the glyph. Use the elbow formula in [`type-architecture.md`](type-architecture.md) when the blocks are not aligned, and keep the glyph on a segment that crosses the boundary at a right angle.
- **Crossing label on the destination side.** Next to each glyph, two lines: the kind in the `eyebrow` role (`2FF SYNC`, `PULSE SYNC`, `HANDSHAKE`, `ASYNC FIFO`) and the RTL signal name with its width in the `sublabel` role, `ink` (`baud_div[15:0]`). Place them in the destination domain, because that is where the synchronizer flops are clocked. They are not arrow labels: keep the RTL case.
- **Stroke weight carries the width.** A single bit is `muted` 1.2px with the `arrow` marker; a multi-bit crossing is 3px `ink` with a user-space marker (below). A 3px line through a `2FF SYNC` glyph is the bug this figure exists to catch.
- **Reset:** one reset-synchronizer glyph per domain (async assert, sync deassert), inside the domain it serves, with the synchronized reset name inside it (`core_rst_n`). Feed them from the raw reset pin with a small **reset tree**: one dashed trunk from the pin, a junction dot at each fork, one branch per synchronizer. When the tree cannot avoid crossing a bus, hop the reset branch over it (bridge in [`type-architecture.md`](type-architecture.md)). If the figure is already full, drop the tree and write the raw reset name beside each synchronizer instead.
- **Ports** on the boundary edges as in [`type-block.md`](type-block.md): pin glyph on the edge, name outside. Only the ports that explain a domain (the bus that brings its clock's traffic, the reset pin) belong here.
- **Focal rule.** Accent goes on the one crossing that matters, the multi-bit one, the one with a waiver, or the one under review: its connector, its glyph, and its kind label. One optional italic callout says why. Nothing else is accent.

## Required primitives

### Markers for multi-bit crossings

A 3px stroke scales the default marker three times. Size bus markers in user space:

```svg
<marker id="arrow-bus" markerWidth="10" markerHeight="8" refX="9" refY="4"
        orient="auto" markerUnits="userSpaceOnUse">
  <polygon points="0 0, 10 4, 0 8" fill="{ink}"/>
</marker>
<marker id="arrow-bus-accent" markerWidth="10" markerHeight="8" refX="9" refY="4"
        orient="auto" markerUnits="userSpaceOnUse">
  <polygon points="0 0, 10 4, 0 8" fill="{accent}"/>
</marker>
```

### Domain partition and header

Draw after the boundary fill and before any connector. `BX`, `BY`, `BW`, `BH` are the IP boundary; `SY` is the horizontal partition, `SX` the vertical one.

```svg
<line x1="{BX}" y1="{SY}" x2="{BX+BW}" y2="{SY}"
      stroke="{ink @ 0.30}" stroke-width="1" stroke-dasharray="4,4"/>
<line x1="{SX}" y1="{SY}" x2="{SX}" y2="{BY+BH}"
      stroke="{ink @ 0.30}" stroke-width="1" stroke-dasharray="4,4"/>
<text x="{ZX+44}" y="{ZY+20}" fill="{muted}" font-size="11" font-weight="500"
      font-family="{sublabel}">clk_core · 400 MHz</text>
```

### Synchronizer glyphs

All glyphs are white (`#ffffff`) boxes at `rx=2`, `ink` stroke 1px, centered on the boundary at the crossing point `(CX, CY)`. They are marks on a line, not blocks: keep each one under 60px wide or under 40px tall, so the geometry check and the reader both treat it as part of the connector. Inside, a flip-flop is a small cell with a clock triangle on its left edge: an abbreviated flop with no pin letters; the full symbol, with D, Q, clock and reset pins, is in [`primitive-logic.md`](primitive-logic.md).

```svg
<!-- flip-flop cell at (X, Y), W x H -->
<rect x="{X}" y="{Y}" width="{W}" height="{H}" fill="none" stroke="{ink}" stroke-width="0.8"/>
<polyline points="{X},{Y+H-7} {X+4},{Y+H-4} {X},{Y+H-1}" fill="none" stroke="{ink}" stroke-width="0.8"/>
```

| Kind | Use it for | Glyph (vertical crossing; rotate for a horizontal one) |
|---|---|---|
| `2FF SYNC` | One bit, level, slow-changing (status, enable) | 28×48 box, two 16×16 cells joined by a 6px line |
| `PULSE SYNC` | One-cycle event (start, done, clear) | 28×64 box, three 16×14 cells: a toggle cell marked `T`, then two flops |
| `HANDSHAKE` | Multi-bit value that changes rarely (config word, divisor) | 36×48 box holding two opposed arrows: `req` one way, `ack` back |
| `ASYNC FIFO` | Multi-bit stream (data, commands) | 56×24 box across the crossing, slot dividers, dashed center line on the boundary |

```svg
<!-- 2FF SYNC on a vertical crossing at x = CX, boundary at y = CY -->
<rect x="{CX-14}" y="{CY-24}" width="28" height="48" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<!-- cells at (CX-8, CY-19) and (CX-8, CY+3), 16x16, plus the joining line -->
<line x1="{CX}" y1="{CY-3}" x2="{CX}" y2="{CY+3}" stroke="{ink}" stroke-width="0.8"/>

<!-- HANDSHAKE (accent when it is the focal crossing) -->
<rect x="{CX-18}" y="{CY-24}" width="36" height="48" rx="2" fill="#ffffff" stroke="{accent}" stroke-width="1.2"/>
<line x1="{CX-6}" y1="{CY-18}" x2="{CX-6}" y2="{CY+12}" stroke="{accent}" stroke-width="1"/>
<polygon points="{CX-9},{CY+12} {CX-6},{CY+18} {CX-3},{CY+12}" fill="{accent}"/>
<line x1="{CX+6}" y1="{CY+18}" x2="{CX+6}" y2="{CY-12}" stroke="{accent}" stroke-width="1"/>
<polygon points="{CX+3},{CY-12} {CX+6},{CY-18} {CX+9},{CY-12}" fill="{accent}"/>

<!-- ASYNC FIFO on a horizontal crossing at y = CY, boundary at x = CX -->
<rect x="{CX-28}" y="{CY-12}" width="56" height="24" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<path d="M {CX-20},{CY-8} V {CY+8} M {CX-12},{CY-8} V {CY+8} M {CX+12},{CY-8} V {CY+8} M {CX+20},{CY-8} V {CY+8}"
      fill="none" stroke="{ink @ 0.35}" stroke-width="0.8"/>
<line x1="{CX}" y1="{CY-12}" x2="{CX}" y2="{CY+12}" stroke="{muted}" stroke-width="0.8" stroke-dasharray="2,2"/>
```

### Crossing label

Beside the glyph, 6–8px clear of it, in the destination domain. Anchor `start` when the label sits right of the glyph, `end` when it sits left.

```svg
<text x="{LX}" y="{LY}" fill="{soft}" font-size="10" font-family="{eyebrow}"
      letter-spacing="0.14em">2FF SYNC</text>
<text x="{LX}" y="{LY+13}" fill="{ink}" font-size="11" font-family="{sublabel}">dma_busy</text>
```

For the focal crossing, the kind line takes `{accent}`; the signal name stays `{ink}`.

### Reset synchronizer and reset tree

```svg
<!-- reset synchronizer, 80x32, inside its domain -->
<rect x="{X}" y="{Y}" width="80" height="32" rx="2" fill="#ffffff" stroke="{muted}" stroke-width="1"/>
<text x="{X+40}" y="{Y+13}" fill="{soft}" font-size="10" font-family="{eyebrow}"
      text-anchor="middle" letter-spacing="0.1em">RST SYNC</text>
<text x="{X+40}" y="{Y+25}" fill="{ink}" font-size="10" font-family="{sublabel}"
      text-anchor="middle">core_rst_n</text>

<!-- reset branch: dashed, muted, forks from the trunk at (TX, FY) with a junction dot -->
<path d="M {TX},{FY} H {X}" fill="none" stroke="{muted}" stroke-width="1"
      stroke-dasharray="4,3" marker-end="url(#arrow)"/>
<circle cx="{TX}" cy="{FY}" r="2" fill="{muted}"/>
```

Say once, in the legend, that the reset synchronizer asserts asynchronously and deasserts on its domain's clock. Do not repeat it on every glyph.

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "clock & reset domains". A crossing is one connector plus one glyph. The accent goes to the focal crossing and its callout. Past the limits, draw one figure per pair of domains, plus an overview that shows the domains and the crossing count between each pair.

## Anti-patterns

- A crossing with no glyph. A line that goes from one domain to another without a synchronizer is the bug a CDC review looks for; if the RTL really has one, draw it and make it the accent.
- A multi-bit bus through a `2FF SYNC` glyph, or a glyph with no kind label. The kind is the content of the figure.
- The glyph placed inside one domain, away from the boundary. The reader should see the boundary pass through it.
- Clock domains drawn as separate floating boxes with gaps between them. The domains partition one IP; draw them sharing edges inside one boundary.
- A dashed IP boundary, or solid domain lines. Solid is the module edge; dashed is a clock boundary.
- Upper-cased or prettified clock and signal names (`CLK CORE`, `DMA Busy`). Use the RTL names.
- A clock wire routed to every block. The domain is the clock: its header names it once.
- One reset line per flop or per block. One synchronizer per domain, fed by one tree.
- Accent on every async FIFO "because CDC is important". One crossing is the focus.

## Examples

- `assets/example-clock-domains.html` — UART DMA bridge: `pclk · 100 MHz` register block, `clk_core · 400 MHz` DMA engine, `clk_uart · 48 MHz` UART core; pulse sync, 2-FF sync, req/ack handshake on the 16-bit baud divisor (accent), TX and RX async FIFOs, and a reset tree with one synchronizer per domain, doc-inline
