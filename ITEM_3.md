# Item 3: Tell graders and students about pasted copies

## What was wrong

A pasted copy of a graded cell only produced a line in the autograde log. Graders saw
nothing in the formgrader, and the student's Validate button failed with a generic
"Notebook failed to validate" error (`CheckCellMetadata` rejects duplicate IDs).

## What changed

**Graders**
- `DeduplicateIds` marks the cell it keeps with
  `cell.metadata["nbgrader_duplicates"] = {"copies": n, "ambiguous": bool}`. `ambiguous` is
  true when several copies of an answer cell had been edited and the choice was a guess.
  The copies it demotes get a first line saying `nbgrader: copy of cell '<id>' (this copy is
  not graded)` (a comment in code cells, italics in Markdown), so graders and students see
  which cell counted.
- `SaveAutoGrades` reads the marker and always removes it from the notebook. For **answer
  (solution) cells** it adds an automatic comment, sets `needs_manual_grade` on the grade (if
  the cell has one) and flags the submitted notebook, so it shows up in the formgrader.
- Deviation from the plan: copies of test or read-only cells are *not* flagged. Their content
  is restored from the gradebook anyway, so a copy is harmless, and flagging every student
  who pasted a test cell next to their work would only add noise.

**Students**
- `Validator.validate` looks for repeated IDs before running anything and returns them under
  a new `duplicated` key (ID, a copy's source, number of copies). `validate_and_print` shows
  a warning (new `Validator.duplicated_warning` option) and one block per cell.
- `src/common/validate.ts` shows the same thing in the JupyterLab Validate dialog.
- New helper `utils.find_duplicate_cells`, shared by the preprocessor and the validator.

## Tests

- `test_deduplicateids.py`: marker, copy labels, ambiguous flag, no marker without duplicates.
- `test_saveautogrades.py`: answer-cell copy is flagged and the marker is removed; test-cell
  copy is not flagged.
- `test_nbgrader_validate.py::test_validate_duplicated_cells`.

## Not verified / not done

- The `.ts` change was not compiled or tried in JupyterLab: there is no Node toolchain in
  this environment. It follows the existing branches of the dialog; please build with
  `jlpm build` and check it by hand.
- If an instructor turns on nbconvert's `ClearMetadataPreprocessor` in the autograde list,
  it could remove the marker. It is disabled by default, and nothing was changed for it.
