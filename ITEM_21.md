# Item 21: Time-zone picker and due-date confirmation

## What was wrong

The create and edit dialogs asked for the "Timezone as UTC offset" in a free-text box with no
checking. A name such as `Europe/Madrid`, a typo or a wrong offset would give a deadline that is
hours off, or an error, and summer time was left to the user.

## What changed

- Both dialogs have a **time zone `<select>`** (IANA names from `Intl.supportedValuesOf`, the
  server's own time zone first and selected, then UTC) instead of the text box.
- A **live confirmation** under the date and zone, e.g. `Due Tue, 8 Dec 2026, 23:59 CET (in 7
  days)`, `No due date: submissions will never be late.`, or `Unknown time zone: ...`
  (`static/js/duedate.js`, plain functions with no dependency on the page).
- Server: new `utils.build_duedate(duedate, timezone)` builds the string that `parse_utc`
  understands. It accepts a UTC offset (`+0200`) or an IANA name (applying summer time for that
  date), and raises `ValueError` for an unknown time zone or an invalid date. The assignment
  `PUT`/`POST` handler turns that into a `400` instead of storing it (or failing with a 500).
  `parse_utc` itself already understood names; it needed no change.
- The page gets the server's time zone name (`default_timezone_name`) next to the numeric one.

## Notes

- The edit dialog shows the stored date in the server's time zone (as before) and preselects that
  zone, so saving without touching the zone keeps the same instant.
- A wall-clock time that does not exist (the hour skipped when summer time starts) is moved
  forward by the hour, in both the preview and the server.
- A browser without `Intl.supportedValuesOf` only offers the server's zone and UTC.
- The existing UI test that expected a numeric offset in the text box was updated for the select.

## Tests

- `test_utils.py`: `build_duedate` for IANA names in summer and winter, offsets, no zone, empty
  date, and invalid zones/dates (all pass).
- `nbgrader/tests/ui-tests/duedate.spec.ts`: 6 specs for the JS helpers (pass, under Node).
- **Not tried**: the dialogs in a browser, and the updated `formgrader.spec.ts` test.
