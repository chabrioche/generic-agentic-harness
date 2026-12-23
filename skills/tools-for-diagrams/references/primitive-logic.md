# Logic symbols (primitive)

A gate-level symbol library for hardware diagrams: gates, bubbles, tri-state buffers, latches, flip-flops, the datapath register, multiplexers, decoders, adders, and sequential blocks. Each entry gives one SVG snippet with exact local coordinates. The gallery `assets/logic-symbols.html` draws every symbol below with the same geometry; open it to see them before copying.

Shapes follow **IEEE Std 91 distinctive shapes** (the ANSI shapes). The rectangular IEC 60617 style is an alternative for documents that already use it; see [IEC 60617 alternative](#iec-60617-alternative). Never mix the two in one document.

## Conventions

- **Wrapper.** Every symbol is a group in local coordinates, placed with a translate only: `<g class="sym" transform="translate(X,Y)">`. Keep `X` and `Y` on the 4px grid. Do not scale or rotate a symbol: signal flow is left to right.
- **Body.** The outline that encloses the symbol carries `class="body"`, fill `#ffffff` (the `backend` treatment of [`style-guide.md`](style-guide.md)), stroke `{ink}` width 1. It is opaque, so draw wires first and symbols on top. The geometry checker treats each body as a node.
- **Pins.** Pin stubs are 8px `{ink}` lines, stroke 1, and belong to the symbol: they never carry `class="wire"`. Input pin tips are at `x=0`, inputs 16px apart; the output sits on the body's centre line. A wire starts or ends exactly at a pin tip, never inside a body.
- **Curve pin ends.** Coordinates are on the 4px grid except where a stub meets a curved back: x=11 on the OR back curve, x=14 on the OR3 middle row, x=7 on the XOR extra curve, and the OR input bubble (stub to x=3, bubble at cx=7). Two marks are off the grid by design: the clock triangle spans the pin row ±6 and the Q̅ overbar runs from x=47 to x=52.
- **Bubbles.** Inversion bubble: `r=4`, fill `#ffffff`, stroke `{ink}` 1, tangent to the body. On an output the stub starts after the bubble. On an input the bubble takes the stub's place, so its outer edge is the pin tip. A filled dot is a junction, never an inversion.
- **Pin letters.** Mono 10px `{muted}` inside the body, 4px from the edge (`x=12` start-anchored on the left, `x=52` end-anchored on the right), baseline 3px below the pin row. Gates carry no letters.
- **Headers.** Rectangular blocks (DEC, ENC, PRI, HA, FA, SRG, CTR, SYNC2, ICG) put their function as a mono 10px `{ink}` weight 500 header at `y=12`; their pins start at `y=24`.
- **Instance names.** Flops and latches: mono 11px `{muted}` above the box, left-aligned at `(8,-6)`, written as in the RTL with its width when it has one (`cnt_q[3:0]`). On a flop with a top-edge S pin, put the name right of the pin instead, start-anchored at `(40,-6)`, so it clears the S bubble or stub and the S wire at x=32.
- **Clock.** Edge-triggered inputs carry the dynamic indicator: a triangle `polyline` inside the box on the **left** edge, centred on the clock pin (`8,42 16,48 8,54` for a pin at y=48). Latches and the ICG cell have none.
- **Asynchronous set and reset.** Set on the top edge, reset on the bottom edge, at the box centre, letters `S` and `R` inside. Bubble when active low.
- **Inverted output.** Written Q with a drawn overbar line, never with `text-decoration` or a combining character in SVG text (the bars in the pin table below are prose only).
- `{ink}`, `{muted}`, `{soft}` and `{paper}` are style-guide tokens; `{sublabel}` is the mono stack and `{node-name}` the sans stack.

## Pin table

Pin tips in local coordinates (add the group's translate). A bar over a name marks an active-low pin.

| Symbol | Pins |
|---|---|
| BUF | A (0,16) · Y (48,16) |
| NOT | A (0,16) · Y (56,16) |
| AND2 | A (0,8) · B (0,24) · Y (48,16) |
| AND3 | A (0,8) · B (0,24) · C (0,40) · Y (56,24) |
| NAND2 | A (0,8) · B (0,24) · Y (56,16) |
| NAND3 | A (0,8) · B (0,24) · C (0,40) · Y (64,24) |
| OR2 | A (0,8) · B (0,24) · Y (56,16) |
| OR3 | A (0,8) · B (0,24) · C (0,40) · Y (64,24) |
| NOR2 | A (0,8) · B (0,24) · Y (64,16) |
| NOR3 | A (0,8) · B (0,24) · C (0,40) · Y (72,24) |
| XOR2 | A (0,8) · B (0,24) · Y (56,16) |
| XNOR2 | A (0,8) · B (0,24) · Y (64,16) |
| AND2, input B inverted | A (0,8) · B̅ (0,24), bubble edge · Y (48,16) |
| OR2, input A inverted | A̅ (0,8) · B (0,24) · Y (56,16) |
| Tri-state buffer, EN active high | A (0,16) · EN (24,40) · Y (48,16) |
| Tri-state buffer, EN active low | A (0,16) · EN̅ (24,40) · Y (48,16) |
| D latch | D (0,16) · G (0,48) · Q (64,16) |
| D latch, G active low | D (0,16) · G̅ (0,48), bubble edge · Q (64,16) |
| DFF | D (0,16) · clock (0,48) · Q (64,16) |
| DFF with enable | D (0,16) · EN (0,32) · clock (0,48) · Q (64,16) |
| DFF, async reset active low | D (0,16) · clock (0,48) · R̅ (32,72), bubble edge · Q (64,16) |
| DFF, async set and reset active low | S̅ (32,-8), bubble edge · D (0,16) · clock (0,48) · R̅ (32,72), bubble edge · Q (64,16) |
| DFF with Q and inverted Q | D (0,16) · clock (0,48) · Q (64,16) · Q̅ (64,48) |
| Datapath register, 80×64 | D (0,32) · Q (80,32) · EN (40,0) · R̅ (40,72), bubble edge · clock: triangle only, annotated |
| MUX 2:1 | in0 (0,20) · in1 (0,60) · Y (48,40) · sel (24,88) |
| MUX 4:1 | in0 (0,20) · in1 (0,60) · in2 (0,100) · in3 (0,140) · Y (48,80) · sel[1:0] (24,168) |
| DEMUX 1:2 | A (0,40) · Y0 (48,20) · Y1 (48,60) · sel (24,88) |
| DEC 2:4 | A0 (0,24) · A1 (0,40) · EN (0,72) · Y0 (64,24) · Y1 (64,40) · Y2 (64,56) · Y3 (64,72) |
| ENC 4:2 | I0 (0,24) · I1 (0,40) · I2 (0,56) · I3 (0,72) · A0 (64,24) · A1 (64,40) |
| PRI 4:2 | I0 (0,24) · I1 (0,40) · I2 (0,56) · I3 (0,72) · A0 (64,24) · A1 (64,40) · V (64,72) |
| Half adder | A (0,24) · B (0,40) · S (64,24) · CO (64,40) |
| Full adder | A (0,24) · B (0,40) · CI (0,56) · S (64,24) · CO (64,56) |
| Comparator | A (0,16) · B (0,32) · Y (64,24) |
| SRG4 shift register | D (0,24) · clock (0,72) · Q0 (64,24) · Q1 (64,40) · Q2 (64,56) · Q3 (64,72) |
| CTR4 counter | EN (0,24) · CLR (0,40) · clock (0,72) · Q0 (64,24) · Q1 (64,40) · Q2 (64,56) · Q3 (64,72) |
| SYNC2 synchronizer | D (0,24) · clock (0,48) · Q (64,24) |
| ICG clock gate | EN (0,24) · SE (0,40) · CK (0,56) · GCK (64,40) |

## Gates

IEEE 91 distinctive shapes. Input pin tips at x=0, 16px pitch; output on the centre line.

### BUF

Buffer (BUF). Pins: A (0,16) · Y (48,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="16" x2="48" y2="16" stroke="{ink}" stroke-width="1"/>
  <polygon class="body" points="8,0 40,16 8,32" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### NOT

Inverter (NOT). Pins: A (0,16) · Y (56,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="48" y1="16" x2="56" y2="16" stroke="{ink}" stroke-width="1"/>
  <polygon class="body" points="8,0 40,16 8,32" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="44" cy="16" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### AND2

Two-input AND gate (AND2). Pins: A (0,8) · B (0,24) · Y (48,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="8" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="16" x2="48" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 H24 A16,16 0 0 1 24,32 H8 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### AND3

Three-input AND gate (AND3). Pins: A (0,8) · B (0,24) · C (0,40) · Y (56,24).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="8" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="48" y1="24" x2="56" y2="24" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 H24 A24,24 0 0 1 24,48 H8 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### NAND2

Two-input NAND gate (NAND2). Pins: A (0,8) · B (0,24) · Y (56,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="8" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="48" y1="16" x2="56" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 H24 A16,16 0 0 1 24,32 H8 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="44" cy="16" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### NAND3

Three-input NAND gate (NAND3). Pins: A (0,8) · B (0,24) · C (0,40) · Y (64,24).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="8" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 H24 A24,24 0 0 1 24,48 H8 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="52" cy="24" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### OR2

Two-input OR gate (OR2). Pins: A (0,8) · B (0,24) · Y (56,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="11" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="11" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="48" y1="16" x2="56" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 Q36,0 48,16 Q36,32 8,32 Q16,16 8,0 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

The back curve is a quadratic from (8,32) through control (16,16) to (8,0); it crosses y=8 and y=24 at x=11, so the input stubs end there.

### OR3

Three-input OR gate (OR3). Pins: A (0,8) · B (0,24) · C (0,40) · Y (64,24).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="11" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="14" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="11" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 Q40,0 56,24 Q40,48 8,48 Q20,24 8,0 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

The back curve crosses y=8 and y=40 at x≈11.3 and y=24 at x=14. The stubs end at 11 and 14; the 0.3px gap is inside the stroke.

### NOR2

Two-input NOR gate (NOR2). Pins: A (0,8) · B (0,24) · Y (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="11" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="11" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 Q36,0 48,16 Q36,32 8,32 Q16,16 8,0 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="52" cy="16" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### NOR3

Three-input NOR gate (NOR3). Pins: A (0,8) · B (0,24) · C (0,40) · Y (72,24).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="11" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="14" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="11" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="64" y1="24" x2="72" y2="24" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 Q40,0 56,24 Q40,48 8,48 Q20,24 8,0 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="60" cy="24" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

### XOR2

Two-input XOR gate (XOR2). Pins: A (0,8) · B (0,24) · Y (56,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="7" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="7" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="48" y1="16" x2="56" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 Q36,0 48,16 Q36,32 8,32 Q16,16 8,0 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <path d="M4,32 Q12,16 4,0" fill="none" stroke="{ink}" stroke-width="1"/>
</g>
```

The second back curve sits 4px behind the body and crosses the input rows at x=7. It is not filled and is not part of the body.

### XNOR2

Two-input XNOR gate (XNOR2). Pins: A (0,8) · B (0,24) · Y (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="7" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="7" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 Q36,0 48,16 Q36,32 8,32 Q16,16 8,0 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <path d="M4,32 Q12,16 4,0" fill="none" stroke="{ink}" stroke-width="1"/>
  <circle cx="52" cy="16" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

## Inversion bubbles and tri-state

A bubble marks an active-low or inverted pin. On an input it replaces the stub.

### AND2, input B inverted

AND2 with inverted input B. Pins: A (0,8) · B̅ (0,24), bubble edge · Y (48,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="8" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="16" x2="48" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 H24 A16,16 0 0 1 24,32 H8 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="4" cy="24" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

The bubble takes the stub's place: its left edge is the pin tip at x=0. Any input of AND, NAND, AND3 or NAND3 inverts the same way.

### OR2, input A inverted

OR2 with inverted input A. Pins: A̅ (0,8) · B (0,24) · Y (56,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="8" x2="3" y2="8" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="24" x2="11" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="48" y1="16" x2="56" y2="16" stroke="{ink}" stroke-width="1"/>
  <path class="body" d="M8,0 Q36,0 48,16 Q36,32 8,32 Q16,16 8,0 Z" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="7" cy="8" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

On an OR-family back curve the bubble rests on the curve (cx=7 on the y=8 or y=24 rows, cx=10 on the OR3 middle row) and a short stub runs from x=0 to the bubble.

### Tri-state buffer, EN active high

Tri-state buffer, enable active high. Pins: A (0,16) · EN (24,40) · Y (48,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="16" x2="48" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="24" y1="40" x2="24" y2="24" stroke="{ink}" stroke-width="1"/>
  <polygon class="body" points="8,0 40,16 8,32" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

The enable meets the lower slope at (24,24), where the slope from (8,32) to (40,16) passes. Its tip is 8px below the body.

### Tri-state buffer, EN active low

Tri-state buffer, enable active low. Pins: A (0,16) · EN̅ (24,40) · Y (48,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="16" x2="48" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="24" y1="40" x2="24" y2="32" stroke="{ink}" stroke-width="1"/>
  <polygon class="body" points="8,0 40,16 8,32" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="24" cy="28" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
</g>
```

Active-low enable: the bubble sits on the slope at (24,28) and the stub stops at its lower edge.

## Latches and flip-flops

Edge-triggered parts carry the dynamic-indicator triangle inside the left edge; a latch has none.

### D latch

D latch, transparent while G is high. Pins: D (0,16) · G (0,48) · Q (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="48" x2="8" y2="48" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <text x="8" y="-6" fill="{muted}" font-size="11" font-family="{sublabel}">lat_q</text>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="12" y="51" fill="{muted}" font-size="10" font-family="{sublabel}">G</text>
  <text x="52" y="19" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
</g>
```

No triangle: a latch is level-sensitive. Use G (or EN) for the gate pin.

### D latch, G active low

D latch, transparent while G is low. Pins: D (0,16) · G̅ (0,48), bubble edge · Q (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <text x="8" y="-6" fill="{muted}" font-size="11" font-family="{sublabel}">lat_q</text>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="4" cy="48" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="12" y="51" fill="{muted}" font-size="10" font-family="{sublabel}">G</text>
  <text x="52" y="19" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
</g>
```

A bubble on G means transparent while G is 0. This is the latch of a latch-based clock gate.

### DFF

D flip-flop. Pins: D (0,16) · clock (0,48) · Q (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="48" x2="8" y2="48" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <text x="8" y="-6" fill="{muted}" font-size="11" font-family="{sublabel}">d_q</text>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <polyline points="8,42 16,48 8,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="52" y="19" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
</g>
```

The dynamic-indicator triangle sits inside the box on the left edge, centred on the clock pin. Never draw it on the bottom edge.

### DFF with enable

D flip-flop with enable. Pins: D (0,16) · EN (0,32) · clock (0,48) · Q (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="32" x2="8" y2="32" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="48" x2="8" y2="48" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <text x="8" y="-6" fill="{muted}" font-size="11" font-family="{sublabel}">d_q</text>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <polyline points="8,42 16,48 8,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="12" y="35" fill="{muted}" font-size="10" font-family="{sublabel}">EN</text>
  <text x="52" y="19" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
</g>
```

The enable is a synchronous input: it sits between D and the clock on the left edge.

### DFF, async reset active low

D flip-flop with active-low asynchronous reset. Pins: D (0,16) · clock (0,48) · R̅ (32,72), bubble edge · Q (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="48" x2="8" y2="48" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <text x="8" y="-6" fill="{muted}" font-size="11" font-family="{sublabel}">d_q</text>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <polyline points="8,42 16,48 8,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <circle cx="32" cy="68" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="52" y="19" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
  <text x="32" y="60" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="middle">R</text>
</g>
```

Asynchronous reset on the bottom edge at x=32. Active low: the bubble is the pin end (tip at y=72). Active high: replace the bubble with a stub from (32,64) to (32,72) and keep the R letter.

### DFF, async set and reset active low

D flip-flop with active-low asynchronous set and reset. Pins: S̅ (32,-8), bubble edge · D (0,16) · clock (0,48) · R̅ (32,72), bubble edge · Q (64,16).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="48" x2="8" y2="48" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <text x="40" y="-6" fill="{muted}" font-size="11" font-family="{sublabel}" text-anchor="start">d_q</text>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <polyline points="8,42 16,48 8,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <circle cx="32" cy="-4" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <circle cx="32" cy="68" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="52" y="19" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
  <text x="32" y="12" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="middle">S</text>
  <text x="32" y="60" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="middle">R</text>
</g>
```

Set on the top edge, reset on the bottom edge. Active-high variants use 8px stubs instead of bubbles. The instance name sits right of the S pin, start-anchored at (40,-6), so it clears the S bubble and the S wire at x=32.

### DFF with Q and inverted Q

D flip-flop with Q and inverted Q outputs. Pins: D (0,16) · clock (0,48) · Q (64,16) · Q̅ (64,48).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="48" x2="8" y2="48" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="16" x2="64" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="48" x2="64" y2="48" stroke="{ink}" stroke-width="1"/>
  <text x="8" y="-6" fill="{muted}" font-size="11" font-family="{sublabel}">d_q</text>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <polyline points="8,42 16,48 8,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="52" y="19" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
  <text x="52" y="51" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
  <line x1="47" y1="44" x2="52" y2="44" stroke="{muted}" stroke-width="0.8"/>
</g>
```

The inverted output is written Q with a drawn overbar: a 5px line, `muted`, stroke 0.8, 1px above the cap height. Do not use text-decoration or a combining character: neither renders reliably.

## Datapath register

Multi-bit register for RTL-level datapaths: wires attach to the box edge on the centre line.

### Datapath register, 80×64

Datapath register. Pins: D (0,32) · Q (80,32) · EN (40,0) · R̅ (40,72), bubble edge · clock: triangle only, annotated.

```svg
<g class="sym" transform="translate(X,Y)">
  <rect class="body" x="0" y="0" width="80" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <polyline points="0,42 8,48 0,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <circle cx="40" cy="68" r="4" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="4" y="35" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="76" y="35" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
  <text x="40" y="10" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="middle">EN</text>
  <text x="40" y="60" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="middle">R</text>
  <text x="40" y="30" fill="{ink}" font-size="14" font-weight="600" font-family="{node-name}" text-anchor="middle">addr_q</text>
  <text x="40" y="44" fill="{muted}" font-size="11" font-family="{sublabel}" text-anchor="middle">[31:0]</text>
</g>
```

No pin stubs: data wires attach to the box edge on the centre line (y=32), so D and Q letters sit on it. The clock triangle is drawn and the clock is annotated, not routed. The EN control lands on (40,0); the optional bubbled R is the reset pin, tip at (40,72). Name and width stay centred between them.

## Multiplexers

Input 0 at the top. The select rises onto the bottom slope.

### MUX 2:1

Two-to-one multiplexer. Pins: in0 (0,20) · in1 (0,60) · Y (48,40) · sel (24,88).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="20" x2="8" y2="20" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="60" x2="8" y2="60" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="40" x2="48" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="24" y1="88" x2="24" y2="72" stroke="{ink}" stroke-width="1"/>
  <polygon class="body" points="8,0 40,16 40,64 8,80" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="23" fill="{muted}" font-size="10" font-family="{sublabel}">0</text>
  <text x="12" y="63" fill="{muted}" font-size="10" font-family="{sublabel}">1</text>
  <text x="28" y="86" fill="{muted}" font-size="10" font-family="{sublabel}">sel</text>
</g>
```

Input 0 is on top. Inputs are 40px apart so buses with width slashes fit; the select meets the bottom slope at (24,72).

### MUX 4:1

Four-to-one multiplexer. Pins: in0 (0,20) · in1 (0,60) · in2 (0,100) · in3 (0,140) · Y (48,80) · sel[1:0] (24,168).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="20" x2="8" y2="20" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="60" x2="8" y2="60" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="100" x2="8" y2="100" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="140" x2="8" y2="140" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="80" x2="48" y2="80" stroke="{ink}" stroke-width="1"/>
  <line x1="24" y1="168" x2="24" y2="152" stroke="{ink}" stroke-width="1"/>
  <polygon class="body" points="8,0 40,16 40,144 8,160" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="23" fill="{muted}" font-size="10" font-family="{sublabel}">0</text>
  <text x="12" y="63" fill="{muted}" font-size="10" font-family="{sublabel}">1</text>
  <text x="12" y="103" fill="{muted}" font-size="10" font-family="{sublabel}">2</text>
  <text x="12" y="143" fill="{muted}" font-size="10" font-family="{sublabel}">3</text>
  <text x="28" y="166" fill="{muted}" font-size="10" font-family="{sublabel}">sel[1:0]</text>
</g>
```

Each extra input adds 40px to the input side; the slopes stay 16px. The select meets the bottom slope at (24,152).

### DEMUX 1:2

One-to-two demultiplexer. Pins: A (0,40) · Y0 (48,20) · Y1 (48,60) · sel (24,88).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="20" x2="48" y2="20" stroke="{ink}" stroke-width="1"/>
  <line x1="40" y1="60" x2="48" y2="60" stroke="{ink}" stroke-width="1"/>
  <line x1="24" y1="88" x2="24" y2="72" stroke="{ink}" stroke-width="1"/>
  <polygon class="body" points="8,16 40,0 40,80 8,64" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="36" y="23" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">0</text>
  <text x="36" y="63" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">1</text>
  <text x="20" y="86" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">sel</text>
</g>
```

Mirror of the mux: the tall side carries the outputs, output 0 on top. The select label sits left of its stub, clear of the rising bottom slope.

## Decoders and encoders

Rectangles with the function in the header and pins named inside.

### DEC 2:4

Two-to-four decoder with enable. Pins: A0 (0,24) · A1 (0,40) · EN (0,72) · Y0 (64,24) · Y1 (64,40) · Y2 (64,56) · Y3 (64,72).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="72" x2="8" y2="72" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="40" x2="64" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="56" x2="64" y2="56" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="72" x2="64" y2="72" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="88" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">DEC</text>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">A0</text>
  <text x="12" y="43" fill="{muted}" font-size="10" font-family="{sublabel}">A1</text>
  <text x="12" y="75" fill="{muted}" font-size="10" font-family="{sublabel}">EN</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Y0</text>
  <text x="52" y="43" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Y1</text>
  <text x="52" y="59" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Y2</text>
  <text x="52" y="75" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Y3</text>
</g>
```

### ENC 4:2

Four-to-two encoder. Pins: I0 (0,24) · I1 (0,40) · I2 (0,56) · I3 (0,72) · A0 (64,24) · A1 (64,40).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="56" x2="8" y2="56" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="72" x2="8" y2="72" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="40" x2="64" y2="40" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="88" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">ENC</text>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">I0</text>
  <text x="12" y="43" fill="{muted}" font-size="10" font-family="{sublabel}">I1</text>
  <text x="12" y="59" fill="{muted}" font-size="10" font-family="{sublabel}">I2</text>
  <text x="12" y="75" fill="{muted}" font-size="10" font-family="{sublabel}">I3</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">A0</text>
  <text x="52" y="43" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">A1</text>
</g>
```

### PRI 4:2

Four-to-two priority encoder. Pins: I0 (0,24) · I1 (0,40) · I2 (0,56) · I3 (0,72) · A0 (64,24) · A1 (64,40) · V (64,72).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="56" x2="8" y2="56" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="72" x2="8" y2="72" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="40" x2="64" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="72" x2="64" y2="72" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="88" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">PRI</text>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">I0</text>
  <text x="12" y="43" fill="{muted}" font-size="10" font-family="{sublabel}">I1</text>
  <text x="12" y="59" fill="{muted}" font-size="10" font-family="{sublabel}">I2</text>
  <text x="12" y="75" fill="{muted}" font-size="10" font-family="{sublabel}">I3</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">A0</text>
  <text x="52" y="43" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">A1</text>
  <text x="52" y="75" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">V</text>
</g>
```

Name the priority in the figure (I3 highest, or I0 highest) in the notes line: the symbol does not show it.

## Arithmetic

Adders and the comparator.

### Half adder

Half adder. Pins: A (0,24) · B (0,40) · S (64,24) · CO (64,40).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="40" x2="64" y2="40" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="56" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">HA</text>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">A</text>
  <text x="12" y="43" fill="{muted}" font-size="10" font-family="{sublabel}">B</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">S</text>
  <text x="52" y="43" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">CO</text>
</g>
```

### Full adder

Full adder. Pins: A (0,24) · B (0,40) · CI (0,56) · S (64,24) · CO (64,56).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="56" x2="8" y2="56" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="56" x2="64" y2="56" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="72" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">FA</text>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">A</text>
  <text x="12" y="43" fill="{muted}" font-size="10" font-family="{sublabel}">B</text>
  <text x="12" y="59" fill="{muted}" font-size="10" font-family="{sublabel}">CI</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">S</text>
  <text x="52" y="59" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">CO</text>
</g>
```

### Comparator

Equality comparator. Pins: A (0,16) · B (0,32) · Y (64,24).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="16" x2="8" y2="16" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="32" x2="8" y2="32" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="48" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="28" fill="{ink}" font-size="14" font-weight="600" font-family="{node-name}" text-anchor="middle">==</text>
  <text x="12" y="19" fill="{muted}" font-size="10" font-family="{sublabel}">A</text>
  <text x="12" y="35" fill="{muted}" font-size="10" font-family="{sublabel}">B</text>
</g>
```

For a constant operand, bring B in from the bottom edge as in the datapath comparator.

## Sequential blocks

Counters, shift registers, synchronizers and the clock-gate cell.

### SRG4 shift register

Four-bit shift register. Pins: D (0,24) · clock (0,72) · Q0 (64,24) · Q1 (64,40) · Q2 (64,56) · Q3 (64,72).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="40" x2="64" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="56" x2="64" y2="56" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="72" x2="64" y2="72" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="88" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">SRG4</text>
  <polyline points="8,66 16,72 8,78" fill="none" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="72" x2="8" y2="72" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q0</text>
  <text x="52" y="43" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q1</text>
  <text x="52" y="59" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q2</text>
  <text x="52" y="75" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q3</text>
</g>
```

The clock triangle and its pin follow the flip-flop rule. Add bubbled R on the bottom edge at x=32 for an asynchronous clear.

### CTR4 counter

Four-bit counter. Pins: EN (0,24) · CLR (0,40) · clock (0,72) · Q0 (64,24) · Q1 (64,40) · Q2 (64,56) · Q3 (64,72).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="40" x2="64" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="56" x2="64" y2="56" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="72" x2="64" y2="72" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="88" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">CTR4</text>
  <polyline points="8,66 16,72 8,78" fill="none" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="72" x2="8" y2="72" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">EN</text>
  <text x="12" y="43" fill="{muted}" font-size="10" font-family="{sublabel}">CLR</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q0</text>
  <text x="52" y="43" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q1</text>
  <text x="52" y="59" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q2</text>
  <text x="52" y="75" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q3</text>
</g>
```

CLR is synchronous here. An asynchronous clear goes on the bottom edge at x=32 with a bubble when active low.

### SYNC2 synchronizer

Two-flop synchronizer. Pins: D (0,24) · clock (0,48) · Q (64,24).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="24" x2="64" y2="24" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="64" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">SYNC2</text>
  <polyline points="8,42 16,48 8,54" fill="none" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="48" x2="8" y2="48" stroke="{ink}" stroke-width="1"/>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">D</text>
  <text x="52" y="27" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">Q</text>
</g>
```

Stands for two flip-flops in the destination domain. Draw the two DFFs when the figure is about the synchronizer itself.

### ICG clock gate

Integrated clock gate. Pins: EN (0,24) · SE (0,40) · CK (0,56) · GCK (64,40).

```svg
<g class="sym" transform="translate(X,Y)">
  <line x1="0" y1="24" x2="8" y2="24" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="40" x2="8" y2="40" stroke="{ink}" stroke-width="1"/>
  <line x1="0" y1="56" x2="8" y2="56" stroke="{ink}" stroke-width="1"/>
  <line x1="56" y1="40" x2="64" y2="40" stroke="{ink}" stroke-width="1"/>
  <rect class="body" x="8" y="0" width="48" height="72" rx="2" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
  <text x="32" y="12" fill="{ink}" font-size="10" font-weight="500" font-family="{sublabel}" text-anchor="middle">ICG</text>
  <text x="12" y="27" fill="{muted}" font-size="10" font-family="{sublabel}">EN</text>
  <text x="12" y="43" fill="{muted}" font-size="10" font-family="{sublabel}">SE</text>
  <text x="12" y="59" fill="{muted}" font-size="10" font-family="{sublabel}">CK</text>
  <text x="52" y="43" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">GCK</text>
</g>
```

Cell form. The gate-level form is a G-low latch on CK followed by an AND with CK.

## Wiring

Wires are `<path class="wire">` (or `<line class="wire">`), `{muted}`, stroke 1.2, `fill="none"`, orthogonal, with `r=8` bends. Internal wires carry no arrowheads: the symbol shape gives the direction.

### Junction dot

A filled dot of `r=3` on every T connection. Never join four wires at one point: offset one branch by at least 8px so it becomes two T junctions.

```svg
<path class="wire" d="M8,24 H104" fill="none" stroke="{muted}" stroke-width="1.2"/>
<path class="wire" d="M56,24 V64" fill="none" stroke="{muted}" stroke-width="1.2"/>
<circle cx="56" cy="24" r="3" fill="{muted}"/>
```

### Crossing (hop)

Two wires that cross without connecting: the less important wire hops over the other with an 8px-radius arc, and there is no dot.

```svg
<path class="wire" d="M56,8 V72" fill="none" stroke="{muted}" stroke-width="1.2"/>
<path class="wire" d="M8,40 H48 A8,8 0 0 1 64,40 H104" fill="none" stroke="{muted}" stroke-width="1.2"/>
```

For a vertical wire hopping over a horizontal one, use `A8,8 0 0 1 X,Y+16` on the vertical path.

### Net label

The net name as written in the RTL, mono 10px `{muted}`, baseline 4px above the wire, 8px after the wire's start or bend.

```svg
<path class="wire" d="M8,32 H104" fill="none" stroke="{muted}" stroke-width="1.2"/>
<text x="16" y="28" fill="{muted}" font-size="10" font-family="{sublabel}">cnt_q[3]</text>
```

### Net-label stub

When one net reaches many pins (a clock or reset on more than four flops), end a 16px stub at each pin with the net name right-aligned 4px before it, instead of routing the net. Same name means same net.

```svg
<path class="wire" d="M40,72 H56" fill="none" stroke="{muted}" stroke-width="1.2"/>
<text x="36" y="75" fill="{muted}" font-size="10" font-family="{sublabel}" text-anchor="end">clk</text>
<!-- the flip-flop's clock pin tip is at (56,72) -->
```

### Module port

Arrowheads appear only at module ports. The snippet uses `marker-end="url(#arrow)"`: the `arrow` marker comes from the `<defs>` of `assets/template.html` (and `template-dark.html`), so keep that defs block when you build from the template; a standalone SVG must define its own marker. An input port is its name, mono 11px `{ink}`, right-aligned 8px before a wire whose arrowhead lands on the first pin (or on the start of the internal net). An output port is a wire from the driving pin ending in an arrowhead, the name 8px after it.

```svg
<path class="wire" d="M48,28 H96" fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<text x="40" y="31" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="end">a_i</text>
<!-- BUF at translate(96,12): A at (96,28), Y at (144,28) -->
<path class="wire" d="M144,28 H184" fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<text x="192" y="31" fill="{ink}" font-size="11" font-family="{sublabel}">y_o</text>
```

### Constant tie-off

A tag in the `input` treatment with the value as written in the RTL, wired to the pin it ties.

```svg
<rect x="16" y="32" width="32" height="16" rx="2" fill="{muted @ 0.10}" stroke="{soft}" stroke-width="0.8"/>
<text x="32" y="43" fill="{ink}" font-size="11" font-family="{sublabel}" text-anchor="middle">1'b1</text>
<path class="wire" d="M48,40 H72" fill="none" stroke="{muted}" stroke-width="1.2"/>
<!-- the flip-flop at translate(72,24) has its D pin tip at (72,40) -->
```

## IEC 60617 alternative

IEC 60617 draws every gate as the same rectangle with a qualifying symbol inside: `&` for AND, `≥1` for OR, `=1` for XOR, `1` for a buffer, and the inversion as a bubble (or the IEC polarity triangle) on the pin. Flip-flops and blocks are already rectangles with the same pin names and dynamic indicator in both standards. Use the IEC style only when the document or the team's existing drawings use it, and then use it for every gate in the document: a reader must never meet both an IEEE AND shape and an `&` rectangle in one set of figures. For an IEC gate, keep the pin pitch and pin tips above and use a 32×32 rect (`x=8`, `rx=2`) per two-input gate, the qualifier in mono 11px `{ink}` at the centre.

## Dark mode

In the dark skin the body fill becomes `{paper-2}` (`#393e53`) instead of white, and strokes, pin letters and wires take the dark values of `ink`, `muted` and `soft` from [`style-guide.md`](style-guide.md): every `rgba(45,49,66, X)` becomes `rgba(245,245,245, X)`. Bubbles take the body fill, so they stay hollow. The geometry does not change.

## Anti-patterns

- A clock triangle on the bottom edge, or outside the box: the dynamic indicator sits inside the left edge, on the clock pin.
- A flip-flop with unlabeled D and Q, or a latch drawn with a clock triangle.
- A filled dot used as an inversion: a dot is a junction; an inversion is a hollow bubble.
- Q̅ written as `/Q`, `Q_n` in the symbol, or with `text-decoration`: draw the overbar.
- A wire that ends inside a body instead of at a pin tip, or a pin stub that carries `class="wire"`.
- Mixing IEEE 91 shapes and IEC rectangles in one document.
- Scaling a symbol to fit: change the layout, keep the library geometry.
