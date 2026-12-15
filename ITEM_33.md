# Item 33: Backwards compatibility: old gradebooks and old notebooks are upgraded by themselves

Requested: "Is it possible to detect old notebooks and automatically update them? I would like the new version to be
backwards compatible."

## What was not compatible

- **Gradebooks.** Item 2 added the column `source_cell.cell_uid`. A gradebook from the original was not upgraded when opened
  (`Gradebook` only creates missing *tables*), so the first query of that column failed with an `OperationalError`, and nbgrader
  told the instructor to back up the database and run `nbgrader db upgrade`.
- **Notebooks.** Metadata of an older schema (0, 1, 2) made `generate_assignment`, `autograde` and `validate` stop
  (`SchemaTooOldError`) with "back up your files and run `nbgrader update`". That is also what the original did; it is not
  something that this fork broke, but it is what an instructor with old courses meets first.
- Not a problem (checked): the two-cell autograded types, existing assignments, released notebooks and the exchange are unchanged.

## What was done

- **Gradebook** (`nbgrader/dbutil.py`, `Gradebook.__init__`): when an existing database records an older alembic revision
  than the newest known one, it is **upgraded when opened**. A SQLite file is first copied (`copy2`) to
  `<file>.bak-<old revision>-<time>` next to it and a warning with the path is logged; the copy is made once (an up-to-date
  database is not touched, and the check is one query plus a cached read of the migration scripts, no subprocess). Left alone:
  a database that is not SQLite or is in memory (a warning asks to back it up and run `nbgrader db upgrade`), one that records
  no revision, and one that records a revision this nbgrader does not know (it is from a newer version). All the paths that
  open a gradebook (autograde, the formgrader and its API, export, the Moodle commands) get this.
- **Notebooks** (`nbgrader/preprocessors/upgrademetadata.py`): a preprocessor, `UpgradeMetadata`, upgrades, **in memory**, the
  cells whose nbgrader metadata is older than the current schema (using the upgrade steps of `nbgrader update`), logging how
  many. It is registered first by the base converter and by `autograde` (both of its passes), **whatever the configured list
  of preprocessors**, so it covers `generate_assignment`, `generate_solution`, `autograde` and `generate_feedback`. The
  `Validator` does the same when it reads a notebook (so `nbgrader validate` and the validation of the students' JupyterLab).
  The file that was read is never changed; the output has schema 3. Cells that are up to date are not touched.
- **JupyterLab**: the dialog on opening a notebook with old metadata says that updating is optional and that nbgrader works
  with the notebook as it is ("Old nbgrader metadata"; the "Update now" button is kept).

## Limits

- The gradebook is upgraded *in place*: the original nbgrader will not open it afterwards (use the copy). That cannot be
  avoided, the column is needed.
- A **source** notebook that uses the new one-cell questions needs this fork (the original does not know `SplitCells`); that is
  forward, not backward, compatibility.
- The old schema versions are upgraded as `nbgrader update` does it. A notebook whose metadata cannot be upgraded to a valid
  state still stops with a validation error.
- No automatic upgrade for gradebooks that are not SQLite (PostgreSQL, MySQL), because nbgrader cannot make the copy.

## Tests

`nbgrader/tests/apps/test_backwards_compatibility.py` (10): an old gradebook (made by downgrading a real one one revision) is
upgraded after exactly one copy, keeps its data, and is not copied again; an up-to-date one makes no copy; a newer one is left
alone and not an error; the warning for other databases; a course whose gradebook was downgraded goes through
`generate_assignment`; old source notebooks (the repository's `test-v1` and `test-v2`) go through `generate_assignment` with the
source file byte for byte unchanged and a release of schema 3; an old submission (released notebook rewritten to schema 2)
is autograded and not changed; `validate` on an old notebook does not change the file; the helpers are idempotent. The four
notebook tests fail without the change (checked) and pass with it.
Not run in a browser: the new text of the dialog in JupyterLab.
