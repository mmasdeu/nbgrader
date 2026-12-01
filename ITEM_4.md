# Item 4: Turn pasted copies into ordinary cells in the student's JupyterLab

## What was wrong

A pasted copy of a graded cell keeps the original's nbgrader ID and the locking metadata
(`deletable: false`, `editable: false`) that nbgrader adds to released notebooks. A student
who pasted a test cell was left with a copy they could neither edit nor delete, and graded
cells that appear twice (items 1–3 deal with that on the server).

## What changed

- `src/paste_guard/guard.ts`: pure decision logic, `findPastedCopies(cells, added)`. It only
  acts on released notebooks (at least one cell has an nbgrader `checksum`, which only
  `generate_assignment` adds, so instructors' source notebooks are never touched). A newly
  added cell is a copy if another cell already has its `grade_id`; when several added cells
  share an ID, the first stays the original. Moves by cut-and-paste do not repeat an ID, so
  they are not copies. It handles several cells added at once.
- `src/paste_guard/index.ts`: the plugin. On every `'add'` change of a notebook's cell list
  it removes `nbgrader`, `deletable` and `editable` from the copies and shows a
  notification ("You pasted a copy of a graded cell...").
- `schema/paste-guard.json`: an `enabled` setting (default on).
- `src/index.ts`: registers the plugin.

## Tests

`nbgrader/tests/ui-tests/paste_guard.spec.ts`: Playwright specs for the decision logic
(source notebooks, copy before/after the original, moves, ordinary cells, several cells,
duplicates within one paste). They need no browser.

## Verification

`tsc --noEmit` is clean and the 7 specs pass (run with a Playwright config without the Jupyter
server, as they need no browser).

## Not verified

Behaviour inside a real JupyterLab (the `'add'` event for a paste, the notification, a
student's ability to delete the copy) was not tried: it needs a browser and a running
server. Please check by hand: release an assignment, open it as a student, copy and paste a
test cell, and confirm the copy has no nbgrader metadata and can be deleted.
