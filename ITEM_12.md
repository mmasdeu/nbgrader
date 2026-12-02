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
- The badge is a real `<button class="nbgrader-CellBadge">` inserted as the first child of the
  cell node (so it survives JupyterLab detaching cells that are out of view), coloured by
  data attributes (`data-nbgrader-type`, `-issue`) that the plugin sets on the cell node.
- **Clicking the badge opens a popup** (`.nbgrader-BadgePopup`, appended to `document.body`
  and positioned under the badge): the cell type and what it means for students, ID, points,
  whether students can edit the cell, and the problems found by the item 11 checks. It
  updates while open, and closes on Escape, a click elsewhere, a scroll, or a second click on
  the badge. `describePopup` in `badge.ts` builds its content (pure, tested).

## Deviation from the plan

The plan opened a popup with the type/ID/points *controls*, refactored into a shared
`CellControls` class. The popup is **read-only**: it explains the cell and lists its problems,
and the sidebar stays the place to edit (its active cell is highlighted). Editing in the popup
would need that refactoring of the existing controls.

## Tests

`create_assignment_badge.spec.ts`: 5 specs for the badge text and 3 for the popup content (run, pass). `tsc --noEmit` is
clean. **Not tried in JupyterLab**: that the button renders above the cell (it assumes `.jp-Cell`
lays out its children in a column), the click, the popup position and closing, the colours in
light/dark themes, and the update on edits.
