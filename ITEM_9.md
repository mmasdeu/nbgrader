# Item 9: Validate assignment names and reject duplicates

## What was wrong

- "Add New Assignment" only rejected names containing `+`.
- It saved with a PUT, which updates an existing assignment: creating `ps1` a second time
  silently replaced the due date of the real `ps1` and added a second row to the table.
- A blank name closed the dialog without a message.
- Names with spaces or characters unsafe in URLs/directories were accepted.

## What changed

- `utils.is_valid_assignment_name`: letters, digits, `-` and `_` only.
- Server: new `POST /formgrader/api/assignment/<name>` that only creates: `400` for an
  invalid name, `409` if the assignment already exists. `PUT` still updates (and creates, for
  existing API users). Both share `_save_assignment`.
- Client (`manage_assignments.js`): the dialog trims the name and checks for empty, invalid
  and duplicate names, showing the message in the dialog's error box instead of closing it.
  It creates with `type: "POST"`, adds the row only after the server accepts, and shows the
  server's message otherwise. The new model is also added to the collection, so the duplicate
  check sees assignments created in the same session.

## Deviation from the plan

The plan also wanted the name rule applied on the `generate_assignment` command line. That was
**not** done: existing courses may have assignments such as `Assignment 1` or `hw1.2`, which
the rule would lock out. The rule applies to creating assignments in the formgrader only.

## Tests

- `test_utils.py::test_is_valid_assignment_name`.
- `formgrader.spec.ts`: the "no name" step now expects the error (and Cancel), plus a new step
  for an invalid and a duplicate name. These Playwright tests were **not run** (they need a
  running formgrader), and neither were the POST handler or the JS, which were only
  syntax-checked.
