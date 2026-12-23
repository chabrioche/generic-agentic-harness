# Memory Map

**Best for:** the address space of a bus, a subsystem, or an SoC as seen by one master: where each block's register window, memory, or aperture sits, how big it is, and which ranges are reserved. The figure an integration guide or a programmer's model opens with.

**Not this type:**
- The bit fields inside one block's registers → [`type-register-map.md`](type-register-map.md). A memory map stops at the region; the register map starts at the offset.
- Software or hardware abstraction levels that merely stack → [`type-layers.md`](type-layers.md). Layers have no addresses.
- How the blocks connect (buses, ports, protocols) → [`type-block.md`](type-block.md).

## Layout conventions

- **One vertical address column.** Regions are full-width stacked bands, same x, same width (280–320px). Pick one direction and hold it: **high addresses at the top** is the default (it matches most SoC datasheets); low at the top is a variant you state in the caption. Never mix directions between the main column and a zoom.
- **Addresses on the left edge, in the `sublabel` role, ink, right-aligned** 12px left of the column: the region's **end** address just inside its top edge (baseline `y + 12`), its **start** address just inside its bottom edge (baseline `y + h - 5`). Write addresses at full bus width with an underscore every four digits: `0x4000_0000`, `0x4000_FFFF`. Never shorten one to `0x4000` in the same figure.
- **Size on the right edge**, `sublabel` role, `muted`, left-aligned 12px right of the column and vertically centered on the band: `4 KiB`, `256 KiB`, `512 MiB`, `2 GiB`. Binary units only (KiB, MiB, GiB). A reserved gap that is not a round size gets `~512 MiB`.
- **Inside the band:** the region name in the `node-name` role at `x + 16`, with an optional `sublabel` line under it for the port and protocol (`AXI4-Lite · registers`, `APB4 · 16 slots of 4 KiB`, `QSPI · read-only`).
- **Column headers** above the column in the `eyebrow` role: `ADDRESS`, `REGION`, `SIZE`.
- **Reserved gaps are bands too.** Every hole in the address space gets a band with the `hatch` fill, a `muted` stroke, and a `muted` name (`Reserved`). A figure with an unexplained jump between two addresses is wrong. Say in the legend what an access there does (`DECERR on access`, `reads 0, writes ignored`).
- **Band heights are for reading, not to scale.** Proportional heights fail as soon as sizes differ by orders of magnitude: a 4 KiB register window next to a 2 GiB DDR window would be under a pixel tall. Give mapped regions 48–72px by importance, give reserved gaps 48px (64px in a zoom, where they also carry their range as a sublabel above the break marker), and keep the column visually honest with two devices:
  1. a **break marker** (zig-zag paper strip, below) across every band drawn much shorter than its share of the address space, typically every large reserved gap;
  2. a caption in the legend strip: *Not to scale. High addresses at the top.*
- **Zoom-in callout (optional).** To show the sub-regions of one region (the slots of a peripheral window), draw a second, shorter column to the right inside a faint dashed zone, with an eyebrow above it naming the window and its base (`APB WINDOW · 0x4000_0000 · DETAIL`). Link the source band to the zone with **one straight horizontal connector**, dashed `muted` with the `arrow` marker, leaving the source band's right edge and landing on the zone's left edge. Never draw the classic diagonal "funnel" lines: they break the orthogonal connector rule. Because the zoom's left edge receives the connector, put each sub-region's absolute range **inside** its band as the sublabel (`0x4000_1000 – 0x4000_1FFF`) and its size right-aligned inside the band.
- **Accent** on the region the document is about (the IP's register window, the zoomed window), at most two bands across the main column and the zoom.

## Required primitives

### Hatch pattern for reserved ranges (in `<defs>`)

```svg
<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
  <rect width="6" height="6" fill="{ink @ 0.03}"/>
  <line x1="0" y1="0" x2="0" y2="6" stroke="{ink @ 0.22}" stroke-width="1"/>
</pattern>
```

### Region band

Draw bands in this order so shared edges come out right: reserved bands, then mapped regions, then the focal band last.

```svg
<!-- Mapped region (backend treatment) -->
<rect x="X" y="Y" width="W" height="H" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<text x="X+16" y="Y+H/2-2" fill="{ink}" font-size="14" font-weight="600"
      font-family="{node-name}">DMA controller</text>
<text x="X+16" y="Y+H/2+12" fill="{muted}" font-size="11"
      font-family="{sublabel}">AXI4-Lite · registers</text>

<!-- Addresses: end at the top, start at the bottom, right-aligned left of the column -->
<text x="X-12" y="Y+12" fill="{ink}" font-size="11" font-family="{sublabel}"
      text-anchor="end">0x4001_0FFF</text>
<text x="X-12" y="Y+H-5" fill="{ink}" font-size="11" font-family="{sublabel}"
      text-anchor="end">0x4001_0000</text>

<!-- Size, vertically centered right of the column -->
<text x="X+W+12" y="Y+H/2+3" fill="{muted}" font-size="11"
      font-family="{sublabel}">4 KiB</text>
```

```svg
<!-- Focal region (1–2 max) -->
<rect x="X" y="Y" width="W" height="H" fill="{accent-tint}" stroke="{accent}" stroke-width="1.2"/>
```

### Reserved band with a break marker

The break marker is a paper strip with zig-zag edges laid across the band, 4px wider than the column on each side, below the `Reserved` name. Generate the points on a step of 8px with an amplitude of 4px; the bottom edge is the top edge shifted down 6px.

```svg
<rect x="X" y="Y" width="W" height="48" fill="url(#hatch)" stroke="{muted}" stroke-width="1"/>
<text x="X+16" y="Y+20" fill="{muted}" font-size="14" font-weight="600"
      font-family="{node-name}">Reserved</text>

<!-- Break marker at Y+30: strip from X-4 to X+W+4 -->
<polygon points="X-4,Y+30 X+4,Y+34 X+12,Y+30 … X+W+4,Y+34  X+W+4,Y+40 … X+4,Y+40 X-4,Y+36"
         fill="{paper}"/>
<polyline points="X-4,Y+30 X+4,Y+34 X+12,Y+30 … X+W+4,Y+34"
          fill="none" stroke="{muted}" stroke-width="1"/>
<polyline points="X-4,Y+36 X+4,Y+40 X+12,Y+36 … X+W+4,Y+40"
          fill="none" stroke="{muted}" stroke-width="1"/>
```

### Zoom-in callout

```svg
<!-- Zone around the detail column: faint dashed frame, drawn before the connector -->
<rect x="ZX-16" y="ZY-16" width="ZW+32" height="ZH+32" rx="8"
      fill="{ink @ 0.02}" stroke="{ink @ 0.22}" stroke-width="1" stroke-dasharray="4,3"/>
<text x="ZX-16" y="ZY-28" fill="{muted}" font-size="10" font-family="{eyebrow}"
      letter-spacing="0.18em">APB WINDOW · 0x4000_0000 · DETAIL</text>

<!-- One horizontal connector from the source band's right edge to the zone -->
<line x1="X+W" y1="CY" x2="ZX-16" y2="CY" stroke="{muted}" stroke-width="1"
      stroke-dasharray="5,4" marker-end="url(#arrow)"/>
<rect x="LX-36" y="CY-22" width="72" height="14" fill="{paper}"/>
<text x="LX" y="CY-11" fill="{muted}" font-size="11" font-family="{arrow-label}"
      text-anchor="middle" letter-spacing="0.06em">EXPANDED</text>

<!-- Sub-region: name, absolute range inside, size right-aligned inside -->
<rect x="ZX" y="Y" width="ZW" height="48" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<text x="ZX+16" y="Y+20" fill="{ink}" font-size="14" font-weight="600"
      font-family="{node-name}">SPI0</text>
<text x="ZX+16" y="Y+34" fill="{muted}" font-size="11"
      font-family="{sublabel}">0x4000_1000 – 0x4000_1FFF</text>
<text x="ZX+ZW-16" y="Y+27" fill="{muted}" font-size="11" font-family="{sublabel}"
      text-anchor="end">4 KiB</text>
```

Pick the connector's y inside the source band, at least 8px from its corners, and clear of the size label (the label sits on the band center, so run the connector 12–16px below it).

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "memory map". Reserved gaps and slots count, and the accent limit covers the main column and the zoom together. Past the limits, draw a system overview with each peripheral window as one band, then one figure per window.

## Anti-patterns

- Proportional band heights across orders of magnitude: the small register windows, which are what the reader looks for, vanish.
- Compressed bands with no break marker and no "not to scale" caption: the figure lies about the space.
- A jump in the addresses with no reserved band covering it.
- Mixed address formats (`0x40000000`, `0x4000_0000`, `4000h`) or mixed units (`65536 B` next to `64 KiB`).
- Start and end addresses that do not add up to the stated size, or adjacent bands that overlap or leave a one-byte gap.
- Diagonal funnel lines from a region to its zoom.
- High addresses at the top in one column and at the bottom in the zoom.
- Register fields drawn inside a band: that is a register map.

## Examples

- `assets/example-memory-map.html` — minimal light (32-bit sensor-hub SoC, APB window expanded into its peripheral slots)
