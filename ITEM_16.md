# Item 16: "Preview as student"

## What changed

- `nbgrader/preview.py`: `student_version(nb, parent)` runs the preprocessors of
  `generate_assignment` that do not need the gradebook, in the same order (`LockCells`,
  `ClearSolutions`, `ClearOutput`, `ClearHiddenTests`, `ClearMarkScheme`) on a notebook in memory,
  with the usual traitlets configuration (so a course's code stubs and delimiters apply).
  `preview_html(notebook, parent)` renders the result with nbconvert's `HTMLExporter`.
- New formgrader API endpoint `POST /formgrader/api/preview_student_version` (body
  `{"notebook": <notebook JSON>}`) answering `{"success": true, "html": ...}` or
  `{"success": false, "error": ...}`. Errors of the preprocessors (a missing `END SOLUTION`, a
  solution region in a non-solution cell, ...) are returned as the error message.
- `src/create_assignment/preview.ts`: the command `nbgrader:preview-student-version` ("Preview as
  Student", in the command palette and the cell context menu). It sends the current notebook,
  and opens the page in a split view next to it, or shows the error in a dialog.

## Maths

The page renders maths (`$...$`, `$$...$$`, `\(...\)`, `\[...\]`, AMS environments) with
**MathJax 3.2.2, bundled** as `nbgrader/server_extensions/formgrader/static/node_modules/mathjax/`
(`es5/tex-svg.js`, `LICENSE`, `package.json`; listed in the formgrader's `static/package.json`).
It is the SVG build, which needs no extra font files. `preview_html` inlines it, with its
configuration, into the page, so the preview works without network access (nbconvert's own
CDN references to MathJax 2 and require.js are removed) and does not depend on cookies or
authentication from inside the iframe. The iframe is `sandbox="allow-scripts"` without
`allow-same-origin`: the page can run its scripts but has no access to JupyterLab.
Cost: each preview response is about 2 MB. The only remaining external reference is
nbconvert's mermaid loader, which runs only for notebooks with mermaid diagrams.

## Deviations from the plan

- The preview is a **static HTML page** (nbconvert) in a sandboxed iframe, not a read-only
  notebook widget, and not a toolbar toggle. It is read-only by construction. It is a snapshot: it does not follow later
  edits; run the command again.
- `IncludeHeaderFooter` and `InstantiateTests` are not part of the preview (they read other
  files of the assignment).

## Tests

`nbgrader/tests/utils/test_preview.py` (5 tests, pass): solutions replaced, hidden tests removed,
cells locked, an unclosed solution region raises, the HTML does not contain the solution, MathJax is inlined after its configuration, no script or stylesheet is loaded from the network, and the bundled file exists. The rendering was checked in headless Chromium: a sandboxed iframe (`allow-scripts`) with the generated page shows both an inline and a display formula as SVG without errors.
`tsc --noEmit` is clean. **Not tried**: the endpoint over HTTP and the command in JupyterLab.
