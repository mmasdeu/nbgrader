# Item 25: Normalise whitespace when detecting unanswered solution cells

## What was wrong

A solution cell that students had not touched got an automatic 0 ("No response.") by comparing
checksums, so adding a single space or a blank line sent it to manual grading, like a real answer.

## What changed

- `utils.normalize_source` (trailing/leading whitespace, runs of spaces and blank lines ignored)
  and `utils.is_unanswered(cell, stub_source=None)`: a solution cell is unanswered if its checksum is
  unchanged (as before) **or** its normalised source equals the normalised source students received.
- `determine_grade(..., stub_source=None)` uses it (without a stub it behaves as before).
- `SaveAutoGrades` passes the stub for solution cells and uses `is_unanswered` for the "No response."
  comment, too. The stub comes from the gradebook: `SourceCell.source` already is the student version,
  because `generate_assignment` runs `SaveCells` after `ClearSolutions` (checked by a test).
- `DeduplicateIds` (item 2) uses the same comparison when it looks for the answered copy of a
  duplicated cell.
- `compute_checksum` is untouched (`OverwriteCells` relies on it to detect changes to locked cells).

## Deviation from the plan

No `answer_checksum` field, no metadata schema v4 and no gradebook column: comparing with the stored
student version needs none of them, so there is no migration and the JupyterLab extension is
unchanged. The cost: the `Validator` (the students' Validate button) has no gradebook, so it still
uses the checksum only and a cell with only whitespace changes is, there, an answered cell.

## Tests

- `test_utils.py`: `normalize_source`, `is_unanswered` and `determine_grade` with a stub.
- `test_saveautogrades.py`: whitespace-only change gives 0 and "No response." without manual grading;
  a real answer still needs manual grading.
- `test_deduplicateids.py`: a whitespace-only copy is not taken for the answered one.
- `tests/apps/test_unanswered_cells.py` (end to end): the stored source is the stub; a whitespace-only
  submission gets 0 automatically; a real answer is left for manual grading.
