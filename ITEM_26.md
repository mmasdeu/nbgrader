# Item 26: A distinct colour scheme

Requested after the plan was done: make an overall colour change so that all users notice
that this is not the original nbgrader.

## What changed

The accent is **purple** (`#7b1fa2`, dark `#4a148c`, light `#f3e5f5`), instead of Jupyter's
orange and blue.

- Formgrader (`static/css/branding.css`, linked from `base.tpl`, the grading page
  `formgrade/index.html.j2` and `formgrade_404.tpl`): an 8 px purple bar at the top of every
  page, purple headings, links, active menu entry, primary buttons, navbar, table header rule
  and hover, modal headers, progress bars. The orange Jupyter logo of the header is
  recoloured purple (gradient stops in `base.tpl`).
- JupyterLab (`style/branding.css`, imported last by `style/index.css`): a purple top border on
  the nbgrader panels (assignment list, course list, create assignment), purple links and
  primary buttons in them, the sidebar header rule and the left edge of its cells, the
  "Autograded answer" badge and the badge popup. A lighter purple is used with dark themes.
  The colours of the other cell types (green tests, amber manual, red errors) are unchanged
  because they carry meaning.

The palette is defined once per package (`:root` variables), so changing it is a three-value
edit in each of the two files.

## Not done

JupyterLab's own colours, the notebook toolbar and the launcher are left alone: they are not
nbgrader's, and the Jupyter logo outside the formgrader is not touched.

## Tests

Nothing automated (it is CSS). The formgrader's Manage Assignments page was rendered in
headless Chromium (the template with its static files) and shows the purple bar, headings,
menu, links and logo. **Not seen**: the grading page, the other formgrader pages, and every
JupyterLab part. The existing Playwright UI tests do not depend on these colours.
