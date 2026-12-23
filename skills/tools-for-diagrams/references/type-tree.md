# Tree / Hierarchy

**Best for:** component hierarchies, dependency trees, taxonomy, file trees, decision breakdowns, component decomposition.

## Layout conventions
- Root at top, children fan out below (or root at left, children to right).
- Nodes are small labeled rectangles (`rx=6`), `node-name` role 14px 600 name + optional `sublabel` role 11px. Width 120–180px, height 48px, or 64px with a type tag above the name.
- **Connectors are orthogonal (elbow-style), never diagonal.** Parent drops a short vertical line, then a horizontal bus connects siblings, then each child has a short vertical drop into its top edge. Round each bend at `r=8`. 1px muted stroke.
- Leaf indicator: thinner stroke (0.8) or different fill — OR let terminal position do the work.
- The depth includes the root. Limits: [layout-budget.md](layout-budget.md#complexity-budget-per-diagram), row "tree".
- Coral on **one** node: root OR critical leaf. Not both.
- Draw connectors before nodes.

## Anti-patterns
- A tree past the depth limit on a single page (illegible — split).
- Nodes of wildly varying widths — pick 2 widths max.
- Diagonal connector lines.
- Skipped levels (parent connected to grandchild with no middle).
- Coral on root AND a leaf.

## Examples
- `assets/example-tree.html` — minimal light
