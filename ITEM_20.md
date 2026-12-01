# Item 20: Summary after Generate

## What was wrong

After "Generate", the page only showed the raw log, so a mistake such as a notebook with no tests,
a test worth 0 points or a forgotten hidden test was only noticed after releasing.

## What changed

- `NbGraderAPI.get_assignment_summary(assignment_id)`: for each notebook of the assignment (and in
  total), the number of tests/manual cells (`grade_cells`), `task_cells`, `solution_cells` and
  `hidden_test_regions`, and the points: autograded (`code_points`), manual (`written_points`),
  tasks (`task_points`) and `max_score`. Cell counts and points come from the gradebook; the number
  of hidden-test regions is counted in the source notebook, using the configured
  `ClearHiddenTests.begin_test_delimeter`.
- `POST /formgrader/api/assignment/<id>/assign` adds this as `summary` to its answer when
  generating succeeded (a failure to compute it is only logged).
- The "Success" dialog of Generate shows a table of the summary above the log
  (`createSummaryTable` / `createLogModal` in `static/js/utils.js`).

## Deviation from the plan

The plan added a counter to `ClearHiddenTests`, stored in resources. Passing it back through the
converter would need changes in `capture_log`/the app; counting the delimiter in the source
notebooks gives the same number without touching the preprocessor.

## Tests

`test_api.py::test_get_assignment_summary` (the standard test notebook) and
`test_get_assignment_summary_starter` (tasks, hidden tests and points of the starter notebook) pass.
**Not tried**: the dialog in a browser, and the handler over HTTP.
