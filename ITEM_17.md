# Item 17: Smaller sidebar items

## What changed

- **Points by kind.** The header of the sidebar shows, under the (unchanged) total, a line such as
  `Autograded 4 · Manual 2 · Tasks 1` (`pointsBreakdown` / `describePoints` in `badge.ts`, tested).
  The total's `<input>` was kept (disabled) instead of being replaced by text, because the
  existing UI tests read its value.
- **"Update now" for outdated metadata.** The warning dialog has a new "Update now" button (and
  "Not now"); the command line instructions are kept in the text.
  - New endpoint `POST /formgrader/api/update_notebook_metadata` (`nbgrader/metadata_update.py`):
    it upgrades the nbgrader metadata of a notebook sent as JSON, in memory, like `nbgrader update`
    does for a file, and returns the new `nbgrader` metadata of each cell (or null).
  - The client applies that metadata to the cells of the open notebook (removing it where the
    result has none).
- `closeErrorModal` in the UI test utilities clicks the *first* dialog button, since this dialog
  has two.

## Deviation from the plan

The plan ran `nbgrader update` on the file and then `context.revert()`. Doing it in memory avoids
resolving the notebook's path on the server, writing files from a web request, and throwing away
unsaved edits. The user saves the notebook afterwards (it is then marked as modified).

## Tests

- `nbgrader/tests/utils/test_metadata_update.py` (4 tests, pass): old notebook upgraded, current
  notebook unchanged, cells without metadata, invalid metadata reported.
- A spec for the points breakdown (pure specs run, pass). `tsc --noEmit` is clean.
- **Not tried**: the endpoint over HTTP, the dialog, and the existing "schema version" UI test.
