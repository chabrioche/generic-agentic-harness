# State Machine

**Best for:** finite state logic — order status, auth state, connection lifecycle, form wizard, job queue status — and the [`Lifecycle phase map`](semantic-patterns.md#7-lifecycle-phase-map) pattern when one subject's progress, waits, retries, cancellation, and outcomes are the story.

## Routing distinctions

- Use **Sequence** for time-ordered messages between actors, including request/message lifecycles.
- Use ordinary **State Machine** for dense transition logic where events, guards, and legal transitions dominate.
- Use the **Lifecycle phase map** semantic pattern for one subject moving through 4–5 primary phases with separate wait/recovery and terminal-outcome bands.

## Layout conventions
- States are rounded rectangles (`rx=8`), labeled in the `node-name` role.
- **Start**: filled ink dot (`r=6`). **End**: ringed dot (outer `r=8` outline, inner filled `r=5`).
- Transitions: orthogonal arrows with rounded elbows (`r=8`), straight when the two states share an axis, like every connector (SKILL.md §6). They are labeled in the `arrow-label` role as `event [guard] / action` (omit sections you don't need).
- A self-loop leaves the top edge, runs across above the state, and comes back into the same edge at a second attach point.
- A back transition (`REJECT`, `RETRY`) goes around the outside: out of the top or bottom edge, across, and back into the target.
- Orient along the dominant flow direction (left→right or top→down); rearrange before crossing transitions.
- Coral on the state the reader should notice — typically the error state, or "happy completion".

## Anti-patterns
- More transitions than states × 2 → likely two state machines.
- "From any state" transitions drawn from every state — use a single annotation (`* → Error on timeout`) instead.
- Unlabeled transitions (the whole point is *what triggers this*).

## RTL FSM variant

**Best for:** documenting a finite state machine in an RTL IP — a protocol controller, a UART or SPI transmitter, a DMA channel sequencer, an arbiter — in a spec, an integration guide, or a design note, where the reader matches each state and condition against the HDL.

**Not this variant:** cycle-by-cycle behavior of the signals the FSM drives → **Timing diagram**; the registers and muxes the FSM controls → **Datapath**; the FSM's place in the IP → **IP block diagram**.

Everything in the ordinary State Machine conventions above applies. The variant changes what the labels say:

- **State encoding tag.** The rectangular type tag at the top-left of each state carries the encoding in the `eyebrow` role, mono: `3'b000` for binary, `5'b00001` for one-hot, `2'b11` for Gray. Use one encoding style per figure and name it in the legend, in sentence case like every legend descriptor (`Binary encoding`, `One-hot encoding`, `Gray encoding`).
- **State names** are the HDL identifiers (`IDLE`, `START`, `DATA`), in the `node-name` role, spelled as in the code (usually upper case for `localparam` / `enum` values).
- **Reset state.** No start dot. An entry arrow comes from open canvas into the reset state, labeled with the condition that asserts reset, written as the HDL tests it: `!rst_n` for an active-low reset, `rst` for an active-high one. A bare `rst_n` reads as "when rst_n is high", the opposite of reset. The reset state gets no other marker. A synchronous soft reset that can fire from every state is one annotation in the legend (`* → IDLE on soft_rst`), never an arrow from every state.
- **Guard conditions in RTL notation.** Transition labels are the condition the HDL tests, in the `arrow-label` role: `start && !busy`, `cnt == 7`, `tick`. Keep the source case: identifiers are what the reader greps for, so this variant is the one exception to the all-caps arrow-label rule. The 14-character limit still holds; when a condition is longer, define a short alias in the legend note (`last = tick && cnt == 7`) and use the alias on the arrow.
- **Moore outputs** (a function of the state only) sit inside the state box as the `sublabel` line(s): `tx_o = 1`. One output per line, at most two lines. Outputs that hold the same value in all states but one are stated once in the legend note instead of on every box.
- **Mealy outputs** (a function of state and inputs) sit on the transition after a slash: `cond / out=1`. Write only the outputs that the transition asserts; everything else is at its default.
- **No transition back to the same state for "else stay".** An FSM that holds its state when no guard is true needs no self-loop for it. Draw a self-loop only when it does something: a Mealy output, a counter step, or a guard the reader must see (`tick && cnt<7`).
- **Accent** on one element: the transition that fires the externally visible event (`done`, `irq`), or the error / timeout state.

### Primitives

```svg
<!-- Reset entry: arrow from open canvas into the reset state, asserting condition above (!rst_n for active-low) -->
<line x1="RX" y1="CY" x2="X" y2="CY" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
<rect x="MID_X-28" y="CY-24" width="56" height="14" rx="2" fill="{paper}"/>
<text x="MID_X" y="CY-13" fill="{muted}" font-size="11" font-family="{arrow-label}"
      text-anchor="middle" letter-spacing="0.06em">!rst_n</text>

<!-- State with encoding tag, HDL name, and a Moore output -->
<rect x="X" y="Y" width="160" height="80" rx="8" fill="{paper}"/>
<rect x="X" y="Y" width="160" height="80" rx="8" fill="#ffffff" stroke="{ink}" stroke-width="1"/>
<rect x="X+8" y="Y+8" width="48" height="12" rx="2" fill="transparent" stroke="{ink @ 0.40}" stroke-width="0.8"/>
<text x="X+32" y="Y+17" fill="{ink}" font-size="10" font-family="{eyebrow}"
      text-anchor="middle" letter-spacing="0.08em">3'b000</text>
<text x="X+80" y="Y+46" fill="{ink}" font-size="14" font-weight="600"
      font-family="{node-name}" text-anchor="middle">IDLE</text>
<text x="X+80" y="Y+62" fill="{muted}" font-size="11"
      font-family="{sublabel}" text-anchor="middle">tx_o = 1</text>

<!-- Mealy transition: guard / output, mask 6–10px above the stroke -->
<rect x="MID_X-56" y="ARROW_Y-24" width="112" height="14" rx="2" fill="{paper}"/>
<text x="MID_X" y="ARROW_Y-13" fill="{muted}" font-size="11" font-family="{arrow-label}"
      text-anchor="middle" letter-spacing="0.06em">tx_vld / ld=1</text>

<!-- Orthogonal self-loop on the top edge: two attach points, r=8 corners -->
<path d="M X1 Y V Y-32 A 8 8 0 0 1 X1+8 Y-40 H X2-8 A 8 8 0 0 1 X2 Y-32 V Y"
      fill="none" stroke="{muted}" stroke-width="1.2" marker-end="url(#arrow)"/>
```

### Complexity budget (RTL FSM)

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "RTL FSM, state machine". At most two Moore output lines per state. A controller with more states is two machines (a main FSM and a sub-FSM, such as a bit-level shifter under a byte-level sequencer): draw each in its own figure and name the handshake between them. One accent element; two only when an error state and the headline transition both need it.

### Anti-patterns (RTL FSM)

- Encoding tags in mixed styles in one figure (some binary, some one-hot).
- A start dot and a reset entry arrow both on the reset state.
- A reset entry labeled with the bare active-low signal name (`rst_n`) instead of the asserting condition (`!rst_n`).
- Guards in prose (`when the baud tick arrives`) instead of the HDL condition (`tick`).
- Mealy outputs written inside a state box, or Moore outputs on transitions — the reader loses which outputs are registered by state.
- An "else stay" self-loop on every state.
- Signal names re-cased to all caps on arrows (`TX_VLD` when the code says `tx_vld`).

## Examples
- `assets/example-state.html` — minimal light
- `assets/example-state-rtl.html` — RTL FSM variant: UART transmitter (binary encoding, `!rst_n` entry, Moore and Mealy outputs)
