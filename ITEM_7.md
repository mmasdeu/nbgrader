# Item 7: Check manual scores on the server

## What was wrong

`GradeHandler.put` stored `manual_score` and `extra_credit` exactly as received. The limits
(0 <= score <= max, extra credit >= 0) were enforced only in the browser, so any direct API
call could store negative, too-large, non-finite or non-numeric values.

## What changed

- `validate_manual_grade(data, max_score)` in `formgrader/apihandlers.py`: converts the values
  to floats (empty or missing means "no value"), and raises `ValueError` for a body that is
  not an object, non-numeric or boolean values, NaN/infinity, a score outside `[0, max_score]`
  or negative extra credit.
- `GradeHandler.put` calls it before touching the grade and answers `400` (with the reason)
  on failure; nothing is saved in that case. Also, an empty request body used to crash with
  an `AttributeError`; it is now a 400.
- `formgrade_models.js`: sends numbers (`parseFloat`) instead of strings, and when the server
  rejects the values it flashes the inputs and reloads the saved grade.

## Tests

`nbgrader/tests/apps/test_formgrader_grade_validation.py` tests the validation function
(valid values, clearing a grade, 13 invalid inputs). The handler itself and the JS change are
not covered by an automated test (they need a running formgrader); the JS file was only
syntax-checked.
