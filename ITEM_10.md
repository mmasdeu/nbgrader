# Item 10: Handle pasted cells correctly in the Create Assignment sidebar

## What was wrong

- `NotebookWidget._onCellsListChange` handled only `args.newValues[0]` for an `'add'` change.
  In JupyterLab 4 several cells inserted at once (a paste, undoing a multi-cell delete) arrive
  in one event, so all but the first would get no sidebar widget. (Found by reading the code;
  not reproduced in a browser.)
- An instructor who copies a graded cell while writing an assignment gets a second cell with
  the same nbgrader id. `generate_assignment` then rejects the notebook (duplicate id), and the
  sidebar only complained when the notebook was saved.

## What changed

- `create_assignment_extension.ts`: the `'add'` branch adds a widget for **every** added cell.
  Then `_renewDuplicateIds` gives a new random id (`cell-<16 hex digits>`, as for new cells) to
  each added cell whose `grade_id` is already used by another cell. A cell moved by
  cut-and-paste keeps its id (the original is gone, so it is not a duplicate), and when several
  added cells share an id the first keeps it.
- New `src/create_assignment/ids.ts` with the pure logic (`renewDuplicateIds`, `randomCellId`),
  which replaces the private `_randomString`. Item 14 will swap in readable ids there.
- The `'move'` and `'set'` branches were checked: JupyterLab's observable list reports a move
  or a replacement of one cell per event, so they need no change.

## Tests

`nbgrader/tests/ui-tests/create_assignment_ids.spec.ts`: 7 specs for the id logic (run, all
pass, together with the paste-guard specs, using a Playwright config without the Jupyter
server). `tsc --noEmit` is clean.

## Not verified

The planned browser tests (copy and paste 3 cells, copy and paste a graded cell) were not
written: they need a running JupyterLab, which is not available here. The `'add'` event
behaviour for a real paste is therefore untested.
