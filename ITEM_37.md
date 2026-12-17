# Item 37: Exams handed in on paper: a Submit button that locks the notebook and gives its hash

Requested: in exams the network is cut once students have the notebook; at the end each student computes the hash of
the notebook and writes it on the paper they hand in, and uploads the file to Moodle when the network is back. A Submit
button in the notebook should lock it (no more changes) and give the MD5 (or SHA, configurable) to copy on paper.
Explore alternatives to having nbgrader installed.

## How it works

The lock is the **file permission**: the file is made read-only (no write bit for anybody). jupyter_server writes a
notebook by opening the file itself (also with atomic writing), so a save fails with 403, and JupyterLab, which reads
`writable` from the server, disables saving and autosave and shows "notebook is read-only". The lock survives closing
the notebook, reloading the page and restarting the server; it does not depend on the frontend. Locking first and
hashing afterwards means that nothing can change the file in between. (Running as root defeats it: root can write
read-only files.)

- **`nbgrader/exam_submit.py`**: hash (md5, sha1, sha256), lock, unlock, status, the hashes of the submissions, and the
  cell for students without nbgrader, in Catalan, Spanish and English.
- **Preprocessor `ExamSubmit`** (last in `generate_assignment`): for the assignments in `ExamSubmit.assignments` (or
  all with `all_assignments`) writes the notebook metadata `nbgrader_submit = {algorithm, language}` and adds two
  ordinary cells at the end (`add_cell`): instructions, and the plain Python cell (input hidden, not editable, not
  deletable). Generating again does not add them twice.
- **Student server extension** (in `validate_assignment`, enabled with nbgrader): `POST /nbgrader/exam_submit`
  `{path, action: status | submit | unlock}`. The path goes through the contents manager (nothing outside the root); the
  hash function is the one written in the notebook, and a notebook without `nbgrader_submit` is refused.
- **JupyterLab** (`src/exam_submit`): on notebooks with `nbgrader_submit`, a button at the start of the toolbar (at the
  end it ended up in the "..." menu once JupyterLab added its read-only label). Submit: confirmation → save → lock and
  hash on the server → reload the file (JupyterLab learns it is read-only) → the code, large, in lines of four groups of
  four characters, with the file name and the time it was saved. Then the cells are read-only, the multiple choice
  options are disabled, the notebook has a green edge, and the button (*Submitted ✓*) shows the code again or unlocks
  the notebook after a warning. In the language of the course.
- **Formgrader**: an **Exam** box in the dialog of an assignment (it writes `ExamSubmit.assignments` in the block of
  options of `nbgrader_config.py`; lists of plain values can now be written there), an *exam* label in the list, and
  on the submissions page **Check the paper codes**: the code of every submitted notebook with the names, a box where a
  code typed from a paper (spaces and case do not matter, a prefix is enough) finds its submission, and a CSV.
- `moodle_init` writes `c.ExamSubmit.language` (the language of the course) and a commented `algorithm`.
- **Autograde** never runs the cells of `nbgrader_submit` (the `Execute` preprocessor skips them and clears their
  output): they are for the student's session; run by nbgrader they would fail, or lock a file of the instructor if
  nbgrader were run from a notebook.

## Alternatives to installing nbgrader (explored)

- **A plain Python cell** (done): Jupyter gives each kernel the path of its notebook (`JPY_SESSION_NAME`, jupyter_server
  2; VS Code has `__vsc_ipynb_file__`), so the kernel can lock the file and hash it, with nothing installed, in Python
  and in SageMath (checked with the Sage preparser and in a real kernel). It cannot save the notebook (a kernel cannot ask
  JupyterLab to), so it hashes what was last **saved**: it prints the time of that save, and defines an unlock function
  for a student who forgot to save. It asks for confirmation (`input`), so Run All (which the UAB header asks for) does
  not lock by accident. After it, JupyterLab may complain that it cannot save: the message says that is expected.
- **Only the JupyterLab extension, without the Python package**: the hash could be computed in the browser (from
  `/files/`), but the lock needs the server (a read-only flag in the frontend alone is lost on reload and does not stop
  other programs); and a separate package to install is no simpler for students than `pip install` of this one.
- **Hashing a normalized notebook** (the sources only, so that saving outputs later does not change the code): robust
  but the code could only be checked with nbgrader, not with `md5sum`; the file hash plus the lock was preferred.

## Also fixed

The "+ notebook" dialog (item 36) read the kernels with a fresh `KernelSpecManager`, not the server's: with
nb_conda_kernels (the kernels are `conda-env-...`) it offered `python3`, which the server does not have, and JupyterLab
then opened the notebook with another kernel (Julia, here). It now uses the server's kernel spec manager.

## Tested

- `tests/utils/test_exam_submit.py`: hashes, lock (writing fails) and unlock, settings, status, the list of hashes, the
  configuration helpers, the preprocessor, and the plain Python cell run as a kernel would (answering no, then yes, and
  unlocking; in the three languages; a missing file). `tests/apps/test_exam_submit_app.py`: generate (only the exams get
  the metadata and the cells), autograde a submission (the cell is not run), the hashes, the API flag.
  `test_distribution.py` for lists in the config block; `test_starter.py` for the kernels of the dialog.
- The plain Python cell with the SageMath preparser (system Sage 10.9).
- In JupyterLab 4.2 with a headless browser: the Exam box (config block, label), Generate, the student notebook with
  *Entrega*; an unsaved edit, Submit: the code shown equals the MD5 of the file, the file is 444 and contains the edit;
  typing and choosing an option do nothing and the file does not change; after a reload *Entregat ✓* shows the same code;
  unlock gives 644 back; on the submissions page the code typed in capitals with spaces matches, a wrong one does not.
  The plain Python cell in a real kernel: the prompt, the answer, the code equal to the MD5 of the file, the file 444.
- Console errors `removeChild` after Submit come from JupyterLab's own *Reload Notebook from Disk* (they also appear
  on a plain notebook with the nbgrader extension disabled).

## Not done

- Notebook 7 and VS Code were not tried (VS Code: only the cell, through `__vsc_ipynb_file__`).
- The galata UI tests were not run.
