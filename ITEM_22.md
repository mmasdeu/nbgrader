# Item 22: Better late-penalty options

## What changed

- `LateSubmissionPlugin` (`nbgrader/plugins/latesubmission.py`) has two new methods besides
  `none` and `zero`: `percent_per_day` and `percent_per_hour` (any part of a period counts as a
  whole one), and new options:
  - `penalty_percent` (default 10): the percentage per day/hour;
  - `max_penalty_percent` (default 100): the cap;
  - `grace_period` (seconds, default 0): lateness within it is not penalized; a longer delay is
    counted from the end of the grace period. It applies to `zero` too;
  - `penalty_base` (`score`, the default, or `max_score`): what the percentage is a percentage of.
- `late_submission_penalty(student_id, score, total_seconds_late, max_score=None)`: the plugin is
  given the notebook's maximum score. `update_late_penalty` (item 5) passes `max_score` only to
  plugins that accept it (by `inspect.signature`: a `max_score` parameter or `**kwargs`), so
  existing custom plugins with the three-argument signature keep working.
- The penalty is still clamped to `[0, score]` afterwards.
- `docs/source/plugins/late-plugin.rst` documents the options and the optional argument.

## Behaviour notes

- With the defaults nothing changes. `zero` with a submission that is not late (never called in
  practice) now returns None instead of the score plus an error in the log.
- `max_score` is the notebook's, so with several notebooks each is penalized by its own points.

## Tests

`nbgrader/tests/api/test_latepenalty.py` (15, pass): `none`/`zero`, per day (including the cap and
partial days), per hour, `max_penalty_percent`, `penalty_base`, the grace period, and through the
gradebook with the built-in plugin, a plugin without `max_score`, a plugin with `**kwargs`, and the
clamp to the score.
