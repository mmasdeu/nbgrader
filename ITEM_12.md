# Item 12: Show nbgrader settings on the cells themselves

## What was wrong

The cell settings only lived in the right-hand sidebar, matched to cells by a copied `[n]:`
prompt, so on long notebooks you had to scroll two lists side by side.

## What changed

- New plugin `@jupyter/nbgrader:cell-badges` (`src/create_assignment/badges.ts`): for every
  cell of a notebook it shows a badge above the cell with the type, points, ID and a lock
  mark, e.g. `Autograded tests · 2 pts · q1-tests 🔒`, colour-coded by type. It updates (after
  200 ms) when the notebook changes, so it follows edits of the sidebar, and also marks the
  problems found by the item 11 checks (red badge for an error, amber outline for a warning).
- `src/create_assignment/badge.ts`: the text and type of a badge (pure, tested).
  `lint_model.ts`: `lintModel` moved out of the sidebar file so both use it.
- Badges only appear in notebooks being created: a notebook with any nbgrader `checksum`
  (a released/student notebook) never gets them, so students do not see IDs or points that
  way. Cells without nbgrader settings get no badge.
- New setting `schema/cell-badges.json` (`enabled`, default on) to turn the badges off.
- `style/create_assignment.css`: the badge is a CSS `::before` driven by data attributes
  (`data-nbgrader-badge`, `-type`, `-issue`) that the plugin sets on the cell node.

## Deviation from the plan

The plan inserted a widget into each cell and opened a popup with the type/ID/points controls
when clicking it, with the controls refactored into a shared `CellControls` class. I used data
attributes + CSS instead: it keeps working when JupyterLab detaches cells that are out of view,
and needs no changes to the existing controls. The cost: **the badge is not clickable**; the
sidebar stays the place to edit (its active cell is highlighted). Making the badge open a
popup remains possible later.

## Tests

`create_assignment_badge.spec.ts`: 5 specs for the badge text (run, pass). `tsc --noEmit` is
clean. **Not tried in JupyterLab**: that the `::before` renders above the cell (it assumes
`.jp-Cell` lays out its children in a column), the colours in light/dark themes, and the
update on edits.
