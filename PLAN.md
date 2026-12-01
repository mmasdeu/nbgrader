# Improvement plan: grading and assignment creation

This plan collects the problems found in a review of nbgrader's grading pipeline and its
assignment-creation interface. The items are in the recommended order of work:

1. Copy-pasted cells, which currently make autograde reject the whole submission.
2. Other grading bugs that silently produce wrong grades.
3. Bugs in the assignment-creation interface.
4. Improvements to the Create Assignment sidebar in JupyterLab.
5. Improvements to the formgrader's Manage Assignments page.
6. New grading features.

Each item gives the problem and then how to implement it. **Verified** means the behaviour
was reproduced by running the code. **From reading the code** means it was found by
reading the code and should be reproduced before fixing.

---

## Phase 1: Copy-pasted cells

Students often copy and paste cells: to keep a backup of an answer, to split a long answer
over several cells, to have a test next to their work, or by bringing a cell over from
another notebook. A pasted copy keeps all of the original's metadata, including its
nbgrader ID. Autograde then sees two cells with the same ID.

These scenarios were run through `nbgrader autograde` on a small course: one autograded
answer, one test cell, one manually graded written answer.

| Student action | Today | With item 1 only | With items 1–3 |
|---|---|---|---|
| Copies the empty written-answer cell, pastes it below, answers in the original | Whole submission rejected | Answer ignored: **0, "No response."**, not marked for manual grading | Original graded; grader alerted |
| Copies the test cell and pastes it at the top | Whole submission rejected | Correct grade | Correct grade; grader alerted |
| Pastes a graded cell from another notebook | Whole submission rejected | Correct grade | Correct grade |

### ~~1. Stop pasted cells from making autograde reject the submission~~ (done, see ITEM_1.md)

**Problem (verified).** There are two separate causes:
- **A copy within the same notebook.** `DeduplicateIds` blanks the duplicate's metadata
  with `cell.metadata.nbgrader = {}`
  ([deduplicateids.py:36](nbgrader/preprocessors/deduplicateids.py#L36)) instead of
  deleting the key. The next step, `CheckCellMetadata`, reads the empty dict as metadata
  schema version 0 and raises `SchemaTooOldError`. Autograde then rejects the submission and
  tells the instructor to run `nbgrader update`, which is misleading and doesn't help.
  The existing tests in `test_deduplicateids.py` only run the preprocessor on its own, so
  they don't catch this.
- **A cell pasted from another notebook.** Its ID isn't in the gradebook.
  `OverwriteCells` deletes only the `grade_id` key
  ([overwritecells.py:205](nbgrader/preprocessors/overwritecells.py#L205)). The metadata
  validator then fails with "nbgrader cell does not have a grade_id".

**Implementation.**
- `deduplicateids.py`: replace `cell.metadata.nbgrader = {}` with
  `del cell.metadata["nbgrader"]`.
- `overwritecells.py`: replace `del cell.metadata.nbgrader['grade_id']` with
  `del cell.metadata["nbgrader"]`, so the foreign cell becomes an ordinary cell.
- As a safety net, make `MetadataValidator.validate_cell`
  ([nbgraderformat/common.py](nbgrader/nbgraderformat/common.py)) treat an empty
  `nbgrader` dict the same as no nbgrader metadata, so notebooks damaged by other tools
  don't fail either.
- These two one-line changes were tried on a scratch copy of the package. All three
  scenarios in the table then autograded successfully.
- **Tests:** in `nbgrader/tests/apps/test_nbgrader_autograde.py`, add submissions with
  - a duplicated written-answer cell,
  - a duplicated test cell,
  - a cell whose `grade_id` is not in the gradebook.

  Check that autograde succeeds and the scores are correct.

### ~~2. Keep the original cell, not the last copy~~ (done, see ITEM_2.md)

**Problem (verified, with item 1 applied).** `DeduplicateIds` always keeps the *last*
cell with a given ID. In the first scenario of the table, the student pastes a copy of the
empty answer cell below the original and writes their answer in the original. The empty
copy is kept and graded, and the student's real answer becomes an ordinary cell. The
result: score 0, automatic comment "No response.", `needs_manual_grade = False`. The
grader is never asked to look at it.

**Key fact (verified).** Since nbformat 4.5, every cell has its own `id`.
`generate_assignment` keeps these IDs unchanged from the source notebook to the released
notebook. JupyterLab gives a pasted copy a **new** `id`. So the original can be told apart
from its copies by comparing its `id` with the one in the released notebook.

**Implementation.**
- **Store the original cell ID.**
  - Add a nullable column `SourceCell.cell_uid = Column(String(64))` in
    [api.py](nbgrader/api.py) (`SourceCell`), with an Alembic migration in
    `nbgrader/alembic/versions/`.
  - In `SaveCells._create_source_cell`
    ([savecells.py:151](nbgrader/preprocessors/savecells.py#L151)), store
    `cell.get("id")`.
  - Do not store it in the nbgrader metadata: schema v3 has `"additionalProperties": false`
    ([v3.json:55](nbgrader/nbgraderformat/v3.json#L55)). Adding a key would need a schema v4
    and matching changes in the JupyterLab extension.
- **Choose which cell to keep.** Rewrite `DeduplicateIds.preprocess` to first group cells
  by `grade_id`. For each ID that appears more than once:
  1. Keep the cell whose `cell.id` equals the stored `cell_uid`. `DeduplicateIds` gets
     gradebook access the same way `OverwriteCells` does, from
     `resources['nbgrader']['db_url']`.
  2. Otherwise use a fallback. This covers assignments generated before the migration,
     notebooks older than nbformat 4.5, and editors that create new IDs.
     - *Answer cells:* keep the first cell whose checksum differs from the released
       checksum, i.e. one the student actually answered. If none or several were answered,
       keep the first and mark the case as ambiguous (item 3).
     - *Locked cells* (tests, read-only): their content is restored from the gradebook
       anyway, so position is what matters. Keep the first copy that comes after the
       previously kept nbgrader cell in source order, so tests still run after the answer
       they check. Otherwise keep the first copy.
  3. Remove the nbgrader metadata from the other copies (item 1). They stay in the
     notebook and still run as ordinary cells.
- Moving a cell with cut and paste leaves only one copy, so none of this applies to moves.
- **Tests:** in `test_deduplicateids.py`, add cases for
  - a cell-ID match where the original is first, and where it is last;
  - the "answered" fallback;
  - the position fallback for locked cells.

  The three existing tests assert "last one wins" and need updating.

### ~~3. Tell graders and students about pasted copies~~ (done, see ITEM_3.md)

**Problem.** A duplicate only produces a warning in the autograde log. The formgrader shows
nothing. The student's Validate button doesn't check for copies either.

**Implementation.**
- **Graders.**
  - `DeduplicateIds` marks the kept cell with `cell.metadata["nbgrader_duplicates"] =
    {"count": n, "ambiguous": bool}`. This is outside the `nbgrader` key, which the schema
    restricts. The marker survives into the autograde step because that step reads the file
    written by the sanitize step.
    - nbconvert's `ClearMetadataPreprocessor` is in the autograde list. It is turned off by
      default, but if an instructor turns it on it would remove the marker, so add the key
      to its `preserve_cell_metadata_mask`.
  - In `SaveAutoGrades`, when the marker is present:
    - set `needs_manual_grade = True` on that grade;
    - set the automatic comment to "This cell was copied N times in the submission. Only
      the original was graded; check the copies.";
    - set `SubmittedNotebook.flagged = True`, which the formgrader already shows;
    - remove the marker.
  - Label the copies themselves in the autograded and feedback notebooks: a first line
    `# nbgrader: copy of 'q2_answer' (not graded)` in code cells, or an italic note in
    Markdown cells. Graders and students then see which cell counted.
- **Students.**
  - In `Validator.validate` ([validator.py:294](nbgrader/validator.py#L294)), look for
    repeated `grade_id`s before running the notebook. Return them under a new result key
    `duplicated` (source excerpt and ID).
  - Show them in `validate_and_print` and in the Validate dialog (add a branch in
    [src/common/validate.ts](src/common/validate.ts)). Message: "These cells are copies of
    graded cells. Only the original is graded. Delete the copy, or move your work into the
    original."
  - The validator runs without the gradebook, so it can't detect cells pasted from other
    notebooks. Item 1 handles those on the server.
- **Tests:**
  - `test_saveautogrades.py`: the marker sets the flag, the comment and manual grading.
  - `test_nbgrader_validate.py`: the `duplicated` result.

### ~~4. Turn pasted copies into ordinary cells in the student's JupyterLab~~ (done, see ITEM_4.md)

**Problem (from reading the code; check in JupyterLab).** A pasted copy keeps
`deletable: false` and `editable: false`, which `LockCells` adds to released notebooks
([lockcells.py](nbgrader/preprocessors/lockcells.py)). A student who pastes a test cell
therefore ends up with an extra copy they can neither edit nor delete. Preventing the
duplicate when it is pasted avoids the whole problem for JupyterLab users. Items 1–3 are
still needed for other editors and for submissions already collected.

**Implementation.**
- Add a small plugin `src/paste_guard/index.ts`, registered in [src/index.ts](src/index.ts)
  next to the student-facing plugins (assignment list, validate).
- It only acts on released notebooks: those with at least one cell carrying
  `nbgrader.checksum`. Only `generate_assignment` adds checksums, so the instructor's
  source notebooks are left alone.
- On the notebook's `model.cells.changed` signal with type `'add'`, go through **every**
  cell in `newValues` (see item 10). For each new cell whose `grade_id` already exists in
  another cell:
  - remove `nbgrader`, `deletable` and `editable` from the **new** cell's metadata;
  - show a JupyterLab notification: "You pasted a copy of a graded cell. The copy is now an
    ordinary cell; only the original is graded."
- Moves by cut and paste, and undoing a delete, are not affected. The original is gone
  first, so its ID isn't repeated and its metadata is kept.
- Add a setting to turn the plugin off (`schema/paste-guard.json`).
- **Tests:** Playwright tests in `nbgrader/tests/ui-tests`:
  - copy and paste a test cell: the copy has no nbgrader metadata and can be deleted;
  - cut and paste a test cell: its metadata is kept.

---

## Phase 2: Other grading bugs

### ~~5. Recalculate late penalties after manual grading~~ (done, see ITEM_5.md)

**Problem (verified).** `AssignLatePenalties` works out the penalty during `nbgrader autograde`,
using `SubmittedNotebook.score` at that moment
([latesubmissions.py:67](nbgrader/preprocessors/latesubmissions.py#L67)). Manually graded
cells still count 0 then. Nothing recalculates the penalty afterwards:
`GetGrades`, the export plugin and the formgrader all read the stored value. With
`penalty_method = 'zero'`, a late student keeps every manually graded point.
Example: 5 autograded points plus 4 manually graded points gives an exported score of 4
instead of 0.

**Implementation.**
- Move the penalty calculation into a shared helper, e.g. a new module
  `nbgrader/latepenalty.py`:
  ```python
  def update_late_penalty(gb, plugin, notebook_id, assignment_id, student_id) -> float | None
  ```
  It contains the current logic from `AssignLatePenalties.preprocess`: reset the penalty,
  call `plugin.late_submission_penalty(...)`, apply `_check_late_penalty` (keep it between
  0 and the score) and commit.
- `AssignLatePenalties.preprocess` calls the helper (no change in behaviour).
- Call the helper again wherever the score can have changed since autograde, or wherever
  the penalty is read:
  - **`GetGrades.preprocess`** (used by `generate_feedback`): recalculate before reading
    `notebook.late_submission_penalty`.
  - **`CsvExportPlugin.export`** ([export.py:118](nbgrader/plugins/export.py#L118)):
    recalculate each notebook of the submission before reading
    `submission.late_submission_penalty`.
  - **`GradeHandler.put`** ([apihandlers.py:57](nbgrader/server_extensions/formgrader/apihandlers.py#L57)):
    after saving a manual score, recalculate the penalty for that grade's notebook, so the
    formgrader is always up to date.
- Getting the plugin in each place: create `AssignLatePenalties(parent=<configurable>)` and
  call `init_plugin()`. That reuses the existing setting
  `AssignLatePenalties.plugin_class` without a new configuration option. In the formgrader,
  the parent is `self.api` (an `NbGraderAPI`, which carries the configuration). The export
  plugin and `GetGrades` are already configurable objects.
- **Tests:**
  - `nbgrader/tests/apps/test_nbgrader_export.py`: with `penalty_method='zero'`, autograde
    a late submission that has a manually graded cell, set a manual score through the
    gradebook, export, and expect a score of 0.
  - The same scenario in `test_nbgrader_generate_feedback.py`, checking the feedback total.

### ~~6. Make partial-credit parsing strict and predictable~~ (done, see ITEM_6.md)

**Problem (verified).** `get_partial_grade` ([utils.py:75](nbgrader/utils.py#L75)) runs
`float()` on `text/plain` and gives **full marks** when that fails. On a 2-point test cell:

| Output | Result |
|---|---|
| `False` | 2 / 2 |
| `np.float64(0.5)` (NumPy 2 display) | 2 / 2 |
| `-1`, `nan` | 2 / 2 |
| `inf`, or above the maximum | `ValueError`, autograding of the whole submission fails |

**Implementation.**
- Rewrite `get_partial_grade` to understand outputs in this order:
  1. A dedicated MIME type `application/vnd.nbgrader.score+json` with `{"score": x}` if
     present. This is used by the helper in item 24, and other kernel languages can
     produce it too.
  2. `text/plain` stripped of whitespace:
     - `True` gives full marks and `False` gives 0.
     - Unwrap NumPy scalar displays with
       `re.fullmatch(r"np\.(?:float|int)\d*\((.*)\)", s)`.
     - Then try `float()`.
- Values out of range:
  - `x > max_points`, including `inf`: cap at `max_points` and log a warning. Do not raise.
  - `x < 0` or `nan`: treat as unreadable.
- Unreadable output: add a setting `SaveAutoGrades.unparseable_output = Enum(['full',
  'manual', 'zero'])`, passed to `determine_grade(cell, log, unparseable=...)`.
  - `'manual'` returns `None`, so `SaveAutoGrades._add_score` already sets
    `needs_manual_grade=True`.
  - Default: `'full'` for one release with a `DeprecationWarning` in the log, then switch
    to `'manual'`. The code already warns that this will change.
- Give the `Validator` ([validator.py:125](nbgrader/validator.py#L125)) a matching setting,
  so students' Validate results agree with autograde.
- **Tests:** add parametrised cases to `nbgrader/tests/utils/` for every row of the table,
  plus the MIME-type path.

### ~~7. Check manual scores on the server~~ (done, see ITEM_7.md)

**Problem (from reading the code).** `GradeHandler.put` saves `manual_score` and
`extra_credit` exactly as received. The limits only exist in the browser
([formgrade_models.js:47](nbgrader/server_extensions/formgrader/static/js/formgrade_models.js#L47)),
so any direct API call can store negative, too-large or non-numeric values.

**Implementation.**
- In `GradeHandler.put`, convert each value with `float()` unless it is `None`:
  - reject non-finite values;
  - require `0 <= manual_score <= grade.max_score`;
  - require `extra_credit >= 0`.
- On failure, raise `web.HTTPError(400, reason=...)` and do not commit anything.
- In `formgrade_models.js`, send numbers rather than strings (`parseFloat`), and on a 400
  error show the existing `animateInvalidValue` effect and re-fetch the model.
- **Tests:** add API cases for each invalid input to the formgrader API tests
  (`nbgrader/tests/ui-tests` or a new tornado handler test).

### ~~8. Make stderr handling configurable and stop dropping stderr~~ (done, see ITEM_8.md)

**Problem (verified).** Any `stderr` output gives 0 points
([utils.py:149](nbgrader/utils.py#L149)), including warnings, `tqdm` progress bars and
`logging` output. (Correction: `IgnorePattern` is opt-in, not broken: it needs both `pattern` and
`enabled = True`; `enabled` is checked by `NbGraderPreprocessor.__call__`.) `LimitOutput` drops
every stream after `max_lines`, stderr included
([limitoutput.py:31](nbgrader/preprocessors/limitoutput.py#L31)), so a failing test can pass
if it prints a lot first.

**Implementation.**
- Add `fail_on_stderr: bool = True` as a parameter of `determine_grade` and `has_failed`,
  exposed as a setting on `SaveAutoGrades` and `Validator`. When it is `False`, only
  `output_type == 'error'` counts as a failure.
- `LimitOutput._limit_stream_output`: truncate only `stdout`. Always keep `stderr` streams,
  shortened to a few lines with a "… stderr truncated" marker if needed, so the failure
  signal survives.
- **Tests:** extend `test_limitoutput.py` (stdout flood followed by stderr) and
  `test_saveautogrades.py` (warning on stderr, with each setting value).

---

## Phase 3: Assignment-creation bugs

### ~~9. Validate assignment names and reject duplicates~~ (done, see ITEM_9.md)

**Problem (from reading the code).**
- The "Add New Assignment" dialog only rejects `+`
  ([manage_assignments.js:532](nbgrader/server_extensions/formgrader/static/js/manage_assignments.js#L532)).
- Its PUT request calls `update_or_create_assignment`
  ([apihandlers.py:137](nbgrader/server_extensions/formgrader/apihandlers.py#L137)).
  Creating an existing name therefore silently replaces that assignment's due date and adds
  a second row to the table.
- A blank name closes the dialog without a message.
- Names with spaces or characters that are unsafe in URLs or folder names are accepted.

**Implementation.**
- **Client** (`createAssignmentModal`):
  - trim the name;
  - require `/^[A-Za-z0-9_-]+$/`;
  - check `models.get(name)` for duplicates;
  - show each error in the existing `#create-error` box instead of closing the dialog.
- **Server:** add a POST route that only creates, e.g. `POST /formgrader/api/assignment/<id>`,
  returning 409 if the assignment exists and 400 for an invalid name. Keep PUT for updates.
  In the Backbone model, use `save(..., {method: 'post'})` (or a custom `sync`) when
  creating.
- Put the name rule in one place, e.g. `nbgrader.utils.is_valid_assignment_name`, and use
  it on the server and in the `generate_assignment` command line.

### ~~10. Handle pasted cells correctly in the Create Assignment sidebar~~ (done, see ITEM_10.md)

**Problem.**
- *Several cells pasted at once (from reading the code; reproduce first).*
  `_onCellsListChange` only handles `args.newValues[0]` for `'add'`
  ([create_assignment_extension.ts:692](src/create_assignment/create_assignment_extension.ts#L692)).
  In JupyterLab 4, inserting several cells at once (paste, undo of a multi-cell delete)
  produces one event containing all of them.
- *Instructor copies of nbgrader cells.* A copy pasted while writing an assignment keeps
  the original's ID. `generate_assignment` then rejects the notebook for a duplicate ID
  ([nbgraderformat/v3.py:110](nbgrader/nbgraderformat/v3.py#L110)), and the sidebar only
  reports the problem when the notebook is saved.

**Implementation.**
- Loop over `args.newValues`, calling `_addCellWidget(cell, args.newIndex + i)`.
- Check the same assumption in the `'move'` and `'set'` branches.
- When an added cell's `grade_id` is already used by another cell, give the new cell a
  fresh ID right away: `suggestId` from item 14, or the current random ID until item 14 is
  done. A cut and paste (move) doesn't repeat the ID, so it keeps its ID.
- **Test:** add Playwright tests in `nbgrader/tests/ui-tests`:
  - copy 3 cells and paste them: the sidebar has 3 new cell widgets;
  - copy a graded cell and paste it: the copy gets a different ID.

---

## Phase 4: Create Assignment sidebar

### ~~11. Check cells as they change, with a clickable list of issues~~ (done, see ITEM_11.md)

**Problem.**
- IDs are only checked when you save (`_onValidateIds`). Only the first problem is shown,
  and the message doesn't say which cell has it.
- Errors about markers only appear in the log after clicking Generate in the formgrader
  ([clearsolutions.py:126](nbgrader/preprocessors/clearsolutions.py#L126),
  [clearsolutions.py:160](nbgrader/preprocessors/clearsolutions.py#L160)).
- A cleared or negative points value silently becomes 0
  ([create_assignment_model.ts:202](src/create_assignment/create_assignment_model.ts#L202)).

**Implementation.**
- New module `src/create_assignment/lint.ts` containing a pure function:
  ```ts
  lintNotebook(cells: ICellModel[]): Issue[]   // Issue = {cellId, severity, message}
  ```
  It checks for:
  - invalid IDs, and duplicate IDs (reporting every cell involved);
  - unmatched `### BEGIN SOLUTION`/`### END SOLUTION` and `### BEGIN HIDDEN TESTS`/`### END
    HIDDEN TESTS` markers (marker text should match the Python defaults in
    `ClearSolutions`/`ClearHiddenTests`);
  - solution markers in a cell that isn't a solution cell;
  - a test or task cell with 0 points;
  - an empty or `NaN` points field;
  - an "Autograded answer" with no "Autograded tests" cell after it (warning only).
- Run it with a ~300 ms debounce on `metadataChanged`, the cell list's `changed` signal,
  and the content changes of nbgrader cells.
- Show the results in a new `IssuesWidget` at the top of `NotebookPanelWidget`. Clicking an
  issue sets `notebookPanel.content.activeCellIndex` and scrolls to the cell, reusing
  `_activeCellWidgetListener`.
- Mark the affected `CellWidget`s with a CSS class (e.g. `nbgrader-mod-error`).
- Keep the save-time dialog, but have it list every issue instead of the first one.
- Points input: on `change`, if `valueAsNumber` is `NaN` or negative, keep the old value
  and add the error class instead of silently writing 0.
- **Tests:** Jest unit tests for `lintNotebook` (pure function, easy to test); one
  Playwright test for clicking an issue.

### ~~12. Show nbgrader settings on the cells themselves~~ (done, see ITEM_12.md)

**Problem.** The cell settings live in a separate right-hand panel, matched to cells only by
a copied `[n]:` prompt. On long notebooks you have to scroll two lists side by side.

**Implementation.**
- Add a `DocumentRegistry.WidgetExtension<NotebookPanel, INotebookModel>` registered in
  `src/index.ts`. For each cell (and on the cell list's `changed` signal), it inserts a
  small `CellBadge` widget at the top of the cell:
  ```ts
  (cell.layout as PanelLayout).insertWidget(0, badge)
  ```
- The badge shows type, points, ID and the lock state, colour-coded by type. It updates on
  `cell.model.metadataChanged` using the existing `CellModel.newToolData`. It is hidden
  for cells without nbgrader settings.
- Clicking the badge opens a popup with the type, ID and points controls. Move the control
  building out of `CellWidget` (`_newTaskElement`, `_newIdElement`, `_newPointsElement`)
  into a shared `CellControls` class so the sidebar and the popup use the same code.
- Add a setting (in `schema/*.json`) to show or hide badges. The sidebar becomes an
  optional overview.
- Show item 11's error state on the badge as well.

### ~~13. Snippet buttons and question templates~~ (done, see ITEM_13.md)

**Implementation.**
- Register commands in `src/index.ts`, shown in the notebook toolbar and the cell context
  menu when the Create Assignment extension is active:
  - `nbgrader:wrap-solution`: wraps the selected lines (or the whole cell) in
    `### BEGIN SOLUTION` / `### END SOLUTION`, using the editor
    (`cell.editor.getSelection()`, `model.sharedModel.updateSource`). If the cell isn't
    already a solution cell, it also makes it one.
  - `nbgrader:wrap-hidden-tests`: the same for hidden tests, for test cells only.
  - `nbgrader:add-question`: a menu offering "Autograded question" (markdown prompt,
    autograded answer cell with a stub, autograded tests cell with points), "Written
    question" (prompt, manually graded answer) and "Task" (one task cell). It inserts the
    cells below the active one with `sharedModel.insertCells` and fills in the nbgrader
    settings with `CellModel.setNbgraderData`.
- Use the kernel language to choose comment markers (`#` vs `//`); fall back to `#`.

### ~~14. Readable default cell IDs~~ (done, see ITEM_14.md)

**Problem.** New IDs are `cell-` plus 16 random hex characters
([create_assignment_extension.ts:348](src/create_assignment/create_assignment_extension.ts#L348)).
These IDs appear in the formgrader and in students' feedback.

**Implementation.**
- Replace `_randomString` with `suggestId(notebook, cell, type)`:
  - find the nearest markdown heading above the cell and turn it into a short slug, falling
    back to `q<n>` (n = number of the question in the notebook);
  - add a type suffix (`-answer`, `-tests`, `-task`);
  - add `-2`, `-3`, … if the ID is already taken.
- Only apply this to newly typed cells. Never change existing IDs, because they are the
  keys in the gradebook database.
- **Do item 2 first.** Readable IDs repeat across notebooks (many notebooks will have a
  `q1-tests`). A cell a student pastes from another notebook will then share an ID with a
  real cell here, and item 1's "unknown ID" handling won't catch it. Item 2's cell-ID
  matching keeps the real cell. Without item 2, the pasted cell could be graded in its
  place.

### ~~15. Explain the cell types~~ (done, see ITEM_15.md)

**Implementation.**
- In `_newTaskElement`, add a `title` to each `<option>` and a short line of help text
  under the dropdown that updates on change. Example: "Autograded answer: students write
  code here; it is graded by the tests cells below it; not worth points itself."
- For markdown cells, show the autograded options as disabled with "(code cells only)"
  instead of removing them.
- Replace the `<a><li class="fa fa-lock">` lock indicator with a `<span role="img"
  aria-label="Locked: student changes will be overwritten">`, and add a visible "locked"
  label in the badge (item 12).

### ~~16. "Preview as student" toggle~~ (done, see ITEM_16.md)

**Implementation.**
- Server: add a formgrader API endpoint
  `POST /formgrader/api/preview_student_version` that takes the notebook source, runs the
  `GenerateAssignment` preprocessors that don't touch the database (`ClearSolutions`,
  `ClearHiddenTests`, `ClearMarkingScheme`, `LockCells`, `ClearOutput`) in memory, and
  returns the notebook JSON. Reuse the nbconvert exporter setup from
  `nbgrader/converters/generate_assignment.py`.
- Client: a toolbar toggle that opens the result in a read-only notebook viewer next to the
  source (e.g. a `MainAreaWidget` around a read-only `Notebook` widget, or a temporary
  file opened with the notebook factory and `readOnly` set).
- Show errors from the preprocessors (missing END markers, etc.) in the same view.

### ~~17. Smaller sidebar items~~ (done, see ITEM_17.md)

**Implementation.**
- **Total points.** Replace the disabled `<input>` in `NotebookHeaderWidget` with text,
  broken down as "Autograded X · Manual Y · Tasks Z · Total N". `_calcTotalPoints` already
  loops over cells; split the sum by `getType`.
- **Old-metadata warning.** Add an "Update now" button to `_warnSchemaVersion`. It calls a
  new endpoint that runs `nbgrader update` on the notebook path (`UpdateApp` in
  `nbgrader/apps/updateapp.py`) and then reloads the document with
  `context.revert()`. Keep the command-line instructions as a fallback.

---

## Phase 5: Manage Assignments page

### ~~18. Show where each assignment is in the workflow~~ (done, see ITEM_18.md)

**Problem.** Each row has 7 action columns of icons with no labels
(Edit, Generate, Preview, Release, Collect, Generate feedback, Release feedback). Nothing
says which step is next or why an action isn't available.

**Implementation.**
- Extend `NbGraderAPI.get_assignment` ([apps/api.py](nbgrader/apps/api.py)) with:
  - `generated` (release folder exists, already worked out as `release_path`);
  - `num_collected`;
  - `num_autograded`;
  - `num_needs_manual_grade` (from `Grade.needs_manual_grade`);
  - `feedback_generated` and `feedback_released` (check the feedback folders as
    `release_feedback` does).
- Give the assignment a computed `stage`: `draft → generated → released → collected →
  autograded → graded → feedback`.
- In `manage_assignments.js`:
  - replace the icon columns with a progress indicator column and one main "Next: …"
    button for the current stage;
  - move the other actions into a "⋯" dropdown with text labels;
  - give unavailable actions a disabled state with a tooltip explaining why.
- Update `nbgrader/tests/ui-tests` for the new controls.

### ~~19. "Add notebook" from the assignment row~~ (done, see ITEM_19.md)

**Implementation.**
- New endpoint `POST /formgrader/api/assignment/<id>/notebook` with `{name, template}`. It
  creates `source/<id>/<name>.ipynb` from a template, which can be blank or a starter
  notebook with one example of each question type from item 13. The template location is a
  new setting, `FormgradeExtension.notebook_template`.
- Button in the row's dropdown. After creating the notebook, open it in JupyterLab (the
  formgrader already links to the source folder in the same way).

### ~~20. Summary after Generate~~ (done, see ITEM_20.md)

**Implementation.**
- After a successful `/assign`, have the handler also return a summary from the gradebook:
  for each notebook, the number of grade cells, task cells, autograded points, manual
  points and hidden-test cells, plus the total. The `Notebook`/`Assignment`
  `max_code_score`, `max_written_score` and `max_task_score` properties already exist in
  `nbgrader/api.py`. The hidden-test count needs a counter added to `ClearHiddenTests`,
  stored in resources.
- In `createLogModal`, show the summary table above the collapsible log.

### ~~21. Time-zone picker and due-date confirmation~~ (done, see ITEM_21.md)

**Implementation.**
- Replace the free-text "Timezone as UTC offset" box (in both the create and edit dialogs)
  with a `<select>` of IANA time-zone names from `Intl.supportedValuesOf('timeZone')`,
  defaulting to the server's `default_timezone`.
- Send the IANA name to the server. Check `utils.parse_utc` accepts it, and extend it with
  `dateutil.tz.gettz` if not.
- Show a live confirmation under the inputs: "Due Mon 8 Dec 2026, 23:59 CET (in 7 days)".
- Server: reject time zones it can't parse with 400 instead of storing them.

---

## Phase 6: New grading features

### ~~22. Better late-penalty options~~ (done, see ITEM_22.md)

**Implementation.**
- Extend `LateSubmissionPlugin` ([plugins/latesubmission.py](nbgrader/plugins/latesubmission.py)):
  - `penalty_method` gains `'percent_per_day'` and `'percent_per_hour'`;
  - new settings `penalty_percent`, `grace_period` (seconds), `max_penalty_percent` and
    `penalty_base = Enum(['score', 'max_score'])`.
- Pass `max_score` to the plugin. Keep the method signature compatible by adding it as an
  optional keyword:
  ```python
  late_submission_penalty(self, student_id, score, total_seconds_late, max_score=None)
  ```
  `update_late_penalty` (item 5) checks whether the plugin accepts it, using
  `inspect.signature`, so custom plugins keep working.
- Document the new options in `nbgrader/docs/source/plugins/late-plugin.rst`.

### ~~23. Show late penalties in the formgrader~~ (done, see ITEM_23.md)

**Problem.** `Student.score`, the gradebook pages and the submission lists show scores
before the penalty. Only the export and feedback include it.

**Implementation.**
- Add `late_submission_penalty` and `final_score` to the dictionaries built in
  `nbgrader/apps/api.py` (`get_submissions`, `get_notebook_submissions`,
  `get_student_submissions`) and in `Gradebook.submission_dicts`/`notebook_submission_dicts`.
- Show "raw − penalty = final" in `manage_submissions.js`,
  `gradebook_notebook_submissions.js` and `manage_students_assignments.js`, and a
  "late, −X" label on the grading page header.
- Depends on item 5, so the shown penalty is always up to date.

### ~~24. Built-in helper for partial credit inside one cell~~ (done, see ITEM_24.md)

**Implementation.**
- New module `nbgrader/grading.py`:
  - `partial_credit(points)` returns an object whose `_repr_mimebundle_` gives
    `application/vnd.nbgrader.score+json` plus readable `text/plain`.
  - A small context manager, `checks(total_points)`, where each `check(name, condition)`
    records pass or fail. On exit it prints a per-check report (which ends up in the
    student's feedback) and displays a `partial_credit` result.
- Handled by item 6's MIME-type path.
- Because student kernels may not have nbgrader installed, document the MIME type in
  `nbgrader/docs/source/user_guide/creating_and_grading_assignments.ipynb` so instructors
  can produce it directly, and keep the helper free of dependencies so it can be copied in.

### ~~25. Normalise whitespace when detecting unanswered solution cells~~ (done, see ITEM_25.md)

**Problem.** An unchanged solution cell gets 0 automatically by comparing checksums
([utils.py:137](nbgrader/utils.py#L137)), so adding one space sends it to manual grading.

**Implementation.**
- Do **not** change `compute_checksum`. `OverwriteCells`
  ([overwritecells.py:242](nbgrader/preprocessors/overwritecells.py#L242)) uses it to detect
  tampering with locked cells.
- Add `compute_answer_checksum(cell)`, which hashes the source after collapsing whitespace
  and removing blank lines.
- `ComputeChecksums` stores it as an optional `answer_checksum` field in the nbgrader
  metadata. Old notebooks without it fall back to the current behaviour.
- `determine_grade` and `SaveAutoGrades._add_comment` compare `answer_checksum` when it is
  present. Item 2's "answered" fallback should use the same comparison.
- This needs a metadata schema change: v3 has `"additionalProperties": false`
  ([v3.json:55](nbgrader/nbgraderformat/v3.json#L55)), so adding `answer_checksum` means a
  schema v4 with an upgrade step in `nbgrader/nbgraderformat/`, and bumping
  `NBGRADER_SCHEMA_VERSION` in
  [create_assignment_model.ts](src/create_assignment/create_assignment_model.ts).
  Alternatively, store it in the gradebook next to `SourceCell.checksum` and avoid the
  schema change.
