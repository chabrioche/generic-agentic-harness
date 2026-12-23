# IP block diagram

**Best for:** the top level of a hardware IP in a spec, an integration guide, or a design note: the IP boundary, its 3–6 sub-blocks, every port on the boundary with its name, width, and direction, and the interfaces that join them. The reader should be able to wire the IP into a subsystem from this figure alone.

**Not this type:**
- System-level software or service architecture (what talks to what over a network) → [`type-architecture.md`](type-architecture.md).
- Which blocks run on which clock and how signals cross between clocks → [`type-clock-domains.md`](type-clock-domains.md).
- The registers, muxes, and adders inside one block → [`type-datapath.md`](type-datapath.md).

## Layout conventions

- **One IP boundary.** A single large rect, `rx=8`, fill `ink @ 0.02`, solid stroke `ink @ 0.45` at 1.2px: the edge of the RTL module is real, so it is solid, never dashed like a zone. An `eyebrow`-role label (`DMA_CTRL · IP TOP`) sits on a `paper` mask over the top edge, left-aligned. Draw it first, before connectors and blocks.
- **Parameters** that change the ports or the block count (`NUM_CH = 4 · DATA_W = 64`) go in one `sublabel`-role line, `soft`, inside the top-right corner of the boundary. Nowhere else.
- **Sub-blocks** inside the boundary: the standard node box (tag, name in the `node-name` role, instance name in the `sublabel` role, e.g. `u_csr · 18 regs`). Lay them out on columns that follow the main data path, left → right: slave/config interface on the left, master/output interface on the right.
- **Ports sit on the boundary edges**, grouped by side:
  - Left edge: inputs and slave interfaces (`s_axi_*`, `dma_req[3:0]`), plus the outputs that pair with them (`dma_ack[3:0]`).
  - Right edge: outputs and master interfaces (`m_axi_*`, `irq`, `data_o[31:0]`).
  - Bottom edge: clock and reset, grouped (see below). Top edge: test or debug ports if any.
- **Port name outside the boundary**, at the end of the stub, in the `sublabel` role, `ink`: the RTL name with its width (`data_o[31:0]`, `irq`, `s_axi_*` for a whole interface). An optional second line in `soft` gives the role (`32-bit slave`, `level, high`). Never put port names inside the boundary: they collide with the sub-blocks.
- **Interface buses are thick, single-bit signals are thin.**
  - Bus (AXI4, AXI4-Lite, APB, AXI-Stream, any bundle of signals): `stroke-width="3"`, `ink`, labeled with the protocol in the `arrow-label` role (`AXI4-LITE`, `APB`, `AXIS`), on a mask 6–10px above the line.
  - Single-bit signal or narrow vector: `stroke-width="1.2"`, `muted`. A vector shows its width in the port name, not with a second label.
- **Clock and reset are annotated, not routed.** Draw `clk` and `rst_n` as two pin stubs grouped on the bottom edge under one `CLOCK / RESET` eyebrow, with the same pin glyph as every other port (see Pin glyph), and write one `soft` mono line inside the boundary saying where they go (`clk, rst_n → all blocks · one clock domain`). Routing a clock wire to every block doubles the connector count and tells the reader nothing. If the IP has more than one clock, this figure names them on their pins and the domains go in a Clock & reset domains figure.
- **Focal rule.** Accent goes on the block the figure is about (the core engine) and, at most, the one interface that carries the main data path. Two accent elements, no more.

## Required primitives

### Pin glyph (direction on the boundary)

A filled triangle centered on the boundary line, pointing the way the signal travels. Input: points into the IP. Output: points out. The port wire itself carries **no arrowhead**: the pin gives the direction, and a second arrowhead at the block reads as two signals. Bus pins are larger (6px half-size) than single-bit pins (4px).

Clock and reset pins follow the same rule as every other port: same triangle, same size, same color as a single-bit pin, centered on the boundary. Their wire runs through the boundary and ends 8px inside it, exactly as a port wire continues to its block, so the triangle sits mid-wire. A wire that stops at the boundary with the triangle on its end reads as an arrowhead, not as a pin.

```svg
<!-- Input on the left edge at (bx, y): points right, into the IP -->
<polygon points="{bx-4},{y-4} {bx+4},{y} {bx-4},{y+4}" fill="{muted}"/>
<!-- Output on the left edge: points left, out of the IP -->
<polygon points="{bx+4},{y-4} {bx-4},{y} {bx+4},{y+4}" fill="{muted}"/>
<!-- Bus input: 6px half-size, ink -->
<polygon points="{bx-6},{y-6} {bx+6},{y} {bx-6},{y+6}" fill="{ink}"/>
<!-- Clock / reset on the bottom edge at (x, by): points up, into the IP.
     The wire runs from 40px below the edge to 8px inside it, through the triangle. -->
<line x1="{x}" y1="{by+40}" x2="{x}" y2="{by-8}" stroke="{muted}" stroke-width="1.2"/>
<polygon points="{x-4},{by+4} {x},{by-4} {x+4},{by+4}" fill="{muted}"/>
```

### Port wire and port name

One straight line from the stub end (48px outside the boundary) to the block edge, on a shared y so it never bends. The name sits 8px beyond the stub end, right-aligned on the left side, left-aligned on the right side.

```svg
<!-- Single-bit input, left edge at bx, block left edge at x_blk -->
<line x1="{bx-48}" y1="{y}" x2="{x_blk}" y2="{y}" stroke="{muted}" stroke-width="1.2"/>
<text x="{bx-56}" y="{y-1}" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">dma_req[3:0]</text>

<!-- Bus output, right edge at bx, block right edge at x_blk -->
<line x1="{x_blk}" y1="{y}" x2="{bx+48}" y2="{y}" stroke="{ink}" stroke-width="3"/>
<text x="{bx+56}" y="{y-1}" fill="{ink}" font-size="11" font-family="{sublabel}">m_axi_*</text>
<text x="{bx+56}" y="{y+11}" fill="{soft}" font-size="10" font-family="{sublabel}">64-bit master</text>
```

### Protocol label on a bus

Centered on the segment between the boundary and the block, on a `paper` mask whose bottom edge sits 6–10px above the stroke (the stroke is 3px, so count from its edge).

```svg
<rect x="{cx-32}" y="{y-22}" width="64" height="14" rx="2" fill="{paper}"/>
<text x="{cx}" y="{y-11}" fill="{ink}" font-size="11" font-family="{arrow-label}"
      text-anchor="middle" letter-spacing="0.06em">AXI4-LITE</text>
```

### Internal bus between two blocks

Same 3px stroke. A bus that carries traffic both ways (read and write data) gets an arrowhead at each end with a marker sized in user space, so the 3px stroke does not blow it up three times:

```svg
<marker id="arrow-bus" markerWidth="10" markerHeight="8" refX="9" refY="4"
        orient="auto-start-reverse" markerUnits="userSpaceOnUse">
  <polygon points="0 0, 10 4, 0 8" fill="{ink}"/>
</marker>
<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{ink}" stroke-width="3"
      marker-start="url(#arrow-bus)" marker-end="url(#arrow-bus)"/>
```

Internal single-bit or narrow control signals between blocks (`CH GRANT`, `DONE · ERR`) are ordinary `muted` 1.2px connectors with the `arrow` marker, routed with the orthogonal elbow and port-selection rules in [`type-architecture.md`](type-architecture.md).

### IP boundary and parameter line

```svg
<rect x="{X}" y="{Y}" width="{W}" height="{H}" rx="8"
      fill="{ink @ 0.02}" stroke="{ink @ 0.45}" stroke-width="1.2"/>
<rect x="{X+16}" y="{Y-6}" width="{label_w}" height="14" rx="2" fill="{paper}"/>
<text x="{X+16+label_w/2}" y="{Y+3}" fill="{soft}" font-size="10" font-family="{eyebrow}"
      text-anchor="middle" letter-spacing="0.14em">DMA_CTRL · IP TOP</text>
<text x="{X+W-16}" y="{Y+24}" fill="{soft}" font-size="10" font-family="{sublabel}"
      text-anchor="end" letter-spacing="0.06em">NUM_CH = 4 · DATA_W = 64</text>
```

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "IP block". An interface bus counts as one port. Past them, draw one top-level figure with the sub-blocks only, plus one figure per busy sub-block.

## Anti-patterns

- Clock and reset wires drawn to every sub-block. Annotate once on the boundary instead.
- Every AXI channel (AW, W, B, AR, R) drawn as its own line. One interface = one thick bus with its protocol label; the channels belong in a timing or sequence figure.
- Port names inside the boundary, or ports floating off the boundary edge with no stub.
- A port with no width (`data_o` where the RTL says `data_o[31:0]`). The width is what the integrator copies.
- Direction shown twice: a pin triangle and an arrowhead on the same port wire.
- Clock or reset pin drawn differently from the other ports, or with its wire ending on the triangle (reads as an arrowhead).
- Bus and single-bit signals at the same stroke weight. The weight is the only cue that a line is a bundle.
- Sub-blocks that are not RTL instances (a "logic" box, a "glue" box). Every block maps to an instance name.
- Mixing system-level software components into the IP figure.

## Examples

- `assets/example-block.html` — four-channel DMA controller (`dma_ctrl`): AXI4-Lite register slave, channel scheduler, transfer engine, AXI4 master port, interrupt controller, doc-wide
