# Item 27: No more "Create Assignment" sidebar

Requested after the plan was done: stop using the sidebar completely; the type of a cell is
changed directly in the notebook.

## What changed

- **Removed**: the right-hand "Create Assignment" panel, its plugin and the files
  `create_assignment_extension.ts` and `create_assignment/index.ts` (about 1,300 lines), and the
  CSS that styled it.
- **Editing a cell** is done with the badge on the cell (item 12): a click opens a popup with
  the type, ID and points. A cell without nbgrader settings gets a quiet "Not graded ▾" button
  in the new **Create assignment mode**, so any cell can be made an nbgrader cell.
- **Create assignment mode**: a toggle button in the notebook toolbar (also the command
  `nbgrader:open-create-assignment`, in the Nbgrader menu and the palette, now a toggle). Off
  (the default): only cells that already have settings show a badge, so ordinary notebooks are
  left alone. On: every cell has a button. It is hidden in released notebooks (checksums).
- **Toolbar summary** (replaces the sidebar header and problems list): the total points, with
  the split into autograded / manual / tasks as its tooltip, and, when there are problems,
  the number of errors and warnings; clicking it lists them and a click on one selects the
  cell. Cells with errors are tinted red.
- **Keyboard and menus**: `Nbgrader Settings of the Cell…` (context menu and palette) opens
  the popup of the active cell, and `Set Cell Type: …` (palette, one command per type, "Not
  Graded" included) sets the type of the active cell without the mouse.
- **Kept, moved to `notebook_guard.ts`** (they ran from the sidebar before, so they only worked
  while it was open; now they always work in notebooks that are not released): the list of
  errors when the notebook is saved, the offer to update old metadata when it is opened, and
  new IDs for copied cells with an ID that is already used.
- **Student view** button in the toolbar (next to the summary): runs the preview of item 16
  (`nbgrader:preview-student-version`). Checked in the real Lab on a notebook with a solution,
  hidden tests and two formulas: the preview opens in a split pane, the solution is the stub, the
  hidden tests are gone, the visible test stays, the formulas render, no page errors. (For a
  notebook whose kernel language has no code stub configured, e.g. Julia, the error dialog says
  so.)
- **One entry for manually graded cells**: "Manually graded answer" and "Manually graded task"
  are one entry, "Manually graded answer", with a "Students answer" choice: *in this cell* (an answer) or
  *in cells of their own (a task)*; the second is only offered for markdown cells, as tasks are
  markdown cells. The metadata, the gradebook and the badges are unchanged (`task: true` or
  `solution + grade`); the badge still says "answer" or "task".
- New cells get one point when they become worth points (`edit.ts`).
- Layout: marked cells get a 22 px strip at the top for the badge, which is in its top left
  corner. The first version put it in the top right, where JupyterLab's own cell toolbar floats
  over the active cell, so it could not be clicked (found by running it, see below).

## Tests

This time it was run in a real JupyterLab 4.2 (the extension built with `jlpm build` and served
from a scratch directory with a headless Chromium, nothing installed or enabled in the user
environment). Checked: the sidebar tab is gone; the toggle; the badge and popup on an ordinary
cell; choosing each type (suggested ID `q1-answer`, one point); editing points and ID; a negative
number keeps the old points (and the field now shows them); the toolbar summary; code-only
types disabled for a markdown cell; duplicate IDs give "2 errors" in the toolbar, red cells and
the list, and a click on an item closes it; saving with errors shows the dialog (and saves); the
palette command `Set Cell Type: Read-only`; the context-menu entry; the outdated-metadata dialog
on opening `old-schema.ipynb`; no page errors.

`create_assignment.spec.ts` (galata) is rewritten for the new UI (8 tests: no buttons without
the mode, manual, task, solution/tests, negative points, duplicate IDs, schema version, markdown
cells). **It was not run** (it needs the galata test server); the popup it drives was driven by
hand with the same selectors. The pure specs (64) pass, `tsc` is clean. The old spec (17 tests
for the sidebar) is deleted. Older ITEM files that describe the sidebar (10, 11, 15, 17) describe
how it worked at the time.

Not checked: Notebook 7, dark theme, narrow windows, the notebook toolbar when it overflows.

## Multiple choice questions (item 28)

See `ITEM_28.md`.
