# nbgrader (fork): write assignments in the notebook, one cell per question, Moodle support

> **This is a fork of [jupyter/nbgrader](https://github.com/jupyter/nbgrader)**, based on version 0.9.6.
> It is not an official release of that project. This file is self-contained: it tells you how to install this
> version and how to use it from the start, without reading the original documentation. For the parts of nbgrader that
> this fork does not change (setting up an exchange on a shared server or JupyterHub, the gradebook in depth, every
> configuration option), the [original documentation](https://nbgrader.readthedocs.io/en/stable/) still applies.
> **If you know the original nbgrader, go straight to [Differences from the original](#differences-from-the-original).**
>
> **Website:** <https://mmasdeu.github.io/nbgrader/> (an illustrated overview of this page).

nbgrader is a system for assigning and grading Jupyter notebooks. The instructor writes an assignment as a notebook with
solutions and tests; nbgrader produces the version for the students, collects their submissions, grades what can be graded
automatically, and gives the instructor a web page (the *formgrader*) for the rest.

This fork changes how assignments are **written** and **graded**, and adds support for **Moodle** (built for the
Campus Virtual of the Universitat Autònoma de Barcelona, UAB):

- the "Create Assignment" sidebar is gone: you edit the nbgrader settings of a cell **in the cell itself**;
- a question and its tests can be **one cell**, and there are **multiple choice questions** (with negative marks for wrong
  answers);
- copy-pasted cells no longer break autograding;
- the formgrader **guides you through the steps** of an assignment, and lets you choose how the files reach the students
  (Moodle, the nbgrader exchange, or by hand) from its first page.

**Contents:**
[Installation](#installation) ·
[Quick start](#quick-start) ·
[Writing assignments](#writing-assignments) ·
[Grading](#grading) ·
[Moodle](#moodle) ·
[Exams handed in on paper](#exams-handed-in-on-paper) ·
[Differences from the original](#differences-from-the-original) ·
[Configuration](#configuration) ·
[Status and limits](#status-and-limits) ·
[Development](#development)

![Writing an assignment in the notebook](nbgrader/docs/source/user_guide/images/fork_authoring.png "Writing an assignment in the notebook")

---

## Installation

**You need:** Python 3.11 or later, and [Node.js](https://nodejs.org/) (only while installing: the JupyterLab extension is
compiled). JupyterLab (4.2 or later) and Notebook 7 are installed for you. If you use SageMath notebooks, the Sage
kernel must be available to Jupyter.

> **SageMath installed outside the environment** (for example by the system, in `/usr/share/jupyter/kernels/sagemath`):
> its kernel starts with the command `python`, which Jupyter replaces by the Python of the environment, which has no
> Sage, so the kernel dies at once (and autograding with it fails). Give the environment its own copy of the kernel
> with the full path of Sage's Python, which wins over the system one in that environment only:
>
> ```
> K=$CONDA_PREFIX/share/jupyter/kernels/sagemath
> mkdir -p $K && cp /usr/share/jupyter/kernels/sagemath/* $K/
> sed -i 's|"python"|"/usr/bin/python"|' $K/kernel.json    # the Python that has Sage: check with  /usr/bin/python -c "import sage"
> ```

Use a **new environment**: this fork replaces the original nbgrader if both are installed in the same one.

```
# an environment with Python and Node.js, for example with conda/mamba
mamba create -n nbgrader -c conda-forge python nodejs -y
mamba activate nbgrader

git clone https://github.com/mmasdeu/nbgrader
cd nbgrader
pip install .
```

`pip install .` compiles the extensions and enables them (it takes a few minutes the first time). Check it:

```
nbgrader --version                    # nbgrader version 0.9.6
jupyter labextension list             # @jupyter/nbgrader ... enabled OK
jupyter server extension list         # nbgrader, and nbgrader.server_extensions.formgrader ... enabled
```

**Students** need this version too, in the environment where they work, if they should see the clickable options of
multiple choice questions and the protection against pasted cells. Without it nothing breaks: a student with a vanilla
Python or Sage sees the question as a rendered Markdown cell, and the options in a code cell where they set
`answer = "B"` (see [Multiple choice questions in detail](#multiple-choice-questions-in-detail)); nbgrader does not have to
be installed to take the exam.

**Existing courses work as they are.** A gradebook (`gradebook.db`) from the original nbgrader is upgraded the first time
this version opens it, after copying it to `gradebook.db.bak-<old revision>-<date>` next to it (a database that is not
SQLite is left alone with a warning: back it up and run `nbgrader db upgrade`). Notebooks and submissions with metadata
of an older version of the format are used as they are; `nbgrader update` is no longer needed (see
[Compatibility](#compatibility)). After the upgrade, do not expect the original nbgrader to open that gradebook again:
use the copy for that.

For development (editable install, tests) see [Development](#development).

---

## Quick start

A *course* is a folder. nbgrader reads its configuration (`nbgrader_config.py`) from the folder where you start
JupyterLab, and keeps there the sources, the generated assignments, the submissions and the gradebook.

### 1. Open the course

```
mkdir AlgebraLineal && cd AlgebraLineal
jupyter lab
```

In JupyterLab, the **Nbgrader** menu depends on the folder: in a course folder (it has a gradebook, or
`nbgrader_config.py` and `source/`) it offers **Formgrader** and *Create assignment* first, and the students' list
after them; anywhere else it offers the students' **Assignments**, and **Formgrader (for Instructors)…** to start a
course. The formgrader shows one course, named at the top left with **Switch course**: the courses found in the folder
of Jupyter and its folders, the ones opened recently, or any folder (one that is not a course yet opens with the
Getting started guide). This replaces *Course List* and *Formgrader (local)*, which are still in the command palette.

**Nbgrader → Formgrader** opens the formgrader. Its first
page has a **Getting started** guide with the seven steps of an assignment (choose how students get it, create, write and
generate, hand out, collect, grade, give back): the steps done are ticked, the next one is highlighted, and a button does
the next step of the assignment that is furthest behind. *Hide guide* folds it away. Steps that happen outside nbgrader
are recorded when you do them from the formgrader (in `.nbgrader_progress.json` in the course): **Download for Moodle**
hands the assignment out, downloading the export gives the grades back, and *By hand* has a **Mark as handed out**
button. **Course settings** (below the guide) lists every setting of `nbgrader_config.py`, with its value, its default and
what it does.

The first step is to choose **how students get their assignments**. Three cards, one click each:

- **Moodle** (Campus Virtual): you upload and download the files of Moodle yourself, from the formgrader. It asks for
  the name of the course and a language (Catalan, Spanish or English). For a new course it writes the configuration, the
  header that every notebook gets (name, last name and NIU of the student), what students get instead of the solutions,
  and a guide (the same as `nbgrader moodle_init`). For a course that has a configuration already, it can add the header
  and the guide (and the options the configuration does not set yet), without replacing anything; until the notebooks
  have a header, the guide says so. See [Moodle](#moodle).
- **The nbgrader exchange** (JupyterHub or one shared server): it asks for a course id and the exchange folder, and can
  create the folder. The card says if the exchange works; if it stops working, the guide says why.
- **By hand**: nothing to set up.

The choice is written in `nbgrader_config.py` (`c.FormgradeExtension.distribution`) and can be changed at any time with
*Change*. Until you choose, the formgrader guesses from the configuration (Moodle if `FormgradeExtension.moodle` is set, the
exchange if it works or `Exchange.root` is set), and shows no warnings. The buttons and columns of the methods not chosen
are hidden.

### 2. Create an assignment

In the formgrader, **+ Add new assignment…** (no spaces in the name; the pencil sets the due date, with a time-zone picker).
Click the **+ notebook** button of the row to add a notebook from a template, and choose its kernel (Python 3 or
SageMath; SageMath is preselected when it is installed). The templates in Catalan:

| Template | What it has |
|---|---|
| *Un exemple de cada tipus de pregunta* | one cell of each type, with solutions and hidden tests: read-only code, an autograded question (one cell), one with partial credit, an answer with two tests cells, a multiple choice question, a written answer, code graded by hand and a task (10 points) |
| *Qüestionari tipus test* | ten multiple choice questions of 1 point, with the default penalty for wrong answers |
| *Tot corregit a mà* | two written answers, code graded by hand and a task (10 points) |
| *En blanc* | a title cell |
| *Examen de SageMath* | a complete exam of five problems (SageMath only) |

and in English an example, an exam (SageMath) and an empty notebook. The code of the templates works in Python and in
SageMath, and none of it needs nbgrader in the students' kernel. A template of your own can be set with
`c.FormgradeExtension.notebook_template`.

Open the notebook (click the name of the assignment, then the notebook).

### 3. Mark the cells

Press **Create assignment** in the notebook toolbar. Every cell gets a **badge**; click it to choose the type, the ID and
the points of the cell ([the types](#question-types)). Cells that are worth points show them in large type in the left
margin, the toolbar shows the total and the problems found, and the cells are tinted by type. A question in one cell looks
like this:

```python
def double(x):
    ### BEGIN SOLUTION
    return 2 * x
    ### END SOLUTION

### AUTOGRADER TESTS
assert double(2) == 4
### BEGIN HIDDEN TESTS
assert double(-1) == -2
### END HIDDEN TESTS
```

The **Student view** button shows the notebook as the students will get it.

### 4. Generate and distribute

In the formgrader, **Generate** creates the student version in `release/<assignment>/` and shows a summary (cells, points,
hidden tests). Then give it to the students, as chosen in the guide:

- **Moodle:** the button **Moodle: download** gives the notebook to upload to the Campus Virtual.
- **The nbgrader exchange** (a shared folder, `c.Exchange.root`, by default `/usr/local/share/nbgrader/exchange`, which must
  exist and be writable by everybody; the guide can create it): **Release**; students use the *Assignment List* of
  JupyterLab to fetch, validate and submit. See the original documentation for the exchange on a shared server.
- **By hand:** hand out the files of `release/<assignment>/`; put the submissions in
  `submitted/<student id>/<assignment>/`.

Without the exchange (Moodle, or by hand), the students' **Nbgrader → Assignments** lists the assignments in their
folder and its subfolders: the notebooks generated by nbgrader, for example downloaded from Moodle, grouped by folder.
Each one can be opened, validated and downloaded (the file to upload to Moodle, useful on JupyterHub); a submitted exam
shows its code. The list shows the exchange instead when the folder's configuration does not say Moodle or by hand and
the exchange has courses; a link at the bottom switches between the two.

### 5. Collect, grade, give back

1. **Collect** the submissions: **Collect** (exchange), **Moodle: import** (the zip and the worksheet that Moodle
   gives), or by hand as above.
2. The *Next Step* of the row opens the list of submissions: **Autograde all** grades all of them (one after the other, with
   the progress). Students are added to the gradebook in *Manage Students*; the Moodle import adds them itself.
3. Grade by hand what needs it (written answers and tasks), in the formgrader: the score of a late submission is shown
   with its penalty.
4. **Generate feedback**, and give it back: **Release feedback** (exchange), **Moodle: export** (it also generates the
   feedback), or `nbgrader export` for a CSV of the grades.

---

## Writing assignments

### Question types

Choose the type in the popup of the badge, or with the palette commands *Set Cell Type: …*.

| Type | What it is |
|---|---|
| **Autograded question** | The answer **and its tests in one cell**: a code cell with the answer first (with its solution region), then a line `### AUTOGRADER TESTS`, then the tests. For the students `generate_assignment` splits it into two cells: an autograded answer and the locked tests (ID `<id>-tests`, so that ID must be free). |
| **Multiple choice question** (Python and Sage) | A single cell with a Markdown question (rendered, editable in place), the options and the tests. Students click an option; the instructor clicks the correct one. A wrong answer can **cost points** (see [Grading](#grading)). |
| **Manually graded answer** | The students edit the cell and you give it points by hand. For a Markdown cell the question and the answer can be **one cell**: the answer goes between `<!-- BEGIN SOLUTION -->` and `<!-- END SOLUTION -->` (invisible when rendered), and the students get the question and "YOUR ANSWER HERE". |
| **Manually graded task** | A locked Markdown cell that describes a task for which the students use cells of their own. In the popup it is the *Manually graded answer* with "Students answer: in cells of their own". |
| Autograded answer / Autograded tests | The two halves as separate cells, when you need an answer with several tests cells, each with its own points. |
| Read-only | Students see it, and changes are discarded. |

### Markers

| Marker | Where | Effect |
|---|---|---|
| `### BEGIN SOLUTION` … `### END SOLUTION` | answer cells | replaced by a stub (`# YOUR CODE HERE` and `raise NotImplementedError()`; `YOUR ANSWER HERE` in text) |
| `### BEGIN HIDDEN TESTS` … `### END HIDDEN TESTS` | tests cells | removed from the student version, run when grading |
| `### AUTOGRADER TESTS` | question cells | separates the answer from the tests |

The comment prefix follows the language (`###`, `//` for JavaScript-like languages, `%` for MATLAB/Octave); only the words
matter. **Mark Solution Region** and **Mark Hidden Tests** (palette and cell menu) wrap the selected lines.
**Add Autograded / Written / Multiple Choice Question** and **Add Task** insert a whole question.

### While you write

- IDs are readable (`loops-tests`, from the heading above the cell and its type); a pasted cell that would repeat an ID
  gets a new one.
- Problems are marked in red and listed in the toolbar: repeated or invalid IDs, missing points, regions that do not close,
  a question without tests, ... A dialog lists all the errors when the notebook is saved.
- Old notebook metadata (an old schema version) can be updated with one click.

### Multiple choice questions in detail

The cell holds the question (Markdown, in comments), the options, the answer and the tests; nothing is stored in the
metadata. **For the students** `generate_assignment` produces three cells: the question as a locked **Markdown cell** of
its own (ID `<id>-question`, so that ID must be free; rendered, with maths, in any Jupyter), the answer cell with the
options, and the tests. With this fork's extension the answer cell is drawn as clickable options; without it, it is a code
cell with the options in comments, in which the student replaces the stub with `answer = "B"`. Switch the question cell
off with `c.SplitCells.choice_question_cell = False`. The correct answer and the penalty are in the solution region and the hidden tests, so they never reach the
students. In the popup you set the options (2 to 10, one per line), the correct one, the points and
**what a wrong answer costs**, as a fraction of the points: by default `1/(n-1)` for `n` options, so that guessing is worth
nothing on average (0 for no penalty). No answer, or an answer that is not an option, gets 0.

The first line of the cell and the message of its check are in English, Catalan or Spanish: a new question is written in
the language of the questions already in the notebook (so in Catalan in the Catalan templates), and a question keeps its
language when it is edited.

![A multiple choice question, as the instructor writes it and as the student sees it](nbgrader/docs/source/user_guide/images/fork_multiple_choice.png "A multiple choice question, as the instructor writes it (left) and as the student sees it (right)")

---

## Grading

- **Autograded cells.** A tests cell gets its points if it runs without error. It can give **partial credit**: end the
  cell with a number, or use the helpers (they need only the standard library, so they work in any student kernel):

  ```python
  from nbgrader.grading import checks

  with checks(4) as c:                      # the cell is worth 4 points
      c.check("f(0) is 0", f(0) == 0)
      c.check("f(1) is 2", f(1) == 2)
      c.check("f(-1) is -2", f(-1) == -2, weight=2)
  ```

  This prints which checks passed and gives the corresponding fraction of the points. A score can also be given with the
  MIME type `application/vnd.nbgrader.score+json`, as `{"score": 1.5}` or `{"fraction": 0.5}` (a fraction of the points).
- **Negative scores.** A score given in that way can be negative, down to minus the points of the cell: that is how a wrong
  answer costs points. A negative number that a cell only displays is still an unusable output.
- **Unusable output** (not a number, ...) is handled as set by `unparseable_output`: `full` (the default), `manual` (the
  cell is left for you to grade) or `zero`. A score above the maximum is capped. `True` is full credit and `False` none.
- **Errors and stderr.** An error gives 0. Output on stderr also counts as a failure unless `fail_on_stderr` is `False`.
  stdout and stderr are limited separately, so a flood on stdout cannot hide a failure.
- **No response.** A solution cell that the student left as received, or changed only in whitespace, is "No response".
- **Late submissions.** Set the due date of the assignment, and the method in `nbgrader_config.py`:

  ```python
  c.LateSubmissionPlugin.penalty_method = 'percent_per_day'   # none, zero, percent_per_day, percent_per_hour
  c.LateSubmissionPlugin.penalty_percent = 10                  # per day (or hour); any part of a period counts
  c.LateSubmissionPlugin.max_penalty_percent = 100
  c.LateSubmissionPlugin.grace_period = 0                      # seconds
  c.LateSubmissionPlugin.penalty_base = 'score'                # or 'max_score'
  ```

  The penalty is recomputed from the **current** score, so manual grades are included, and the formgrader shows the penalty
  and the final score.
- **Manual scores** typed in the formgrader are checked by the server (between 0 and the maximum).
- **Pasted cells.** When students copy and paste cells, `autograde` grades the **original** cell (found by its cell `id`;
  if that is not possible, the one the student changed), turns the copies into ordinary cells with a note, and, for answer
  cells, adds a comment and flags the submission for **manual review**. `validate` warns the student, and in JupyterLab a
  pasted copy of a graded cell is turned into an ordinary cell at once.

![Formgrader](nbgrader/docs/source/user_guide/images/fork_formgrader.png "The formgrader: the Next Step column")

---

## Moodle

Moodle has no way of giving the submissions to another program, so the files are moved by hand: you download two files from
the assignment of Moodle and upload two files with the grades. nbgrader reads and writes those files, so that everything
else is done in the browser. (This replaces the scripts of
[moodle_nbgrader](https://github.com/mmasdeu/moodle_nbgrader).)

**Set up** (once per course): in the formgrader, the *Moodle* card of the Getting started guide (see
[Quick start](#quick-start)), or `nbgrader moodle_init FOLDER` (`--language=ca|es|en`; Catalan is the default). It writes
`nbgrader_config.py` (with `c.FormgradeExtension.moodle = True`), `source/header.ipynb`, `imports/` and a `README.md` with
these steps. On an existing course the guide only adds what is missing; `moodle_init` changes nothing unless given
`--force`, which replaces the configuration and the header (only those two files).

**For each assignment:**

1. Generate it; **Moodle: download** gives the student version, to upload to Moodle.
2. When the work is in, download from the assignment of Moodle the submissions (*Download all submissions*, **not in
   folders**) and the grading worksheet (*Download grading worksheet*). In the settings of the assignment, switch on
   *Offline grading worksheet* and *Feedback files*.
3. **Moodle: import**: choose the zip and the worksheet. You can read the time of each submission from the worksheet (so
   late penalties work) and give its time zone. Command line: `nbgrader moodle_collect ASSIGNMENT` with the files as
   `imports/ASSIGNMENT.zip` and `.csv` (`--zip`, `--csv`, `--timestamps=sheet`, `--timezone`).
4. *Autograde submissions* → **Autograde all**; grade by hand if needed.
5. **Moodle: export** (it generates the feedback first) and download `ASSIGNMENT.csv` and `ASSIGNMENT_feedback.zip`; upload
   them to Moodle as *Upload grading worksheet* and *Upload multiple feedback files in a zip*. Command line:
   `nbgrader moodle_export ASSIGNMENT` (`--decimal=,` for decimal commas).

**Details.** The student ID is the first 7 characters of the column *ID number* (the NIU). A notebook is collected under the
name of the assignment's notebook, whatever the student called the file; of several uploads, the most recent counts.
Everybody in the worksheet is added to the gradebook. The grade written is the score **after the late penalty** and never
below 0 (Moodle takes no negative grades; the log says when it happens). The columns of the worksheet are recognised in
Catalan, Spanish and English, and other names can be given (`MoodleCollector.column_names`, `MoodleExportPlugin.column_names`;
the error message lists the columns it found). The full guide is in
[nbgrader/docs/source/user_guide/moodle.rst](nbgrader/docs/source/user_guide/moodle.rst).

> **Check the first real export.** The Moodle part was tested with files that imitate those of the Campus Virtual, not with a
> real export. Check, in this order: the names of the columns (the Catalan ones come from `moodle_nbgrader`; the Spanish and
> English ones are Moodle's from memory), that the NIU is at the start of *ID number*, the format of the dates in
> *Last modified (submission)* (`--debug` shows how each was read; the times are not used unless you ask), the decimal
> separator, and that Moodle accepts the zip of feedback. `ITEM_32.md` has the details.

---

## Exams handed in on paper

For exams without network: when students are done they lock the notebook and copy a code (a hash of the file) on the
paper they hand in. Once the network is back they upload the file to Moodle, and the code proves that it is the file
they had at the end of the exam.

**Set it up.** In the formgrader, the pencil of the assignment → tick **Exam**, choose the **code**: the hash function
(MD5, the default, SHA-1 or SHA-256) and **how many of its first characters** the students copy (5 by default; the whole
hash is 32, 40 or 64 characters) → *Save* → *Generate*. The assignment shows an *exam* label. In `nbgrader_config.py`
these are `ExamSubmit.assignments`, `ExamSubmit.assignment_algorithms` and `ExamSubmit.assignment_digits` (the defaults
for any exam: `ExamSubmit.algorithm` and `ExamSubmit.digits`, `0` for the whole hash; `ExamSubmit.all_assignments =
True` makes every assignment an exam), and `ExamSubmit.language` (`ca`, `es` or `en`; `moodle_init` sets the language
of the course).

> **How many characters?** A short code is easy to copy, but also easy to forge: with 5 characters (about a million
> possible codes), someone who can compute hashes can make a different notebook with the same code in seconds. So a
> short code shows that the file was not changed **by mistake**, and that the uploaded file is the one of that student;
> to make a deliberate change detectable, ask for more characters (with 16, forging takes far too long). The full hash
> is kept: the check page shows it.

**The students.**

- With this nbgrader installed, the notebook has a **Submit** button (*Entrega* in Catalan) at the start of the
  toolbar. It saves the notebook, makes the file read-only and shows the code, large (a long one in groups of four
  characters), with the name of the file to upload. From then on JupyterLab cannot save the notebook, the cells cannot be edited and
  the multiple choice options cannot be clicked; the button says *Submitted ✓* and shows the code again (also after
  closing and opening the notebook). It can also **unlock** the notebook, after a warning that the code copied is no
  longer valid.
- **Without nbgrader** (a vanilla Python or SageMath), the last cell of the notebook does the same in plain Python: run
  it after saving, answer *yes*, and it locks the file and prints the code. Run All stops at it and asks, so it does not
  lock anything by accident. It finds the file through the variable `JPY_SESSION_NAME` that Jupyter (jupyter_server 2)
  gives the kernel, or the one of VS Code. The code covers what was **saved**: the cell prints the time of the last
  save, and a function (`desbloqueja()`, `desbloquear()`, `unlock()`) unlocks it to save again.

**Check the papers.** On the submissions page of the assignment, **Check the paper codes** lists the code of each
submitted notebook (in bold, followed by the rest of the hash, with the names of the students); type a code from a paper
(case and spaces do not matter) and it says whose it is, or that no submission has it. *Download as CSV* gives the list. The
submissions imported from Moodle are byte-for-byte copies of the uploaded files, so their codes are those of the papers;
`md5sum` (or `sha1sum`, `sha256sum`) on the files downloaded from Moodle starts with the same codes.

Locking is a read-only file: it protects against changes by mistake, not against a student who changes the file by other
means (then the code on paper no longer matches, which is the point). If Jupyter runs as root, read-only files can still
be written. nbgrader never runs the cell when grading.

---

## Differences from the original

For people who know nbgrader 0.9.6. Everything not listed works as before: the formgrader, the assignment list, the exchange,
the gradebook, the command line tools, the metadata (schema version 3) and the existing notebooks and assignments.

### Writing assignments

| Original | This fork |
|---|---|
| A **Create Assignment panel** in the right sidebar, with a list of the cells | **Gone.** Badge, popup and tint on each cell; a **Create assignment** toolbar toggle that gives a badge to every cell; points in the margin; a toolbar summary of points and problems. The command `nbgrader:open-create-assignment` now toggles that mode. |
| An autograded answer and its tests are two cells | They can be **one cell** (type *Autograded question*, `### AUTOGRADER TESTS`); new preprocessor `SplitCells` runs first in `generate_assignment` and `generate_solution`. The two-cell types are still there. |
| No multiple choice | **Multiple choice question** type, with clickable options and optional negative marks. |
| A written question needs a question cell and an answer cell | The two can be **one Markdown cell** (answer in `<!-- BEGIN SOLUTION -->` comments). |
| Manually graded answer and task are separate types | One entry, *Manually graded answer*, with a choice of where the students answer. |
| Random cell IDs (`cell-8c05...`) | Readable IDs from the surrounding heading and the type. |
| Problems found at `generate_assignment` | Checked **while editing**, listed in the toolbar, all the errors in one dialog on save. |
| Outdated metadata: run `nbgrader update` | **Update now** button (the metadata is updated in memory; save to keep it). |
| No way to see the student notebook before generating | **Student view** (toolbar and command), with maths rendered by a bundled MathJax. |
| An empty folder for a new assignment | **+ notebook** button with templates (in Catalan: one of each type of question, a multiple choice quiz, all graded by hand, blank, an exam; in English: example, exam, empty) and a choice of kernel (Python 3 or SageMath). |
| Mark solution regions by typing the markers | Commands **Mark Solution Region / Mark Hidden Tests**, and **Add … Question** commands. |

### Grading

| Original | This fork |
|---|---|
| A tests cell that returns more than its points aborts the autograding of that student | The score is capped. |
| `False` or `np.float64(x)` as the result of a cell gives full credit | `False` is 0, `np.float64(x)` is `x`. |
| An unusable output gives full credit (with a warning) | Same by default, but `unparseable_output` can be `manual` or `zero`. |
| stderr output counts as a failure, `max_lines` limits all output | `fail_on_stderr` option; stdout and stderr limited separately (`max_stderr_lines`). |
| Partial credit by printing a number | Also `nbgrader.grading.checks`, `partial_credit`, the score MIME type with `fraction`, and **negative scores**. |
| Late penalty calculated when autograding | Recalculated from the current score (formgrader, feedback, exports); new methods `percent_per_day` and `percent_per_hour` with cap, grace period and base; the formgrader shows penalty and final score. |
| Pasted copies of graded cells can make `autograde` reject the submission | The original is graded, copies become ordinary cells, the submission is flagged; `validate` warns; JupyterLab fixes pasted cells at once. |
| Solution cell edited only in whitespace is graded | It is "No response". |
| Manual scores are not validated by the server | Refused (HTTP 400) outside `[0, max]`. |

### Formgrader and the rest

| Original | This fork |
|---|---|
| A warning when the exchange is not set up, even if you do not use it | A **Getting started** guide on the first page; the distribution method (Moodle, exchange or by hand) is detected or chosen there with one click, and only its buttons are shown. |
| Assignment List, Course List, Formgrader and Formgrader (local) in the menu, for everybody | The menu depends on the folder (a course: Formgrader first; else the students' Assignments), and the formgrader switches between courses. |
| Icons for each step | Also a **Next Step** column (stage of each assignment and a button for what comes next), tooltips, a summary after Generate. |
| Autograde one student at a time, or all from the terminal | **Autograde all** on the submissions page, with progress. |
| Free-text due-date time zone; duplicate assignment names can be created | **Time-zone picker** with a live confirmation; names validated, duplicates refused. |
| No support for exams on paper | **Submit** button that locks the notebook and gives a hash to copy on paper (a plain Python cell for students without nbgrader), and a page to check the codes. |
| Collect from an exchange or `zip_collect` | Also **`moodle_collect`, `moodle_export`, `moodle_init`**, formgrader buttons, and the course set up from the formgrader. |
| Jupyter's orange and blue | A **purple** colour scheme, so this fork is not mistaken for the original. |
| `ClearSolutions.code_stub` without Sage | Default stub for the language `sage`. |

### Compatibility

- **Gradebooks are upgraded automatically** (the table of source cells has a new column, `cell_uid`): the first time a
  SQLite gradebook of an earlier version is opened it is copied to `gradebook.db.bak-<revision>-<date>` and upgraded. A
  gradebook that is newer than this nbgrader is left alone. `nbgrader db upgrade` still exists.
- **Old notebooks need no `nbgrader update`.** Source notebooks, submissions and notebooks to validate whose nbgrader
  metadata is of an older version (0, 1 or 2) are upgraded **in memory** by a first step of `generate_assignment`,
  `generate_solution`, `autograde`, `generate_feedback` and `validate`; the file that was read is never changed, and what is
  written has the current format. (`nbgrader update` still updates a file, and JupyterLab offers it, as optional, when you open one.)
- A notebook with one-cell questions needs this fork's `generate_assignment`: the original would treat such a cell as a
  manually graded one and leave the delimiter line in the student version. The **generated** student notebooks are ordinary
  nbgrader notebooks and work with any nbgrader.
- Everything else of an existing course keeps working. Behaviour changes: the score and the `False`/NumPy cases above; the Create Assignment sidebar and its panel are gone;
  *Mark Solution Region* on a plain code cell makes an autograded question.
- New formgrader HTTP endpoints: `POST /formgrader/api/assignment/<id>` (creates only), `…/assignment/<id>/notebook`,
  `…/preview_student_version`, `…/update_notebook_metadata`, `…/moodle/<id>/…` and
  `/formgrader/api/distribution`, `/formgrader/api/notebook_templates`, `/formgrader/api/course_settings`,
  `…/assignment/<id>/hashes`, `…/assignment/<id>/progress`, and for the
  students `/nbgrader/exam_submit`, `/nbgrader/role` and `/assignments/local`; `/formgrader/api/courses`. The assignment and
  submission models have new fields (`stage`, `next_step`, `late_submission_penalty`, `final_score`, …).
- New Python modules: `nbgrader.grading`, `nbgrader.latepenalty`, `nbgrader.preview`, `nbgrader.starter`,
  `nbgrader.metadata_update`, `nbgrader.moodle`, `nbgrader.distribution`, `nbgrader.exam_submit`, `nbgrader.progress`, `nbgrader.local_assignments`, `nbgrader.courses`, and the preprocessors `ExamSubmit` and `SplitCells`.

The reasons for each change, what was tested and what was not, are in `ITEM_1.md` to `ITEM_42.md`; `PLAN.md` is the plan
they come from.

---

## Configuration

All options have defaults that keep the original behaviour unless noted. Put them in `nbgrader_config.py` in the course folder.

| Option | Meaning |
|---|---|
| `SaveAutoGrades.unparseable_output`, `Validator.unparseable_output` | `full` (default), `manual` or `zero`, for an unusable score. Set both the same. |
| `SaveAutoGrades.fail_on_stderr`, `Validator.fail_on_stderr` | `True` (default): output on stderr is a failure |
| `LimitOutput.max_stderr_lines` | 100 (`-1` for no limit); `max_lines` now limits stdout only |
| `Validator.duplicated_warning` | the warning about pasted copies |
| `LateSubmissionPlugin.penalty_method` and `penalty_percent`, `max_penalty_percent`, `grace_period`, `penalty_base` | see [Grading](#grading) and `nbgrader/docs/source/plugins/late-plugin.rst` |
| `SplitCells.tests_delimiter`, `SplitCells.choice_question_cell` | `AUTOGRADER TESTS`; `True` (the question of a multiple choice question is a Markdown cell of its own for the students) |
| `ExamSubmit.assignments`, `.assignment_algorithms`, `.assignment_digits`, `.all_assignments`, `.algorithm`, `.digits`, `.language`, `.add_cell` | exams handed in on paper (see [above](#exams-handed-in-on-paper)): `[]`, `{}`, `{}`, `False`, `md5`, `5`, `en`, `True` |
| `FormgradeExtension.notebook_template` | a notebook file for the "+ notebook" button (template `custom`) |
| `FormgradeExtension.distribution` | `exchange`, `moodle` or `manual`: how the files reach the students (the guide of the formgrader sets it). Empty (default): detected |
| `FormgradeExtension.moodle` | `False` by default; `True` shows the Moodle buttons (`moodle_init` sets it). A `distribution` other than `moodle` wins |
| `MoodleCollector.timestamp_source`, `.timezone`, `.student_id_chars`, `.column_names` | `none` (default) or `sheet`; `Europe/Madrid`; 7; names of the worksheet columns |
| `MoodleExportPlugin.decimal_separator`, `.feedback`, `.update_max_grade`, `.column_names` | `.`; `True`; `True`; names of the worksheet columns |
| JupyterLab settings `@jupyter/nbgrader:cell-badges` and `@jupyter/nbgrader:paste-guard` | `enabled` (default `true`) |

---

## Status and limits

- The Python side has tests (`nbgrader/tests`), including end-to-end runs of `generate_assignment` → `autograde` →
  export, with invented Moodle files and, by hand, a real SageMath kernel for the exam templates and the Catalan templates.
- The JupyterLab interface (badges, popup, Student view, multiple choice, the Moodle buttons, the course setup, the formgrader guide and the Submit button) was
  exercised by hand in JupyterLab 4.2 with a headless browser. **Not checked:** Notebook 7, dark themes, and the Playwright
  (galata) UI tests, which were rewritten for the new interface but **have not been run**.
- Multiple choice questions are for Python and Sage notebooks; one correct option, all or nothing (apart from the penalty).
- A fresh `pip install .` from a clone was checked (JupyterLab 4.7, Notebook 7.7), but the interface was developed against
  JupyterLab 4.2.
- Please report anything that misbehaves at <https://github.com/mmasdeu/nbgrader/issues>.

---

## Development

```
pip install -e ".[tests]"              # editable install (builds the extension)
jlpm build                             # after editing src/ or style/, then reload JupyterLab
jlpm watch                             # rebuild while editing

pytest nbgrader/tests/apps/test_moodle.py          # a part of the tests; the whole suite is long
npx tsc --noEmit -p .                              # type-check the TypeScript
npx playwright test create_assignment_             # the pure (no browser) specs
```

If another nbgrader is installed in the same environment, tools that nbgrader starts (such as `alembic`) can import
that one instead of the clone: run the tests with `PYTHONPATH=$PWD`.

The notebooks of the templates are in `nbgrader/starter_notebooks/`; the Catalan ones (`ca_*.ipynb`) are written by
`python tools/make_catalan_templates.py` (edit the script, not the notebooks: a test checks that they agree). The documentation sources are in
`nbgrader/docs/source` (`pip install -e ".[docs]"`); the user guide page for Moodle is `user_guide/moodle.rst`.
Contributing to the original: [its guidelines](https://nbgrader.readthedocs.io/en/latest/contributor_guide/overview.html).

## Credits and license

nbgrader is made by [Project Jupyter](https://jupyter.org/) and its contributors; this fork builds on version 0.9.6 and keeps
its [BSD license](LICENSE). To cite nbgrader, cite the original: <https://doi.org/10.21105/jose.00032>. The Moodle part
continues the work of [johnhw/moodle_nbgrader](https://github.com/johnhw/moodle_nbgrader) and
[mmasdeu/moodle_nbgrader](https://github.com/mmasdeu/moodle_nbgrader).
