# Item 14: Readable default cell IDs

## What was wrong

A cell newly given an nbgrader type got an ID like `cell-0123456789abcdef`. These IDs show
up in the formgrader and in the feedback students receive.

## What changed

- `src/create_assignment/ids.ts`: `suggestId(cells, index, type, taken)` builds an ID from the
  nearest markdown heading above the cell (last heading of the nearest markdown cell that has
  one) turned into a short slug (`## Part A: Loops!` gives `part-a-loops`, at most 24
  characters), or `q<n>` when there is no heading, plus a suffix for the type (`-answer` for
  autograded and manual answers, `-tests`, `-task`, `-text` for read-only cells), and `-2`,
  `-3`, ... if the ID is taken.
- It is used when a cell is given a type in the sidebar, when the new commands of item 13
  insert or convert cells (a template gets e.g. `question-3-answer` / `question-3-tests`), and
  for the new IDs given to copies of graded cells (item 10): a copy of `loops-tests` becomes
  `loops-tests-2`.
- `randomCellId` stays as a helper and for callers that give no context.
- Existing IDs are never touched (they are the keys in the gradebook): only cells that get a
  type, or a copy that would duplicate an ID, receive a new one.

## Notes

- The IDs repeat across notebooks (`q1-tests` in several). That is why item 2 (matching the
  original cell by its notebook cell id) had to come first.
- Slugs drop accents and non-ASCII characters, so a heading with no ASCII letters gives the
  `q<n>` form.

## Tests

`create_assignment_ids.spec.ts`: 9 new specs (23 in the pure specs run, all pass).
`tsc --noEmit` is clean. Not tried in JupyterLab.
