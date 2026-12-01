# Item 5: Recalculate late penalties after manual grading

## What was wrong

The late penalty was computed once, during `nbgrader autograde`, from the score at that
moment, when manually graded cells still counted as 0. Nothing recomputed it afterwards, so
with `penalty_method = 'zero'` a late student kept every manually graded point. Example (from
the new tests): autograde score 2, manual grades add 5 more, penalty stayed 2 instead of 7.

## What changed

- New module `nbgrader/latepenalty.py` with `update_late_penalty(...)` (the logic that used to
  live in `AssignLatePenalties.preprocess`, including the clamp of the penalty to
  `[0, score]`) and `get_late_penalty_plugin(parent)`, which builds the plugin selected by
  `AssignLatePenalties.plugin_class` so the existing configuration keeps working.
- `AssignLatePenalties` now calls the helper (no behaviour change while autograding).
- The penalty is recomputed from the current score wherever it is read or the score changes:
  - `GetGrades` (feedback generation);
  - `CsvExportPlugin.export` (every notebook of each exported submission);
  - `GradeHandler.put` in the formgrader, after a manual score is saved.

## Tests

- `test_nbgrader_export.py::test_export_late_penalty_after_manual_grading` (end to end) and
  `test_getgrades.py::test_late_penalty_uses_current_score`. Both fail on the old code
  (checked) and pass now.

## Notes

- Exporting and generating feedback now write the recomputed penalty back to the gradebook.
- The formgrader's `GradeHandler` change is covered by the same helper but has no dedicated
  test of its own (the formgrader API tests need a running server).
- Custom plugins keep their signature `late_submission_penalty(student_id, score,
  total_seconds_late)`; item 22 will add `max_score`.
