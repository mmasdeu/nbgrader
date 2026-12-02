# nbgrader (fork with a new way to write assignments)

Build: [![Build](https://img.shields.io/github/workflow/status/jupyter/nbgrader/Test?logo=github&label=tests)](https://github.com/jupyter/nbgrader/actions)
Forum: [![Google Group](https://img.shields.io/badge/-Google%20Group-lightgrey.svg)](https://groups.google.com/forum/#!forum/jupyter)
Cite: [![DOI](https://jose.theoj.org/papers/10.21105/jose.00032/status.svg)](https://doi.org/10.21105/jose.00032)

A system for assigning and grading Jupyter notebooks.

This is a fork of [nbgrader](https://github.com/jupyter/nbgrader) 0.9.6. It keeps the whole of nbgrader
(the formgrader, the assignment list for students, the command line tools, the gradebook) and changes how
assignments are **written** and **graded**: you edit the nbgrader settings of a cell in the cell itself instead
of in a sidebar, a question and its tests can live in **one cell**, multiple choice questions are
supported (with negative marks for wrong answers), pasted cells no longer break autograding, and the formgrader
shows where every assignment is in the workflow. The badges above are those of the original project; the
[documentation on Read the Docs](https://nbgrader.readthedocs.io/en/stable/) is the original's, so read
[What's new](#whats-new-in-this-fork-in-detail) for what differs here.

## Highlights

### Write assignments in the notebook itself
The "Create Assignment" sidebar is gone. Every cell with nbgrader settings has a **badge**, is **tinted** by type,
and shows its **points in large type in the margin**; a click on the badge opens a popup where the type, the ID and
the points are edited. A **"Create assignment"** button in the notebook toolbar gives a badge to every cell, the
toolbar shows the total points and the problems found in the cells, and **"Student view"** shows the notebook as the
students will get it (solutions replaced, hidden tests removed, maths rendered).

![Writing an assignment in the notebook](nbgrader/docs/source/user_guide/images/fork_authoring.png "Writing an assignment in the notebook")

### One cell per question, and multiple choice
An **autograded question** is a single cell: the answer (with its solution region), a line `### AUTOGRADER TESTS`,
then the tests; `generate_assignment` splits it into the two cells the students get. A **multiple choice question**
is also one cell, with a Markdown question that is rendered and editable in place. Students click an option, and a
wrong answer can cost part of the points (by default 1/(n-1), so that guessing is worth nothing). A written question
and its answer region can be one cell too.

![A multiple choice question, as the instructor writes it and as the student sees it](nbgrader/docs/source/user_guide/images/fork_multiple_choice.png "A multiple choice question, as the instructor writes it (left) and as the student sees it (right)")

### Instructor "formgrader" extension
The formgrader keeps its functions (generating, releasing, collecting, autograding and manually grading), and now
shows a **Next Step** column with the stage of each assignment and a button for what comes next, a summary of
the cells and points after Generate, a **"+ notebook"** button that creates a notebook from a template (an example,
an empty notebook or a complete exam), a time-zone picker for due dates, and the late penalty and the final score of
each submission, in a purple colour scheme that tells this fork from the original.

![Formgrader extension](nbgrader/docs/source/user_guide/images/fork_formgrader.png "Formgrader extension")

### Grading that you can rely on
Partial credit inside one cell (`nbgrader.grading.checks`, scores as a fraction of the points, negative scores for
penalties), strict and configurable parsing of the score of a cell, a configurable treatment of output on stderr, late
penalties that take manual grades into account (with percentages per day or per hour, a cap and a grace period),
the scores typed in the formgrader checked by the server, and **pasted cells that no longer make `autograde` reject a
submission**: the original cell is graded, the copies are turned into ordinary cells, and the submission is flagged for
review.

### Moodle (Campus Virtual of the UAB)
nbgrader reads what Moodle gives and writes what Moodle takes: `nbgrader moodle_collect` turns the zip of the
submissions and the grading worksheet into `submitted/<NIU>/<assignment>/`, and `nbgrader moodle_export` writes the
worksheet with the grades (after the late penalty) and a zip with the feedback, ready to upload. The formgrader has the
same as buttons (*Moodle: download / import / export*, and *Autograde all* on the page of the submissions), so that the
whole cycle is done in the browser; the menu *Nbgrader → Set Up the Course for Moodle…* (or `nbgrader moodle_init`) sets up the
course folder with the UAB configuration. This replaces the scripts of [moodle_nbgrader](https://github.com/mmasdeu/moodle_nbgrader).
See [the guide](nbgrader/docs/source/user_guide/moodle.rst).

### Student assignment list extension for Jupyter notebooks
Using the assignment list extension, students may conveniently view, fetch,
submit, and validate their assignments. A copy of a graded cell that a student pastes is turned into an ordinary
cell, and `validate` warns about it.

![nbgrader assignment list](nbgrader/docs/source/user_guide/images/student_assignment.gif "nbgrader assignment list")

### The command line tools of nbgrader

[Command line tools](https://nbgrader.readthedocs.io/en/latest/command_line_tools/index.html)
offer an efficient way for the instructor to generate, assign, release, collect,
and grade notebooks. They work as before; `generate_assignment` and `generate_solution` also split the
single-cell questions.

### SciPy 2017 overview talk about the original nbgrader (click to view on YouTube)

[![nbgrader: A Tool for Creating and Grading Assignments in the Jupyter Notebook | SciPy 2017 ](http://img.youtube.com/vi/5WUm0QuJdFw/0.jpg)](http://www.youtube.com/watch?v=5WUm0QuJdFw "nbgrader: A Tool for Creating and Grading Assignments in the Jupyter Notebook | SciPy 2017 ")

## What's new in this fork, in detail

This fork (branch `plan-implementation`) extends nbgrader 0.9.6. The notes below list everything that
is new compared with the original; the files `ITEM_1.md` to `ITEM_31.md` at the root of the repository
explain each change in detail (what was wrong, what changed, deviations, what was tested), and `PLAN.md`
is the plan they come from. If you only read one thing, read [Upgrading](#upgrading-and-compatibility).

### Writing assignments: the sidebar is gone

The "Create Assignment" panel of JupyterLab has been replaced by editing the cells **in the notebook**.

- **A badge on every cell** that has nbgrader settings (type and ID), a **tint** by type over the whole cell,
  and the **points in large type in the left margin** of the cells that are worth some. Clicking the badge
  opens a **popup** where the type, ID and points (and, for multiple choice, the options, the correct one and
  the penalty) are edited, with an explanation of the type. Cells with problems turn red.
- A **"Create assignment" button in the notebook toolbar** gives a button to *every* cell, so any cell can be
  made an nbgrader cell. The toolbar also shows the **points** (autograded / manual / tasks in its tooltip) and
  the **problems** found in the cells (a click lists them and goes to the cell), and has a **"Student view"**
  button (see below). Without the mode, ordinary notebooks are left alone, and released notebooks never show badges.
- **Commands** (palette and cell menu): Nbgrader Settings of the Cell, Set Cell Type (one for each type),
  Mark Solution Region and Mark Hidden Tests (wrap the selected lines in the delimiters; for the solution
  region of a Markdown cell they are HTML comments), and Add Autograded / Written / Multiple Choice Question and Add Task (insert a whole question).
- **Readable cell IDs** (`loops-tests`, from the heading above the cell and its type) instead of random ones.
- **Checks while you edit**: duplicated or invalid IDs, missing points, solution and hidden-test regions that do
  not close, a solution cell without tests, ...; a dialog with *all* the errors when the notebook is saved.
- **Outdated metadata** (schema version) can be updated with one click ("Update now") instead of a command line.
- **Student view** (command and toolbar button): the notebook as the students will receive it (solutions replaced,
  hidden tests and marking schemes removed, cells locked), with the maths rendered by a bundled MathJax and no
  network access needed.
- Cells you copy and paste inside a notebook get a new ID if they would duplicate one.

### Question types

| Type | What it is |
|---|---|
| **Autograded question** (new) | The answer **and its tests in one cell**: the answer first (with its solution region), then a line `### AUTOGRADER TESTS`, then the tests (with hidden tests if you want). `generate_assignment` splits it into two cells for the students: an autograded answer and the locked tests (`<id>-tests`). |
| **Multiple choice question** (new, Python and Sage) | A single cell with the question (Markdown, rendered, editable in place), the options and the tests. Students **click an option** (the choice is written in their cell); the instructor clicks the correct one. **A wrong answer can cost points**: by default 1/(n-1) of the points of the question (n options), a fraction you can change; no answer, or an invalid one, gets 0. The correct answer and the penalty never reach the students. |
| **Manually graded answer** | As before, but a Markdown question and its answer region can now be **one cell** (the region is written between `<!-- BEGIN SOLUTION -->` and `<!-- END SOLUTION -->`, which is invisible when rendered; students get the question and "YOUR ANSWER HERE"). In the popup, answers and tasks are one entry with a choice of where students answer: *in this cell* or *in cells of their own (a task)*. |
| Autograded answer / Autograded tests | Still available as separate cells (for example an answer with several tests cells, each with its own points). |
| Manually graded task, Read-only | As before. |

**Templates**: the "+ notebook" button of the formgrader offers an example notebook (one cell of each kind), an
empty notebook, and an **exam template** (`nbgrader/starter_notebooks/exam.ipynb`: five SageMath problems, ten
points, with solutions and hidden tests with partial credit, translated from a real exam). You can add your own
with `FormgradeExtension.notebook_template`.

### Grading

- **Partial credit inside one cell**: `from nbgrader.grading import checks` (a group of weighted checks, with a
  report for the student) and `partial_credit(x)`. A cell can also give its score with the MIME type
  `application/vnd.nbgrader.score+json`, as `{"score": 1.5}` or as a **fraction of its points**,
  `{"fraction": 0.5}`; such a score may be **negative** (down to minus the points of the cell), which is how
  wrong answers can cost points.
- **Stricter, predictable score parsing**: `True`/`False` and NumPy numbers are understood, a value above the
  maximum is capped (it used to abort the autograding of the submission), and what to do with an unusable value is a
  setting (`unparseable_output`: `full`, `manual` or `zero`).
- **Output on stderr** counts as a failure as before, but this is configurable (`fail_on_stderr`), and
  `LimitOutput` limits stdout and stderr separately so that a flood on stdout can no longer hide a failure.
- **Late penalties**: recalculated from the current score, so a manual grade is taken into account (in the
  formgrader, feedback and exports); new methods `percent_per_day` and `percent_per_hour` with a cap, a grace
  period and the choice of what the percentage applies to; and the formgrader shows the penalty and the final score.
- A solution cell that students only changed in **whitespace** is "No response".
- The manual scores sent to the formgrader are **checked by the server** (between 0 and the maximum).

### Pasted cells (a frequent problem)

When students copy and paste cells, nbgrader no longer rejects the whole submission.

- `autograde` keeps the **original** cell (recognised by its cell `id`, kept in the new `SourceCell.cell_uid`),
  or else the one the student changed, and turns the copies into ordinary cells with a note.
- For answer cells, an automatic comment is added and the submission is flagged for **manual review** in the
  formgrader. `validate` warns the student (command line and JupyterLab).
- In the students' JupyterLab, a pasted copy of a graded cell is turned into an ordinary cell at once
  (`paste-guard` plugin, setting `enabled`).

### Formgrader

- **Manage Assignments**: a **Next Step** column shows where each assignment is in the workflow and has a button
  for the next step; Generate shows a **summary** (cells and points by kind, hidden-test regions); the **"+
  notebook"** button creates a notebook from a template; assignment names are validated and duplicates refused.
- **Due dates** have a **time-zone picker** and a live confirmation ("Due Tue, 8 Dec 2026, 23:59 CET (in 7
  days)"), and unknown zones are refused by the server.
- Colours: **a purple colour scheme** (instead of Jupyter's orange and blue) in the formgrader and in the
  nbgrader panels, so that this fork is not mistaken for the original.

### Moodle (the Campus Virtual of the UAB)

- `nbgrader moodle_init FOLDER` sets up a course: the UAB configuration (`nbgrader_config.py`), the header of the
  notebooks (name, last name and NIU), `imports/` and a guide, in Catalan, Spanish or English. It never deletes anything.
  The same is in JupyterLab, in the menu **Nbgrader → Set Up the Course for Moodle…** (it sets up the folder where
  JupyterLab was started, and the Moodle buttons appear at once, without a restart).
- `nbgrader moodle_collect ASSIGNMENT` (built on `zip_collect`, with the plugin `MoodleCollector`) reads
  `imports/<assignment>.zip` and `.csv`; the NIU is the start of the column *ID number*; the notebook is named as the
  one of the assignment; the most recent of several uploads is used; everybody of the worksheet becomes a student; and,
  if asked (`--timestamps=sheet`), the time of each submission is read from the worksheet, so late penalties work.
- `nbgrader moodle_export ASSIGNMENT` (the export plugin `MoodleExportPlugin`) fills the grades **after the late
  penalty**, never below 0, in the worksheet, and zips the feedback in the folders Moodle wants.
- The columns of the worksheet are recognised in Catalan, Spanish and English, and can be given.
- In the formgrader, with `c.FormgradeExtension.moodle = True`: *Moodle: download* (the generated assignment),
  *Moodle: import* (choose the zip and the worksheet) and *Moodle: export* (generates the feedback, and offers the grades and
  the feedback for download). The page of the submissions has **Autograde all**, which autogrades the pending submissions
  one after the other with the progress (the formgrader had only one icon for each student, or the command line).
- A Catalan exam template (`exam_ca`: the instructor's original, in the single-cell format).

### Upgrading and compatibility

- **Run `nbgrader db upgrade`** on existing gradebooks: the table of source cells has a new column `cell_uid`.
- The nbgrader metadata (schema version 3) did not change, and existing notebooks, assignments and gradebooks
  keep working. A question in one cell is a code cell that is both a solution and a grade cell *and* has the
  `AUTOGRADER TESTS` line; without the line it is an ordinary manually graded cell.
- **New configuration**, all with defaults that keep the old behaviour except where noted:

  | Option | Meaning |
  |---|---|
  | `SaveAutoGrades.unparseable_output`, `Validator.unparseable_output` | `full` (default), `manual` or `zero` for an unusable score |
  | `SaveAutoGrades.fail_on_stderr`, `Validator.fail_on_stderr` | `True` (default) |
  | `LimitOutput.max_stderr_lines` | 100; `max_lines` now only applies to stdout |
  | `Validator.duplicated_warning` | the warning about pasted copies |
  | `LateSubmissionPlugin`: `percent_per_day`, `percent_per_hour`, `penalty_percent`, `max_penalty_percent`, `grace_period`, `penalty_base` | see `docs/source/plugins/late-plugin.rst` |
  | `SplitCells.tests_delimiter` | `AUTOGRADER TESTS` |
  | `FormgradeExtension.notebook_template` | your own template for the "+ notebook" button |
  | `ClearSolutions.code_stub` | has a default for the language `sage` |
  | JupyterLab settings `@jupyter/nbgrader:cell-badges` and `:paste-guard` | `enabled` |

- **Behaviour changes**: a score above the maximum is capped instead of raising; `False` gives 0 and `np.float64(x)`
  gives `x` (they used to give full credit); a manual score outside `[0, max]` is refused (400);
  "Mark Solution Region" on a plain code cell makes an autograded question; the Create Assignment sidebar
  is gone (the command `nbgrader:open-create-assignment` now turns the "Create assignment" mode on and off).
- **New HTTP endpoints** of the formgrader: `POST /formgrader/api/assignment/<id>` (creates only),
  `POST .../assignment/<id>/notebook`, `POST /formgrader/api/preview_student_version` and
  `POST /formgrader/api/update_notebook_metadata`; the assignment and submission models gained fields
  (`stage`, `next_step`, `late_submission_penalty`, `final_score`, ...).
- New Python modules: `nbgrader.grading`, `nbgrader.latepenalty`, `nbgrader.preview`, `nbgrader.starter`,
  `nbgrader.metadata_update` and the preprocessor `SplitCells`, which runs first in `generate_assignment` and
  `generate_solution`.

### Status

The Python side is covered by tests (the new tests are in `nbgrader/tests`; the end-to-end ones run
`generate_assignment` and `autograde`, with a real SageMath kernel for the exam template, which is not part of
the test suite). The JupyterLab interface was exercised by hand in JupyterLab 4.2 with a headless browser.
**Not checked**: Notebook 7, dark themes, and the Playwright/galata UI tests, which were updated
or rewritten for the new interface but have **not been run**. The clickable multiple choice box, the badges and
the popups are new code: please report anything that misbehaves.

## Installation

This fork is installed from source (the JupyterLab extensions are compiled when it is installed, so Node.js is
needed), as described in the
[developer installation guide](https://nbgrader.readthedocs.io/en/latest/contributor_guide/installation_developer.html)
of nbgrader:

```
git clone https://github.com/mmasdeu/nbgrader
cd nbgrader
git checkout plan-implementation

# with an environment that has Python and Node.js, for example
mamba create -n nbgrader -c conda-forge python nodejs -y
mamba activate nbgrader

pip install -e ".[dev,docs,tests]"
```

After editing the TypeScript or the style sheets, run `jlpm build` and reload JupyterLab. If you already have a
gradebook, run `nbgrader db upgrade` once (see [Upgrading](#upgrading-and-compatibility)). For the general use of
nbgrader (courses, the exchange, configuration) the
[User Guide](https://nbgrader.readthedocs.io/en/latest/user_guide/installation.html) of the original applies, except for
the parts that this fork changes.

## Contributing
Please see the [contributing guidelines and documentation](https://nbgrader.readthedocs.io/en/latest/contributor_guide/overview.html).

If you want to develop features for nbgrader, please follow the
[development installation instructions](https://nbgrader.readthedocs.io/en/latest/contributor_guide/installation_developer.html).
The reasons for each change in this fork are in `ITEM_1.md` to `ITEM_31.md`, and the plan they come from is `PLAN.md`.
