# Item 23: Show late penalties in the formgrader

## What was wrong

The formgrader lists (submissions of an assignment, submissions of a notebook, the pages of a
student) showed the raw score. Only the export and the feedback subtracted the late penalty, so
the instructor saw different numbers from the ones that were exported.

## What changed

- `NbGraderAPI` adds `late_submission_penalty` and `final_score` (= `score` − penalty, never below
  0) to the submissions it returns: `get_submissions`, `get_submission`,
  `get_notebook_submissions`, `get_student_submissions` and `get_student_notebook_submissions`.
  `score` stays the raw score. The penalty is read from the gradebook, where it is kept up to date
  since item 5 (when a manual grade is saved, feedback is generated or grades are exported).
- Pages: a shared `renderScore` (`static/js/utils.js`) is used by the lists of submissions of an
  assignment, of a notebook and the two pages of a student. Without a penalty they look exactly as
  before; with one they show `final / max` and a `late −X` label whose tooltip reads
  `score − penalty (late) = final`. The cell sorts by the final score.
- Grading page: the header of a late submission has a `late, −X` label.
- `get_submission` is now a thin wrapper that adds the penalty to the former implementation, which
  is `_get_submission`.

## Notes

- I did not change `Gradebook.submission_dicts`/`notebook_submission_dicts` or the models'
  `to_dict` (as the plan suggested): the penalty is added in the API layer, so those SQL-based
  dictionaries and their many exact-key tests stay as they are.
- The grading page's label shows the penalty stored when the page is loaded; it does not move while
  scores are typed (the penalty is recomputed on the server when a score is saved).

## Tests

`test_api.py`: the four tests that compare whole submission dictionaries were updated, and a new
`test_late_penalties_in_submissions` checks every list with and without a penalty (raw score
unchanged, final score reduced). **Not tried**: the pages in a browser.
