# Item 24: Built-in helper for partial credit inside one cell

## What was wrong

A tests cell was all or nothing unless the instructor wrote the scoring code, and the way to do it
(end the cell with a number) was not documented, nor did it give the student any detail.

## What changed

- New module `nbgrader/grading.py` (standard library only; IPython is used if present):
  - `checks(total_points, show_names=True)`, a context manager with
    `check(name, condition, weight=1)`. When the block ends it prints a report
    (`PASSED name` / `FAILED name`, and `N of M checks passed: x of y points`) and displays the score,
    which is the weighted fraction of the checks that passed. If an exception ends the block there is
    no score and nothing is hidden: the cell fails as usual. `show_names=False` hides the names of the
    checks (the report says `check 1`, ...).
  - `partial_credit(score)` / `PartialCredit`: an object that displays as the score with the MIME type
    `application/vnd.nbgrader.score+json`.
- `utils.determine_grade` now also reads a score from a `display_data` output that has that MIME type
  (until now only `execute_result` outputs were read, and `display()` produces `display_data`), so
  the helper's score is used. Other `display_data` (images, ...) is still ignored.
- FAQ entry "How can an autograder tests cell give partial credit?" in `docs/source/user_guide/faq.rst`:
  the helper, plain numbers and booleans, the MIME type for producing the score by hand, copying
  `grading.py` when students' kernels lack nbgrader, and `unparseable_output`.

## Deviation from the plan

The MIME type is documented in the FAQ, not in the user guide notebook
`creating_and_grading_assignments.ipynb`, to avoid editing that large notebook's JSON.

## Tests

- `nbgrader/tests/utils/test_grading.py` (10): MIME bundle, scoring and weights, hidden names, no checks,
  the context manager (report printed and score displayed; nothing on an exception), and that
  `determine_grade` reads the displayed score (capped at the points of the cell, error before it gives 0,
  unrelated `display_data` ignored).
- `nbgrader/tests/apps/test_grading_helper.py` (end to end, through a real kernel): a student with 2 of 4
  checks right gets 2 points, and the report is in the autograded output. The test points the kernel's
  `PYTHONPATH` at this checkout, as the environment has an older nbgrader installed.
