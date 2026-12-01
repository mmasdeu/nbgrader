# Item 2: Keep the original cell, not the last copy

## What was wrong

`DeduplicateIds` always kept the last cell with a given nbgrader ID. If a student pasted a
copy of an empty answer cell below the original and wrote their answer in the original,
the empty copy was graded: score 0, comment "No response.", and no manual grading was
requested.

## What changed

- `SourceCell` has a new nullable column `cell_uid`, with the Alembic migration
  `a1c2e3f4b5d6_add_source_cell_uid.py`. `SaveCells` stores the notebook cell `id` there
  when an assignment is generated. The released notebook keeps that `id`, while JupyterLab
  gives a pasted copy a new one. (It is in the gradebook, not in the nbgrader metadata,
  because metadata schema v3 rejects extra keys.)
- `DeduplicateIds` now groups cells by ID and keeps one per group:
  1. the cell whose `id` equals the stored `cell_uid`;
  2. answer cells: the one the student changed (the first one if none or several);
  3. other cells (tests, read-only): the last one, as before.

  The other copies lose their nbgrader metadata and stay as ordinary cells.
  It reads the gradebook the same way `OverwriteCells` does; without a database it uses
  the fallbacks.

## Tests

- `test_deduplicateids.py`: changed-answer fallback (both orders), original-ID match (both
  orders). The "last one wins" assertion for answer cells was replaced.
- `test_nbgrader_autograde.py::test_pasted_copy_of_unanswered_cell_is_ignored`: end to end.
- Also fixed two existing tests (`test_handle_failure*`) that used a notebook with unknown
  cell IDs to force a failure. Item 1 makes such notebooks grade fine, so they now use a
  corrupt notebook file instead.

## Notes

- Assignments generated before this change have no `cell_uid`; they use the fallbacks until
  regenerated.
- Existing gradebooks are migrated with `nbgrader db upgrade`.
