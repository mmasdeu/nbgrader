# Item 12: Show nbgrader settings on the cells themselves

## What was wrong

The cell settings only lived in the right-hand sidebar, matched to cells by a copied `[n]:`
prompt, so on long notebooks you had to scroll two lists side by side.

## What changed

- New plugin `@jupyter/nbgrader:cell-badges` (`src/create_assignment/badges.ts`): for every
  cell of a notebook it shows a badge above the cell with the type, points, ID and a lock
  mark, e.g. `Autograded tests · q1-tests 🔒`, colour-coded by type. It updates (after
  200 ms) when the notebook changes, so it follows edits of the sidebar, and also marks the
  problems found by the item 11 checks (red badge for an error, amber outline for a warning).
- `src/create_assignment/badge.ts`: the text and type of a badge (pure, tested).
  `lint_model.ts`: `lintModel` moved out of the sidebar file so both use it.
- Badges only appear in notebooks being created: a notebook with any nbgrader `checksum`
  (a released/student notebook) never gets them, so students do not see IDs or points that
  way. Cells without nbgrader settings get no badge.
- New setting `schema/cell-badges.json` (`enabled`, default on) to turn the badges off.
- The whole cell is **tinted by type** (14 % of the type's colour over the full width and
  height of the cell, plus a solid bar on its left edge), so it is clear where each cell starts
  and ends; cells with an error turn red. This is CSS driven by `data-nbgrader-type` and
  `-issue`, set on the cell node by the plugin, with the colour in `--nbgrader-cell-color`.
- **Points are shown large in the left margin** (and no longer in the badge text): a cell that is worth points (autograded tests,
  manual answers, tasks) has its points as a 26 px bold number with "PTS" below it, in the colour
  of its type, level with the middle of the cell (`.nbgrader-CellPointsLabel`). Typed cells get a
  64 px margin on the left for it, so cells without points keep the same alignment; ordinary
  cells are not shifted. It follows edits (12.5 shows as `12.5`).
- The badge is a real `<button class="nbgrader-CellBadge">` child of the cell node (so it survives
  JupyterLab detaching cells that are out of view), **pinned to the top right corner of the cell
  with `position: absolute`**. It is out of the layout, so it cannot end up above or below the
  cell (an earlier version put it in the normal flow, where its position depended on the order
  JupyterLab gave the cell's children) and it does not push the content down.
- **Clicking the badge opens a popup** (`.nbgrader-BadgePopup`, appended to `document.body`
  and positioned under the badge) in which the cell can be **edited without the sidebar**:
  a type selector (code-only types disabled for markdown cells, plus "Not an nbgrader cell" to
  remove the settings), the ID, the points (only for cells worth points), the explanation of
  the type, whether students can edit the cell, and the problems found by the item 11 checks.
  A change is applied when the field loses focus or on Enter, writes the cell metadata like
  the sidebar does (so the sidebar, the badge and the checks follow), and keeps the sidebar's
  rules: a cell that gets a type without an ID gets a readable suggested ID, and invalid points
  keep the previous points (the field flashes red). The popup updates while open (without
  overwriting the field being typed in) and closes on Escape, a click elsewhere, a scroll, or
  a second click on the badge. The rules of the form are in `edit.ts` (`applyEdit`, pure,
  tested); `describePopup` in `badge.ts` builds the texts.

## Deviation from the plan

The plan refactored the sidebar controls into a shared `CellControls` class used by the popup.
I did not touch the existing controls: the popup has its own small form, and both write the
same metadata through `CellModel`, so they stay in sync but the validation rules exist twice
(`applyEdit` follows the sidebar's `_getOnInputChanged`).

## Tests

`create_assignment_badge.spec.ts`: 5 specs for the badge text 3 for the popup content, and `create_assignment_edit.spec.ts` 7 for the edit rules (run, pass). `tsc --noEmit` is
clean. **Not tried in JupyterLab**: that the tint and the corner badge look right on real cells (the CSS
was checked on a mock-up in headless Chromium: six cell types, an error cell and an ordinary cell;
the badge may overlap the top right of the editor slightly), the click, the form and its effect on the cell and sidebar, the popup position and closing, the colours in
light/dark themes, and the update on edits.
