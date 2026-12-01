# Item 15: Explain the cell types

## What changed

- `badge.ts`: `TYPE_HELP`, a one-line explanation of each cell type (what students see, whether
  it is locked, whether it earns points, what grades it).
- Sidebar type selector (`create_assignment_extension.ts`):
  - every option has the explanation as its tooltip, and the explanation of the selected type is
    shown under the dropdown and updates on change;
  - for markdown cells, "Autograded answer" and "Autograded tests" are now shown but disabled,
    with "(code cells only)", instead of being removed. The labels of the usable options are
    unchanged (existing UI tests select them by text);
  - the lock indicator is now a `<span role="img" aria-label="Locked: student changes will be
    overwritten">` containing the icon, instead of an `<li>` inside an `<a>` that did nothing. It
    keeps the `nbgrader-LockButton` class.
- The visible "locked" label in the badge was already done in item 12 (the 🔒 mark).
- `style/create_assignment.css`: style for the help line.

## Tests

One spec checking every type has a label and an explanation (pure specs run, all pass).
`tsc --noEmit` is clean. **Not tried in JupyterLab**: the layout of the help line and the
disabled options, and the existing `create_assignment.spec.ts` tests, which were not run.
