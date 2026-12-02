# Item 29: Penalties for wrong answers, and fewer cells per question

Requested after the plan was done:

1. negative points for wrong answers in multiple choice questions (a proportion of the points,
   by default -1/(n-1), n being the number of options);
2. the question should be editable Markdown in the cell itself, ideally the whole question in a
   single cell; and a study of whether Markdown in the cell makes sense for the other question types,
   to reduce the number of cells.

## 1. Negative points

**nbgrader** (`nbgrader/utils.py`): a score given with the score MIME type
(`application/vnd.nbgrader.score+json`) can now be negative, down to minus the points of the
cell (a lower value is capped, with a warning). A new key, `{"fraction": f}`, gives a fraction of
the points of the cell, so the score follows when the points are changed. A negative number that a
cell only *displays* (its last expression) is still treated as unreadable, as before: only an
explicit score can be a penalty. Nothing else needed to change: the gradebook columns are plain
floats, the late-submission penalty is `max(0, score - penalty)`, exports and the formgrader show
the number. (nbgrader does not floor the total of an assignment at 0, so a student who gets
everything wrong gets a negative total.) Documented in the FAQ.

**Multiple choice questions**: a wrong answer costs `fraction × points`, 1/(n-1) by default, which
makes a random guess worth 0 on average; an answer that is not given, or not an option, gets 0.
The tests cell is now

    assert answer in ("A", "B", "C", "D"), "Set answer to one of: A, B, C, D"
    ### BEGIN HIDDEN TESTS
    # a wrong answer costs a fraction of the points of the question; no answer costs nothing
    if answer != "C":
        display({"application/vnd.nbgrader.score+json": {"fraction": -0.3333333333333333}}, raw=True)
    ### END HIDDEN TESTS

(`display` is built into IPython kernels, so no import is needed; with no penalty the hidden test
is `assert answer == "C"`). The penalty is in the hidden tests, so students do not see it. It is a
field of the popup, "Wrong answer costs" (a fraction between 0 and 1; empty means the default; a
value outside 0-1 is refused). While it has not been changed it follows the number of options
(1/(n-1) for the new n); once changed it stays. The box shows the effect on each option, "✓
correct: +3" and "−1" (scaled by the points), to the instructor only.

## 2. One cell per question

### What nbgrader allows

- **The student's answer must be in a cell the student can edit** (a solution cell), **and the
  instructor's tests in a locked cell** (a grade cell): the checksum of the tests cell is checked
  and its source restored at autograde time, which is what makes hidden tests safe. A cell that is
  both a solution and a grade cell is *manually* graded (`needs_manual_grade`), and the student could
  delete tests in it. So an **autograded question always needs at least two cells**, the answer
  and the tests. This cannot be changed without changing nbgrader's grading model.
- **A solution region may sit inside a cell with other text**: only the lines between
  `BEGIN SOLUTION` and `END SOLUTION` are replaced by the stub, the rest is kept, and the words are
  matched anywhere in the line, so in a Markdown cell they can be HTML comments
  (`<!-- BEGIN SOLUTION -->`), which are not shown when the cell is rendered.

### Type by type

| Question | Cells before | Cells now | How |
|---|---|---|---|
| Manually graded answer (Markdown) | question + answer (2) | **1** | the question, then the answer region in HTML comments. Students get the question and "YOUR ANSWER HERE" in the same cell; checked end to end (generation, "No response", manual grading): `test_single_cell_question.py`. The "written question" template and "Mark Solution Region" now write this for Markdown cells. |
| Manually graded task | 1 | 1 | already the description only; the students work in cells of their own |
| Multiple choice | question + answer + tests (3) | **1 visible + 1 collapsed** | the question (Markdown, rendered and editable in place) and the options live in the answer cell; the tests cell is generated, never edited by hand, and collapsed |
| Autograded answer (code) | question + answer + tests (3) | 3 (2 possible) | see below |
| Read-only | 1 | 1 | |

**Autograded code questions**: the question could be a block of comments at the top of the answer
cell, drawn as Markdown above the editor like the multiple choice question, saving one cell of three.
I did **not** do it: a code cell with a comment block is harder to read and edit than a Markdown
cell (no formatting while editing; the code and the question are mixed), the benefit is one cell
in three, and the question text would be editable by students. Recommended only if
instructors find the question cells a burden; the machinery (parse the comments, render them with
the notebook's renderer) is the one of the multiple choice box (`choice_ui.ts`).

**Collapsing the tests cell of ordinary autograded questions** (native Lab "collapse input",
metadata `jupyter.source_hidden`) would also hide most of the cells in a notebook, but the instructor
edits those tests by hand, so I applied it only to the generated cells of multiple choice questions.

### Multiple choice: in the cell

The answer cell holds, as comments, the question (Markdown, each line prefixed with `# `) and the
options; the box draws them (question rendered with the notebook's Markdown renderer, maths
included) and, for the instructor, "Edit the question" swaps the rendering for a text area
(Markdown; "Done" or Ctrl+Enter saves it into the comments). The student's box shows the question and
the options and, when an option is clicked, rewrites the cell as the question, the options and
`answer = "B"` (the question is kept). The tests cell, created with the question, is collapsed in
the notebook (`jupyter.source_hidden`); it is still a real cell, which is executed with the others
and is graded by nbgrader.

The options are found as the last lines of the comments, A) B) C)... in order, so a line of the
question that looks like an option is not mistaken for one.

## Tests

- Python: `test_utils.py` (negative scores, `fraction`, capping, a displayed negative number is
  still refused, `determine_grade` with a penalty); `test_choice_question_autograde.py`: a real
  `generate_assignment` and `autograde` with four students (right answer 3, wrong answer -1 with
  the default penalty, invalid letter 0, no answer 0, and the submission total), and the
  correct letter and the penalty are not in the release; `test_choice_question.py`: reading the
  question, the student version, what the student's and the instructor's cells do when run,
  the preview; `test_single_cell_question.py` (the written question in one cell).
- TypeScript pure specs (`create_assignment_choice`, `create_assignment_snippets`, 20 pass).
- By hand in a real JupyterLab with a headless browser: the question rendered as Markdown with
  maths; edited in place; the penalty field (default 0.3333 for four options, 0.5, 7 refused and
  the previous value kept, scales with the points, kept when an option is removed); "−1", "✓
  correct: +3" on the options and "−2"/"+4" after changing the points to 4; the collapsed tests
  cell; the Student view with the question and the options and nothing leaked; the student's
  click keeping the question. No page errors.
- Not run: the galata specs (they need the galata server); dark theme; Notebook 7.
