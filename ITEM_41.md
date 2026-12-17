# Item 41: The Assignment List without the exchange (Moodle, or by hand)

Requested: make the Assignment List (Nbgrader → Assignment List) work with Moodle; it only knew the nbgrader exchange.

## Before

The list asks the exchange for the courses of the student and their assignments (released, fetched, submitted). In a
course on Moodle there is no exchange: it said "No courses found" above three empty panels. On a machine whose exchange
has courses of other years, it showed those.

## What was done

- **The assignments of the folder** (`nbgrader/local_assignments.py`, `GET /assignments/local` in the assignment_list
  server extension): the notebooks under the folder of Jupyter that nbgrader generated (some cell has nbgrader metadata
  with a checksum; the instructor's sources have none), up to 4 folders deep, without hidden folders or environments,
  and without the folders of an instructor's course (`source/`, `release/`, `submitted/`, ...) when the folder is a
  course. For each: path, folder, last save, whether it is an exam, and, if it was submitted (locked), its code.
- **The list** (`src/assignment_list/local.ts`): the assignments grouped by folder, each with *Open* (its name),
  *Validate* (as for the exchange) and *Download* (the file, to upload to Moodle: useful on JupyterHub, where it is on
  the server); an *exam* label, and *Submitted ✓ <code>* for a submitted exam. An explanation above says what to do,
  and what to do when nothing is found.
- **Which view**: the folder's view when the configuration of the folder says Moodle or by hand
  (`FormgradeExtension.distribution`), or when the exchange has no courses (or cannot be read); otherwise the exchange,
  as before. A link at the bottom switches to the other view.

## Tested

- `tests/utils/test_local_assignments.py`: what is an assignment, hidden and deep folders, an unreadable file, an
  instructor's sources, the folders of a course, and the code of a submitted exam.
- In JupyterLab with a headless browser, in a student's folder with an exam, an assignment in a subfolder, a plain
  notebook and a hidden copy: with no configuration and an exchange that has courses the exchange was shown with the
  link; the folder's view listed the two assignments by folder (not the plain notebook nor the hidden copy); *Validate*
  showed its results, *Download* downloaded `tasca1.ipynb`, the name opened the notebook; after submitting the exam it
  showed *Submitted ✓ 9f07cb*. With `distribution = 'moodle'` in the folder's configuration the folder's view came first.
