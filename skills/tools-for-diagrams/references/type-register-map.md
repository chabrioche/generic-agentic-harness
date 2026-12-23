# Register Map

**Best for:** the software-visible registers of one IP block — which fields sit in which bits of each 32-bit register, what access each field has, and what every register reads after reset. The figure an integration guide or driver writer looks up: offset, field position and width, access type, reset value, on one shared bit scale.

**Not this type:** the address space of several blocks or memories (where each block's register window lives) is a Memory map, see [`type-memory-map.md`](type-memory-map.md). A protocol layer stack is Layers ([`type-layers.md`](type-layers.md)). When only field names and descriptions matter, with no position to read, use a table in the document. Field descriptions, side effects and reset rationale belong in the register description table next to the figure, not inside the cells.

## Layout conventions

- **One row per register**, all rows the same width and the same horizontal bit scale. Rows run top to bottom in ascending offset.
- **Left column**: the offset in mono (`0x00`, `sublabel` role, `muted`), the register name in the `node-name` role (`CTRL`), and optionally a short long name in mono below (`control`, `soft`).
- **Bit-index scale on top and repeated under the last row**: one label per bit, MSB on the left (`31 … 0`), each label centered on its bit column. A baseline next to the labels (under them on top, over them at the bottom) with a short tick at every byte boundary (31|24, 23|16, 15|8, 7|0) and at both ends. This is the hardware convention: bit 31 is the most significant and sits leftmost. If the source numbers bits the other way, state it visibly in the source line.
- **Every cell carries its own bit indices**, so a reader never counts columns up to the scale: in 9px mono `soft` on the top line of the cell (baseline `TOP+10`), a field of 2 bits or more shows its MSB at the top-left corner (`x+3`, start-anchored) and its LSB at the top-right corner (`x+w−3`, end-anchored); a 1-bit cell shows its single index centered. Reserved cells follow the same rule.
- **Bit ticks on every row**: at every internal bit boundary inside a cell (field or reserved), a 5px tick down from the top edge and a 5px tick up from the bottom edge, `ink @ 0.35`, stroke 0.8; at byte boundaries (between bits 24|23, 16|15, 8|7) the ticks are 9px. Ticks never reach the field name. A cell's own edges need no tick.
- **Byte guides**: faint dashed vertical hairlines (`ink @ 0.12`, dash `2,3`) at `x0 + 8k·s`, `k = 0..4`, drawn first, from the top scale baseline to the bottom scale baseline. The opaque cells hide them; they show in the gaps between rows and carry the byte columns from scale to scale.
- **Fields positioned by bit**, never by label length. With left edge `x0` and pixels per bit `s`, a field `[msb:lsb]` draws at `x = x0 + (31 − msb) × s`, `width = (msb − lsb + 1) × s`. At `s = 28` a 32-bit row is 896px wide. Adjacent fields share an edge; no gutter.
- **Every bit is covered** exactly once per row, in order. Unused bits are an explicit reserved cell with its range, never a gap.
- **Field cell content**: the bit indices on the top line (see above), then centered the field name (mono, 11px, weight 600, `ink`) at `TOP+34` and the access type under it (`arrow-label` role, `muted`) at `TOP+48`. No `[msb:lsb]` text line: the edge indices already give the range.
- **Access codes**: `RW` read/write, `RO` read-only, `WO` write-only (reads 0), `W1C` write 1 to clear. Use the source's own codes if it has others (`W1S`, `RC`, `RW1S`) and define each one in the legend strip.
- **Reserved bits**: hatched fill (diagonal `ink @ 0.16` over `paper`), `muted` 0.8 stroke, edge indices and bit ticks like a field, `RSVD` centered at `TOP+34` in `muted`. The legend states what reserved bits read and how to write them.
- **Reset value per register** on the right, right-aligned, mono, full 32-bit hex with an underscore every 4 digits (`0x0000_0364`). It must equal the field resets packed at their positions.
- **Accent** on one field (two at most): the one the text is about — a sticky W1C flag, a field with a side effect on read, a field whose reset value matters.
- **Legend strip** in the bottom 60px: the cell keys (field, reserved), the access codes, the tick key (bit boundary, byte boundary), and one source line (block, bus, register width, what the offsets are relative to).
- **Canvas**: `doc-wide` (`0 0 1280 720`). Rows 72px tall on an 88px pitch fit six registers between the two scales (top baseline at y 96, first row at 112, last row ending at 624, bottom baseline at 636 with labels at 652) and the legend (from 668).

## Primitives

### Bit-index scale

```svg
<!-- One label per bit, centered on its column; MSB left. cx = x0 + (31 - b) * s + s/2 -->
<text x="246" y="88" fill="{muted}" font-size="9" font-family="{sublabel}" text-anchor="middle">31</text>
<!-- ... -->
<text x="1114" y="88" fill="{muted}" font-size="9" font-family="{sublabel}" text-anchor="middle">0</text>
<!-- Baseline and byte-boundary ticks at x0 + k * 8 * s, k = 0..4 -->
<line x1="232" y1="96" x2="1128" y2="96" stroke="{muted}" stroke-width="1"/>
<line x1="232" y1="92" x2="232" y2="100" stroke="{muted}" stroke-width="1"/>
<!-- Repeated under the last row (ends at 624): baseline first, labels under it -->
<line x1="232" y1="636" x2="1128" y2="636" stroke="{muted}" stroke-width="1"/>
<line x1="232" y1="632" x2="232" y2="640" stroke="{muted}" stroke-width="1"/>
<text x="246" y="652" fill="{muted}" font-size="9" font-family="{sublabel}" text-anchor="middle">31</text>
<!-- ... same labels and byte ticks as on top -->
```

### Bit ticks and guides

```svg
<!-- Byte guides: drawn first, before any row, from scale baseline to scale baseline -->
<line x1="456" y1="96" x2="456" y2="636" stroke="{ink @ 0.12}" stroke-width="1" stroke-dasharray="2,3"/>
<!-- one per x0 + 8k*s, k = 0..4: 232, 456, 680, 904, 1128 -->

<!-- Inside a cell, after its rect: one pair per internal bit boundary.
     Boundary between bit b and b-1: x = x0 + (32 - b) * s -->
<line x1="708" y1="TOP" x2="708" y2="TOP+5" stroke="{ink @ 0.35}" stroke-width="0.8"/>
<line x1="708" y1="TOP+67" x2="708" y2="TOP+72" stroke="{ink @ 0.35}" stroke-width="0.8"/>
<!-- Byte boundary (24|23, 16|15, 8|7): 9px instead of 5px -->
<line x1="904" y1="TOP" x2="904" y2="TOP+9" stroke="{ink @ 0.35}" stroke-width="0.8"/>
<line x1="904" y1="TOP+63" x2="904" y2="TOP+72" stroke="{ink @ 0.35}" stroke-width="0.8"/>
```

The ticks stop at `TOP+9` and start again at `TOP+63`; the name (`TOP+34`) and access (`TOP+48`) lines sit between them and are never struck. The edge indices sit beside the cell edges, at least one bit column away from the first tick.

### Register label and reset value

```svg
<text x="40" y="TOP+24" fill="{muted}" font-size="11" font-family="{sublabel}">0x08</text>
<text x="40" y="TOP+42" fill="{ink}" font-size="14" font-weight="600" font-family="{node-name}">BAUD</text>
<text x="40" y="TOP+58" fill="{soft}" font-size="11" font-family="{sublabel}">baud divisor</text>
<text x="1240" y="TOP+42" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">0x0000_0364</text>
```

### Field cell

```svg
<!-- [15:4] at s = 28: x = 232 + 16*28 = 680, width = 12*28 = 336 -->
<!-- fill #ffffff is the `backend` treatment: a plain field -->
<rect x="680" y="TOP" width="336" height="72" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<!-- bit ticks at every internal boundary go here (see Bit ticks and guides) -->
<!-- edge indices: MSB top-left, LSB top-right -->
<text x="683" y="TOP+10" fill="{soft}" font-size="9" font-family="{sublabel}">15</text>
<text x="1013" y="TOP+10" fill="{soft}" font-size="9" font-family="{sublabel}" text-anchor="end">4</text>
<text x="848" y="TOP+34" fill="{ink}" font-size="11" font-weight="600" font-family="{sublabel}" text-anchor="middle">DIV_INT</text>
<text x="848" y="TOP+48" fill="{muted}" font-size="10" font-family="{arrow-label}" text-anchor="middle">RW</text>

<!-- 1-bit field [2]: x = 232 + 29*28 = 1044, its single index centered -->
<rect x="1044" y="TOP" width="28" height="72" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<text x="1058" y="TOP+10" fill="{soft}" font-size="9" font-family="{sublabel}" text-anchor="middle">2</text>
<text x="1058" y="TOP+34" fill="{ink}" font-size="10" font-weight="600" font-family="{sublabel}" text-anchor="middle">RXEN</text>
<text x="1058" y="TOP+48" fill="{muted}" font-size="10" font-family="{arrow-label}" text-anchor="middle">RW</text>
```

A 1-bit cell is 28px wide: keep its name to 4 characters (`RXNE`, `TXEN`). If the real name is longer, use the abbreviation in the cell and spell it out in the register description table.

### Reserved cell

```svg
<defs>
  <pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse">
    <rect width="8" height="8" fill="{paper}"/>
    <path d="M -2,2 L 2,-2 M 0,8 L 8,0 M 6,10 L 10,6" stroke="{ink @ 0.16}" stroke-width="1"/>
  </pattern>
</defs>
<rect x="232" y="TOP" width="448" height="72" fill="url(#hatch)" stroke="{muted}" stroke-width="0.8"/>
<!-- bit ticks as in a field cell -->
<text x="235" y="TOP+10" fill="{soft}" font-size="9" font-family="{sublabel}">31</text>
<text x="677" y="TOP+10" fill="{soft}" font-size="9" font-family="{sublabel}" text-anchor="end">16</text>
<text x="456" y="TOP+34" fill="{muted}" font-size="10" font-family="{arrow-label}" text-anchor="middle" letter-spacing="0.06em">RSVD</text>
```

The hatch is built from a path, not a `patternTransform`, so every renderer and exporter draws it the same. Dark mode: the inversion rule applies, the hatch stroke becomes `rgba(245,245,245,0.16)` over the dark `paper`.

### Focal field

```svg
<!-- Paint it last in its row, so a neighbour's shared edge does not cover the accent stroke -->
<rect x="1016" y="TOP" width="28" height="72" fill="{accent-tint}" stroke="{accent}" stroke-width="1.2"/>
<text x="1030" y="TOP+10" fill="{soft}" font-size="9" font-family="{sublabel}" text-anchor="middle">3</text>
<text x="1030" y="TOP+34" fill="{ink}" font-size="11" font-weight="600" font-family="{sublabel}" text-anchor="middle">OVR</text>
<text x="1030" y="TOP+48" fill="{accent}" font-size="10" font-family="{arrow-label}" text-anchor="middle">W1C</text>
```

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "register map".

- A larger map is split by function (control and status, interrupts, data path, debug) into several figures with the same bit scale, each titled with its offset range.
- Reserved runs count as cells. A register with more fields gets its own figure, or its field list goes to a table.
- Do not mix widths on one scale. A 64-bit register is drawn as two rows, `_LO` and `_HI`, each with its own offset.
- Field names of 1-bit cells: 4 characters at most, at 10px. Never widen a field to fit a label.
- One accent element is enough on most maps.

## Anti-patterns

- Field widths chosen to fit their labels instead of their bit count: a 12-bit field must be twelve times as wide as a 1-bit field.
- Gaps where reserved bits should be, or two fields claiming the same bit.
- A cell whose bits can only be read by counting columns up to the scale: every cell shows its own edge indices, and every row its bit ticks.
- Bit 0 on the left with no statement: readers of hardware specs expect MSB left.
- A reset value that does not match the field resets packed at their positions (`DIV_INT = 0x36`, `DIV_FRAC = 0x4` gives `0x0000_0364`).
- Access types missing on some fields, or codes used without a legend.
- Descriptions, enum values or side effects crammed into the cells: they belong in the register description table.
- Vertical or rotated field names to squeeze a long name into a 1-bit cell.
- Several registers of different blocks on one figure: that is a Memory map question.

## Examples

- `assets/example-register-map.html` — minimal light: the six registers of an illustrative APB UART (CTRL, STATUS, BAUD, INT_EN, INT_STAT, DATA), focal W1C overrun flag.
