# Item 8: Make stderr handling configurable and stop dropping stderr

## What was wrong

- Any output on stderr (warnings, `tqdm` progress bars, `logging`) gave a test cell no credit,
  with no way to change that.
- `LimitOutput` dropped every stream after `max_lines`, stderr included, so a test that
  would have failed (stderr output) could pass if it printed more than 1000 lines first.

## What changed

- `utils.has_failed(cell, fail_on_stderr=True)` and
  `utils.determine_grade(..., fail_on_stderr=True)`: with `fail_on_stderr=False` only `error`
  outputs count as failures.
- New option `fail_on_stderr` (default `True`, so behaviour is unchanged) on `SaveAutoGrades`
  and on `Validator`, which should be set to the same value. The validator also uses it when
  listing errors and with `validate_all`.
- `LimitOutput` limits stdout and stderr separately. New option `max_stderr_lines` (default
  100, `-1` for no limit); at least one line of stderr is always kept, so the failure signal
  can no longer be cut off by a flood on stdout. `max_lines` now only applies to stdout.

## Correction to the plan

The plan (and my review) said `IgnorePattern.enabled` was "never checked" and should be
deprecated. That was wrong: `NbGraderPreprocessor.__call__` skips a preprocessor whose
`enabled` is false, and `IgnorePattern` simply defaults it to `False`, so it is opt-in (it
needs `pattern` and `enabled = True`). Nothing was changed there, and the plan was corrected.

## Tests

- `test_utils.py::test_stderr_output_and_fail_on_stderr`
- `test_saveautogrades.py::test_stderr_output` (both settings)
- `test_limitoutput.py`: stderr survives a long stdout, separate stderr limit, at least one
  stderr line, no limits.

The validator option is not covered by a dedicated test.
