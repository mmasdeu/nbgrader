# Item 28: "Multiple choice question" type

Requested after the plan was done: add a multiple choice question as a new type, next to the
manually graded answer/task (unified in item 27).

## Design

nbgrader has no multiple choice cell, and a new kind of cell would need new metadata (the schema
is closed), a gradebook table and changes in every stage. A question is instead made of cells
nbgrader already grades, and the popup writes them:

- **Answer cell** (an autograded answer): the options as comments, the placeholder `answer = None`
  and a solution region with the correct letter:

      # Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".
      #   A) Paris
      #   B) Rome
      answer = None
      ### BEGIN SOLUTION
      answer = "B"
      ### END SOLUTION

- **Tests cell** right after it (autograded tests, locked, worth the points): a visible check that
  `answer` is one of the letters, and a hidden test of the right one:

      assert answer in ("A", "B"), "Set answer to one of: A, B"
      ### BEGIN HIDDEN TESTS
      assert answer == "B"
      ### END HIDDEN TESTS

The student edits the placeholder (nbgrader's usual `YOUR CODE HERE` stub replaces the region),
sets `answer = "A"`, and autograde runs the tests like any others, so partial credit, late
penalties, the formgrader and the checks of items 1-8 all apply with no changes.

**Nothing about the question is stored in the metadata**: the cells are recognised, and the
question read back, from their text (`src/create_assignment/choice.ts`: `parseChoice`,
`findChoiceTests`). So the correct answer is never in the released notebook (it exists only in the
solution region and the hidden tests, which are stripped), and old notebooks and other tools are
unaffected.

## In the popup

Type "Multiple choice question" (code cells of Python notebooks only): fields for the options (one
per line, 2 to 10), the correct option, the ID and the points. Choosing the type turns the cell
into the answer cell (with three example options) and inserts the tests cell below; editing any
field rewrites both cells; the points are those of the tests cell, which shows them in the margin.
Fewer than two options keeps the previous ones and flashes the field. Choosing the type replaces the
content of the cell (undo works). The badge is teal: "Multiple choice question · id".

Also: command `Add Multiple Choice Question` (palette) inserts a question text, the answer cell
and the tests cell below the active cell, like the other question templates.

## Limits

- Python only (the cells are Python): the option is disabled for other kernels.
- One correct option, one point value for the question, all or nothing.
- Changing the type of an answer cell to another type does not remove its tests cell, and editing
  the text of the cells by hand can stop them being recognised (the cell is then an ordinary
  autograded answer, which still grades correctly).
- The options live in comments of the answer cell: students can see (and edit) them there; the
  question text itself is a separate cell you write.

## Tests

- `create_assignment_choice.spec.ts` (6 specs, pass): writing and reading back, the correct answer
  only in the solution region and hidden tests, the companion cell, cleaning the options, the
  template passes the item 11 checks.
- `nbgrader/tests/utils/test_choice_question.py` (3 tests, pass): with the real
  `student_version`, the correct letter is absent from the student version, the options and the
  visible check stay, and executing the cells gives: the stub raises when nothing is chosen, an
  invalid letter fails the visible check, the right letter passes, a wrong letter fails the hidden
  test. (The text of the cells is repeated in that test: keep it in step with `choice.ts`.)
- Run by hand in a real JupyterLab (built extension, headless Chromium): the type list; manual →
  task and back (badges "answer"/"task", mode row only for markdown); a code cell turned into a
  question (tests cell inserted, id `q3-tests`); options edited to four, correct option C, three
  points (large "3 PTS" on the tests cell, toolbar "4 pts"); Student view: the options and the
  visible check are shown and the correct letter is not. No page errors.
- `create_assignment.spec.ts` (galata) has new tests for the task choice and the question; **not
  run** (needs the galata server).
