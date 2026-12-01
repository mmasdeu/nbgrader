# Item 11: Check cells as they change, with a clickable list of issues

## What was wrong

- Cell ids were only checked when the notebook was saved, only the first problem was shown,
  and the message did not say which cell it was about.
- Problems with `### BEGIN/END SOLUTION` and `### BEGIN/END HIDDEN TESTS` markers only
  appeared in the log after clicking Generate in the formgrader.
- Clearing the points field or entering a negative number silently stored 0.

## What changed

- `src/create_assignment/lint.ts`: `lintNotebook(cells)`, a pure function on plain data. It
  reports, per cell and with a severity:
  - errors: missing or invalid ids; duplicate ids (on every cell involved, naming the others);
    unmatched, nested or stray solution / hidden-tests markers (same substring matching as
    `ClearSolutions` / `ClearHiddenTests`); a solution region in a cell that is not a solution
    cell, a hidden-tests region in a cell that is not a tests cell; missing or negative points
    on a tests/manual/task cell;
  - warnings: a graded cell worth 0 points; an "Autograded answer" with no "Autograded tests"
    cell after it.
- Sidebar (`create_assignment_extension.ts`):
  - an issues list at the top, with a count; clicking an issue selects and scrolls to the cell;
  - the affected cell widgets get a red/amber border and a tooltip with the messages;
  - the checks run when the sidebar opens and 300 ms after the notebook last changed (text,
    metadata or cell list);
  - the save-time dialog now lists **all** errors, naming the cell number, replacing the two
    first-problem-only dialogs;
  - the points input no longer writes 0 for an empty or negative value: it flashes red and
    keeps the cell's previous points.
- `style/create_assignment.css`: styles for the list, the cell borders and the invalid input.

## Notes

- Markers use the default delimiters ("BEGIN SOLUTION", ...). If a course changes them in
  `ClearSolutions`/`ClearHiddenTests`, the checks still use the defaults (`lintNotebook` takes
  the delimiters as a parameter, but nothing passes them yet).
- The checks run for whatever notebook is open while the sidebar is shown, including notebooks
  that are not assignments; they only report things about nbgrader markers and metadata.

## Tests

`nbgrader/tests/ui-tests/create_assignment_lint.spec.ts`: 10 specs for `lintNotebook` (run, all
pass, with the other pure specs, using a Playwright config without the Jupyter server).
`tsc --noEmit` is clean. The planned Playwright test for clicking an issue was not written,
and the sidebar itself was not run in JupyterLab (no browser/server here); please try it by
hand.
