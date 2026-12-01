# Item 13: Snippet buttons and question templates

## What changed

- `src/create_assignment/snippets.ts` (pure, tested): the comment marker for a language
  (`###` by default, `//` for C-like languages, `%` for MATLAB/Octave), `wrapRegion` /
  `wrapSolution` / `wrapHiddenTests` (wrap the chosen lines, indented like the first one), and
  `questionTemplate` for the three kinds of question.
- `src/create_assignment/commands.ts`, a new plugin with five commands (all disabled in
  released notebooks, i.e. those with checksums):
  - `nbgrader:wrap-solution` ("Mark Solution Region"): wraps the selected lines, or the whole
    cell if nothing is selected, in `BEGIN/END SOLUTION`; a cell without nbgrader settings
    also becomes an "Autograded answer" (code) or a "Manually graded answer" (markdown);
  - `nbgrader:wrap-hidden-tests` ("Mark Hidden Tests"): the same for `BEGIN/END HIDDEN TESTS`
    in code cells; a cell without settings becomes "Autograded tests" (1 point);
  - `nbgrader:add-autograded-question` (prompt + answer with a solution region + 1-point tests),
    `nbgrader:add-written-question` (prompt + manually graded answer, 1 point) and
    `nbgrader:add-task` (a 1-point task cell), inserted below the active cell, numbered after the
    graded cells already there, with new random ids.
- The commands are in the command palette (category "Nbgrader") and the first two in the cell
  context menu. The language comes from the notebook's kernelspec.

## Deviations from the plan

- No toolbar buttons (palette and context menu only); and the question templates are separate
  commands instead of one menu.
- A markdown prompt cell is a plain cell (not locked or graded), as in typical assignments.

## Tests

`create_assignment_snippets.spec.ts`: 7 specs (run, pass), including that every template passes
the item 11 cell checks. `tsc --noEmit` is clean. **Not tried in JupyterLab**: the commands
themselves (editor selection handling, inserting cells, the context menu entries).
