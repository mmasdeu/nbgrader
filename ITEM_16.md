# Item 16: "Preview as student"

## What changed

- `nbgrader/preview.py`: `student_version(nb, parent)` runs the preprocessors of
  `generate_assignment` that do not need the gradebook, in the same order (`LockCells`,
  `ClearSolutions`, `ClearOutput`, `ClearHiddenTests`, `ClearMarkScheme`) on a notebook in memory,
  with the usual traitlets configuration (so a course's code stubs and delimiters apply).
  `preview_html(notebook, parent)` renders the result with nbconvert's `HTMLExporter`.
- New formgrader API endpoint `POST /formgrader/api/preview_student_version` (body
  `{"notebook": <notebook JSON>}`) answering `{"success": true, "html": ...}` or
  `{"success": false, "error": ...}`. Errors of the preprocessors (a missing `END SOLUTION`, a
  solution region in a non-solution cell, ...) are returned as the error message.
- `src/create_assignment/preview.ts`: the command `nbgrader:preview-student-version` ("Preview as
  Student", in the command palette and the cell context menu). It sends the current notebook,
  and opens the page in a split view next to it, or shows the error in a dialog.

## Deviations from the plan

- The preview is a **static HTML page** (nbconvert) in a sandboxed iframe (no scripts, so maths
  is not rendered), not a read-only notebook widget, and not a toolbar toggle. That avoids new JS
  dependencies and is read-only by construction. It is a snapshot: it does not follow later
  edits; run the command again.
- `IncludeHeaderFooter` and `InstantiateTests` are not part of the preview (they read other
  files of the assignment).

## Tests

`nbgrader/tests/utils/test_preview.py` (3 tests, pass): solutions replaced, hidden tests removed,
cells locked, an unclosed solution region raises, and the HTML does not contain the solution.
`tsc --noEmit` is clean. **Not tried**: the endpoint over HTTP and the command in JupyterLab.
