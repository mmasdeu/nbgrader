# Item 6: Make partial-credit parsing strict and predictable

## What was wrong

`get_partial_grade` called `float()` on the cell's `text/plain` output and gave **full marks**
whenever that failed. On a 2-point test cell:

| Output | Before |
|---|---|
| `False` | 2 / 2 |
| `np.float64(0.5)` (how NumPy 2 displays scalars) | 2 / 2 |
| `-1`, `nan` | 2 / 2 |
| `inf`, or anything above the maximum | `ValueError`: the whole submission failed to autograde |

## What changed (`nbgrader/utils.py`)

- Outputs are read in this order:
  1. the new MIME type `application/vnd.nbgrader.score+json` (`utils.SCORE_MIME_TYPE`) with
     `{"score": x}`, a bare number, or a JSON string of either. It does not depend on how the
     kernel displays numbers (the helper of item 24 will emit it);
  2. `text/plain`: `True` gives full credit, `False` gives 0 (also `np.bool_(...)`), NumPy
     scalar displays such as `np.float64(0.5)` are unwrapped, then `float()`.
- A value above the maximum, including `inf`, is **capped** at the maximum with a warning,
  instead of raising.
- Output that is not usable (not a number, negative, NaN, a list with several values, ...) is
  handled as configured by the new `unparseable_output` option:
  - `full`: full credit (still the default, with a warning that it will change);
  - `manual`: no automatic score, `needs_manual_grade` is set (`SaveAutoGrades` already did
    that for a `None` score);
  - `zero`: no credit.
- `determine_grade(cell, log, unparseable="full")` and `get_partial_grade(..., unparseable=...)`
  take the setting. It is exposed as `SaveAutoGrades.unparseable_output` and
  `Validator.unparseable_output` (set both the same, so what students see in Validate matches
  autograde). The validator copes with the resulting `None` score.

## Behaviour changes to be aware of

- A cell returning more than its points used to abort autograding of that submission
  (`ValueError`); it now gets full credit and a warning. The two tests that asserted the
  `ValueError` were updated.
- `False` now gives 0 and `np.float64(x)` now gives `x` instead of full credit.
- The default for unusable output is unchanged (`full`); switching it to `manual` is left for
  a later release, as planned.

## Tests

- `nbgrader/tests/utils/test_utils.py`: parametrised cases for readable values, unusable values
  under each setting, the MIME type, and `determine_grade` with the setting.
- `nbgrader/tests/preprocessors/test_saveautogrades.py::test_partial_credit_output`: stored
  scores and manual-grading flag for each setting.
