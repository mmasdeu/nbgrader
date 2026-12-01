# Item 18: Show where each assignment is in the workflow

## What was wrong

Each row of Manage Assignments has seven unlabelled icon columns. Nothing says which step comes
next, or why an action does not apply yet.

## What changed

- `nbgrader/apps/api.py`: `NbGraderAPI.get_assignment` returns new fields: `generated`,
  `num_autograded`, `num_needs_manual_grade` (submissions with a grade still to give),
  `num_feedback_generated`, `stage` and `next_step`. `assignment_stage(...)` is a pure function
  that works out the stage (`draft`, `generated`, `released`, `collected`, `autograded`, `graded`,
  `feedback`) and the next step (`generate`, `release`, `collect`, `autograde`, `grade`,
  `generate_feedback`, `release_feedback`, or none when it is not available, e.g. no exchange).
- Manage Assignments page: a new **Next Step** column (sortable by stage) shows the stage and a
  button for the next step. The button calls the same handlers as the icons (generate, release,
  collect, generate feedback, release feedback) or goes to the submissions page (autograde, grade).
  The icons now have tooltips. A line in the page instructions explains the column.

## Deviations from the plan

- The icon columns were **not** replaced or moved into a "⋯" dropdown, and disabled actions do
  not get explanatory tooltips: the existing UI tests locate the icons by class
  (`td.preview .glyphicon`, `td.num-submissions a`, ...) and I cannot run them here. The new column
  is added next to them.
- No `feedback_released`: whether feedback has been released lives in the exchange, which this
  call does not read. The "feedback" stage therefore means feedback has been generated.

## Tests

- `nbgrader/tests/utils/test_assignment_stage.py`: 14 cases for `assignment_stage` (pass).
- `test_api.py::test_get_assignment` updated for the new fields at each step (draft, generated,
  released, unreleased, with submissions); the `get_assignment` tests pass.
- **Not tried**: the page in a browser; the formgrader UI tests were not run or updated for the
  new column.
