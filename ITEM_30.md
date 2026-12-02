# Item 30: The answer and its tests in a single cell

Requested after the plan was done: "The autograded answer and autograded tests could be on the same
cell for the instructor. It would then become two cells for the student."

## How it works

The instructor writes one code cell, marked as both a **solution** and a **grade** cell (the type
"Autograded question (answer and tests)" of the popup), with the answer first, then a line with
`AUTOGRADER TESTS`, then the tests:

    def double(x):
        ### BEGIN SOLUTION
        return 2 * x
        ### END SOLUTION

    ### AUTOGRADER TESTS
    assert double(2) == 4
    ### BEGIN HIDDEN TESTS
    assert double(-1) == -2
    ### END HIDDEN TESTS

A new first step of `generate_assignment` (and `generate_solution`),
`SplitCells` (`nbgrader/preprocessors/splitcells.py`), splits it into:

- an **autograded answer** (a solution cell) with the grade id, the cell id and the text before the
  line, and
- the **autograded tests** (a locked grade cell, worth the points of the cell) with the grade id
  `<id>-tests`, the cell id `<id>-tests`, and the text after the line.

Everything after that is unchanged: the hidden tests are removed, the checksums are computed, the
gradebook stores two cells, and `autograde` and the formgrader see an ordinary answer and tests
(the student's answer cell gets "No response." if left as the stub, the tests cell the score).

**No schema change**: a code cell that is both solution and grade is manual in nbgrader, and
one with the delimiter line is otherwise meaningless, so the line is what marks a question
(`SplitCells.tests_delimiter` changes the text). Cells without the line, and Markdown cells, are not
touched, so existing notebooks behave as before. Errors: no tests after the line, or the id
`<id>-tests` already used by another cell. The Student view (`preview.py`) splits cells too.

## In the Create assignment tool

- Type **"Autograded question (answer and tests)"** (code cells): choosing it appends the delimiter
  line and a placeholder `assert True` if the cell has none; the badge says "Autograded question",
  the points count as autograded, and the points are shown in the margin.
- Leaving the type keeps the part the new type needs: to "Autograded tests" the tests part, to
  anything else the answer part (undo works).
- Checks (lint): no tests after the line; no `BEGIN SOLUTION` region in the answer; the id
  `<id>-tests` is taken.
- The "Add Autograded Question" command now inserts a question text and one cell with the answer
  and the tests; `Set Cell Type: Autograded question` is in the palette.

## Multiple choice questions are now one cell

The extra tests cell of item 28/29 (collapsed, generated) is gone: a multiple choice question is
**one cell** with the question, the options, the answer and the tests, in the format above, and it
is split for the students like any other. The popup edits it (one cell: id, points, options,
correct option, penalty) and the box shows it (the points are those of the cell). The student's
notebook is as before: the answer cell with the box, and a tests cell with the visible check.

## Tests

- `test_splitcells.py` (6): the split, cells left alone (no delimiter, Markdown, tests cells), no
  tests, a taken id, another delimiter, other metadata kept.
- `test_split_cells_autograde.py`: real `generate_assignment` and `autograde` from one cell: two
  cells in the release (the hidden test is not given, the cells are locked), a good answer gets 4, one
  that passes only the visible test gets 0, a blank one gets 0 with "No response.".
- `test_choice_question_autograde.py` and `test_choice_question.py` now start from the one cell.
- `create_assignment_question.spec.ts` (6) and the updated choice and snippets specs (pure).
- By hand in a real JupyterLab (headless browser): a multiple choice question as one cell (clicking
  an option rewrites the answer and the hidden test in it), the badge/points/summary, the Student view
  (4 options, two code cells, nothing leaked), an ordinary cell made an autograded question (delimiter
  and default tests appended, "1 error" because there is no solution region yet), and the question
  made an autograded answer again (the tests part dropped).
- Not run: the galata specs; dark theme; Notebook 7.

## Autograded answer and tests as separate cells (afterwards)

"Autograded question" replaces them for the usual case, so the popup no longer offers "Autograded
answer" or "Autograded tests" for a cell that is not one already, and the palette commands
`Set Cell Type: Autograded answer/tests` are gone. They are kept for the cells that already have
those types, because the question type cannot express an answer with **several tests cells** (each with
its own points), or a tests cell that checks several earlier cells, and notebooks written before it use
them. "Mark Solution Region" on a plain code cell now makes an autograded question (a tests part is
added) instead of a bare answer. Checked in a real Lab: a plain cell offers none, an existing answer
cell offers "Autograded answer", an existing tests cell "Autograded tests".
