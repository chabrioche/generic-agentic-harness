# Data Flow

**Best for:** how data moves through a pipeline *across roles*: who ingests, who transforms, who publishes, who consumes. Use it when the reader needs to know **who does what at each stage**, not just the technical components.

Prefer **Swimlane** or **Process** for business processes (approvals, support tickets). Prefer **Architecture** when roles don't matter.

**The grid is the one of [type-process.md](type-process.md): read its §1, §2, §4, §5, and §6, and apply them as written.** This file gives only what differs.

## Inputs

Same as Process, with roles as lanes and pipeline stages as steps:

```yaml
lanes:
  - { name: ["DATA", "ENGINEER"],     key: "ENG" }
  - { name: ["DATA", "SCIENTIST"],    key: "SCI" }
  - { name: ["ANALYTICS", "ANALYST"], key: "ANL" }

steps:
  - { number: "1", label: "INGEST" }
  - { number: "2", label: "STORE" }
  - { number: "3", label: "TRANSFORM", focal: true }

nodes:
  - { lane: "ENG", step: 0, title: "Capture events", sub: "events → batch",  tool: "NiFi ingest",    chips: {in: "LS", out: "DB"} }
  - { lane: "ENG", step: 1, title: "Land records",   sub: "events · orders", tool: "Object storage", chips: {in: "DB", out: "DB"} }
  - { lane: "SCI", step: 2, title: "Clean & model",  sub: "raw → trusted",   tool: "Trino notebook", chips: {in: "DB", out: "TB"}, focal: true }

arrows:
  - { from: ["ENG", 0], to: ["ENG", 1], style: "normal" }
  - { from: ["ENG", 1], to: ["SCI", 2], style: "accent", label: "RAW TABLE" }
```

Two roles may act in the same step: give each its own node in its own lane, under the same step column.

## Arrows

| `style` | Stroke | Width | Dash | Marker | When |
|---|---|---|---|---|---|
| `normal` | `muted` | 1.2 | none | `arrow` | Standard handoff |
| `accent` | `accent` | 1.4 | none | `arrow-accent` | The cross-role handoff that is the point of the diagram. Exactly one, labeled |
| `link` | `link` | 1.2 | none | `arrow-link` | Published output, read outside the team |
| `trigger` | `muted` | 1.2 | `4,3` | `arrow` | Governance: an admin action that allows work downstream |

Routing is the one of Process §3, with one addition: between two lanes of the **same step**, draw a straight vertical line from the bottom of the upper node to the top of the lower one.

The label of the `accent` arrow names the payload (`RAW TABLE`), 9 characters at most, on the mask of Process §3.

## Focal rule

One focal step, one focal node (the one that *receives* the critical handoff), one `accent` arrow. If the user did not say which, pick them and say so in your report.

## Complexity budget

Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "data flow". Past them, split into two diagrams (e.g., ingestion pipeline / analytics pipeline).

## Anti-patterns

- A placeholder box when a role has nothing to do in a step.
- More than one labeled arrow, or more than one focal step, node, or arrow.
- An input chip that does not match the output chip of the node before it: the chips are the trace of what happens to the data.

## Example

- `assets/example-data-flow.html`: 3 roles, 5 steps, from event capture to a published board.
