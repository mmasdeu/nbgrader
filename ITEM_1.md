# Item 1: Stop pasted cells from making autograde reject the submission

## What was wrong

A student who copy-pasted an nbgrader cell caused `nbgrader autograde` to reject the whole
submission:

- **Copy inside the same notebook.** `DeduplicateIds` blanked the duplicate's metadata with
  `cell.metadata.nbgrader = {}`. The metadata validator read that as schema version 0 and
  raised `SchemaTooOldError`, with a misleading "run `nbgrader update`" message.
- **Cell pasted from another notebook.** `OverwriteCells` deleted only the `grade_id` key of
  a cell whose ID is not in the gradebook. The validator then failed with "nbgrader cell
  does not have a grade_id".

## What changed

- `nbgrader/preprocessors/deduplicateids.py`: delete the `nbgrader` metadata key of the
  duplicate instead of setting it to `{}`.
- `nbgrader/preprocessors/overwritecells.py`: for a cell with an unknown ID, delete the
  whole `nbgrader` key.
- `nbgrader/nbgraderformat/common.py`: `validate_cell` treats an empty `nbgrader` dict like
  no nbgrader metadata, so notebooks damaged by other tools also work.

## Tests

- `nbgrader/tests/preprocessors/test_deduplicateids.py`: assert the key is removed.
- `nbgrader/tests/apps/test_nbgrader_autograde.py`: three end-to-end tests
  (`test_pasted_duplicate_answer_cell`, `test_pasted_duplicate_test_cell`,
  `test_pasted_cell_from_other_notebook`) that run `generate_assignment` and `autograde`
  and check the submission is graded.

## Not done here

Which duplicate is kept (still the last one) is item 2.
