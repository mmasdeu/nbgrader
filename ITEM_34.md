# Item 34: The question of a multiple choice question as a Markdown cell for the students

Requested after checking what a student loses with a vanilla Python or Sage (no nbgrader, no extension): the question of a
multiple choice question was only in `#` comments of the answer cell, so Markdown and maths showed raw. "Yes, add the
rendered question cell."

## What was checked first (vanilla students)

With the system Python, which has no nbgrader, the student notebooks of the templates and of a multiple choice question
contain no `nbgrader` import and nothing that needs it; the Catalan and the English exams run in a vanilla Sage kernel
(as handed out they fail only on the stubs; with the answers typed in, no errors), and a multiple choice in a plain Python
kernel passes with a valid letter and gives "Set answer to one of: A, B, C, D" for an invalid one. What a vanilla student misses
is the clickable options (and the instant paste protection and the Validate button; grading does not depend on them).

## What changed

- `SplitCells` (`nbgrader/preprocessors/splitcells.py`): when it splits a **multiple choice** cell whose question is not
  empty, the students also get **a locked Markdown cell with the question** just above the answer: ID `<id>-question`
  (cell id `<cell id>-question`), the question as typed (Markdown, maths), schema-3 metadata of a read-only cell
  (`locked`, no points). It is a normal read-only cell, so it cannot be edited or deleted and is restored by the
  checksum at grading. The `<id>-question` ID must be free (an error otherwise, as for `-tests`).
- The lines of the question are **removed from the comments of the answer** (the header and the options stay), so a vanilla
  student does not read it twice. The extension's box only draws the question when it finds it in the answer, so with the
  extension the student sees the Markdown cell and the clickable options, with no change to the TypeScript.
- Option `SplitCells.choice_question_cell` (default `True`) switches it off (the question then stays in the comments).
- New module `nbgrader/choice.py` (the reading of the question, moved out of `preview.py`, which still exports the names):
  `choice_question`, `choice_options`, `without_question`. The Student view / preview gets the question cell too.
- The editor's checks (`lint.ts`): an error if the ID `<id>-question` of a multiple choice question is already used.

## Tests

`test_splitcells.py` (5 new): the cell, its metadata and ids, the answer without the question, no question → no cell,
the option off, the ID taken, an ordinary question unaffected. `test_choice_question_autograde.py` (real `generate_assignment` and
`autograde` of four students): the release has the question cell, the answer and the tests, the question is only in the cell,
and the scores are as before (3, -1, 0, 0). `test_choice_question.py` and the preview tests updated. A pure spec for the lint check.
Looked at in JupyterLab with a headless browser, the same released notebook with and without the extension (disabled in the
configuration): with it, the rendered question and the clickable options; without it, the rendered question and a code cell
with the options in comments.
Not run: the galata specs.
