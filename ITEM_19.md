# Item 19: "Add notebook" from the assignment row

## What was wrong

A new assignment is an empty folder: the instructor had to open the folder in JupyterLab and
create notebooks by hand, with no hint of what an nbgrader notebook looks like.

## What changed

- `nbgrader/starter.py`: `blank_notebook()` and `starter_notebook()`. The starter has an ordinary
  intro cell, an autograded question (a solution cell with a solution region, and a tests cell with
  a hidden test, 2 points), a written question (1 point, manual) and a task (3 points), with valid
  schema v3 metadata and readable ids.
- New endpoint `POST /formgrader/api/assignment/<id>/notebook` with `{name, template}`; template is
  `blank`, `starter` (default) or `custom`. It creates `source/<id>/<name>.ipynb` (`400` for an
  invalid name or unknown template, `404` if the assignment has no source folder, `409` if the file
  exists) and returns its path.
- New option `FormgradeExtension.notebook_template`: a notebook file used by the `custom` template.
- Manage Assignments: a "+ notebook" button in the Next Step column (for drafts and generated,
  not yet released, assignments) opens a dialog (name field, example/empty selector; server errors such as "already exists" are shown inside it), creates the
  notebook, and shows a dialog with a link that opens it.

## Deviations from the plan

- The button is in the Next Step column, not in a dropdown (see item 18). The `custom` template is only available
  through the API (the page offers example or empty).

## Tests

`nbgrader/tests/apps/test_starter.py` (3 tests, pass): the template list, the starter metadata
validates, and the starter goes through `generate_assignment` (solution and hidden tests removed)
and `autograde` (a correct solution earns the 2 test points). **Not tried**: the endpoint over
HTTP and the page.

## Bug fixed afterwards

The first version used `window.prompt` and `window.confirm`. The formgrader runs in an iframe of
JupyterLab whose `sandbox` has no `allow-modals`, so the browser ignored both calls and clicking
"+ notebook" did nothing. It is now a Bootstrap dialog. Checked in headless Chromium with the
server stubbed: the dialog opens, an empty name and a server error (409) are shown inside it and
the dialog stays open, Enter submits, and success opens the "Notebook created" dialog; the
request body is `{"name", "template"}`. Not checked: the same page inside JupyterLab.
