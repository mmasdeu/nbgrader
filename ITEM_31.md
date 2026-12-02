# Item 31: An exam template, translated from ExGen2526.ipynb

Requested: translate the original `ExGen2526.ipynb` into English and into the new (single-cell)
format, make a template out of it, and distribute it with the templates.

## What was done

- **The template**: `nbgrader/starter_notebooks/exam.ipynb` (SageMath kernel), registered as the
  template `exam` in `nbgrader/starter.py` (`TEMPLATES`, `exam_notebook()`, `EXAM_TEMPLATE`), offered
  by the "+ notebook" dialog of the formgrader ("Exam: five problems with solutions and hidden tests
  (SageMath)") and by `POST /formgrader/api/assignment/<id>/notebook` with `"template": "exam"`. It
  is a plain notebook file, so it can also be opened or copied directly. The other templates
  (`starter`: an example of each kind of cell) now use the single-cell question too.
- **Built from the instructor's source** (`ExGen2526_source.ipynb`: the solutions, the hidden tests and
  their partial credit). A first version was wrongly made from the student release
  (`ExGen2526.ipynb`: stubs only, locked cells, no solutions or hidden tests) and has been replaced.
  The source has 21 cells, in pairs of an answer (a solution cell) and its tests (a grade cell); the
  template has 18: each pair is one cell, with the answer first, the line `### AUTOGRADER TESTS`, then
  the tests as the instructor wrote them (visible part, then `### BEGIN HIDDEN TESTS`). Together with the
  three cells of the header (instructions, the identification cell and a rule), which came from the
  course's `header.ipynb` and are in the template itself, `generate_assignment` gives back the 24 cells of
  the student release. Ten points: 1 + 1 + 2 + 2 + 1 + 1 autograded and 2 for the plot, by hand.
- **The grading is the instructor's**: the last expression of the hidden tests is the score of the
  question (`ans` or `mark`), with their partial credit: a dictionary that is the negation of the right one
  gets .75, one without 0 or 50 gets .9, the error handling is worth up to a point, a word applied in the
  other order is worth half, ... The visible `print('Incorrect answer')` lines are on purpose: they do not
  stop the hidden tests from giving partial credit.
- **Translation**: the statements, the instructions, the comments and messages. Names were translated too:
  `Compta1` -> `Count1`, `Mou` -> `Move`, `Diadic` -> `Dyadic`, `reduccio` -> `reduction`, `nota` -> `mark`,
  `casos_bons` -> `good_cases`, and the identification cell is `FIRST_NAME`, `LAST_NAME`, `STUDENT_ID`
  (NOM, COGNOMS, NIU). The solutions, the logic and the numbers of the tests were checked against the
  source with a script (identical apart from the renaming, the comments and the changes below).

## Differences from the source

1. **Problem 1b, hidden test**: it compared `D` (the dictionary of problem 1a) instead of `E`, and its
   "squares are missing" variant used the squares up to 7 instead of up to 1000 (copy-paste from 1a). It
   checks `E` now.
2. **Problems 1a, 1b**: `ans = 0.0` is set before the cases, so that a score left by the previous question
   cannot be taken for the score of a question that matches none of the cases (the source had `ans` undefined
   in that case, which is an error, that is 0, except that the previous cell's `ans` was there).
3. **Problem 3**: the statement said the transformations are applied "following the order of the word", but its
   three examples (and the solution) apply them from the *last* letter to the first. The statement now says
   so ("starting with the last letter of the word, as when composing functions").
4. **Stubs**: with the default configuration the solution regions become `# YOUR CODE HERE` and
   `raise NotImplementedError()`; the original course used a stub without the `raise` (hence the `D = D`
   lines after the regions, kept). In problem 4 the regions are in the class body, as in the source: with the
   default stub the class raises until the student writes the method. For the original behaviour set, in the
   course's `nbgrader_config.py`, `c.ClearSolutions.code_stub = {"sage": "# YOUR CODE HERE"}`.
5. `ClearSolutions.code_stub` now has a default for the language `sage`, as Sage is Python (without it
   `generate_assignment` refuses a notebook whose kernel language is `sage`).

## Validated

- Python tests (`TestExamTemplate`, `test_starter.py`, 8 pass, no Sage needed): the file is valid nbformat
  and nbgrader metadata, 15 marked cells with unique ids, 10 points of which 2 by hand, every question's hidden
  part ends with its score (`ans` or `mark`), the six questions are split into 24 cells, nothing of the Catalan
  is left, and `generate_assignment` gives a release with no solutions and no hidden tests but with the visible
  tests, and a maximum score of 10.
- **Run with SageMath** (not part of the test suite): `generate_solution` executed every solution, visible
  test and hidden test with no error, and the scores shown by the tests are the full points. Then `autograde`
  on five submissions (the model solutions, with one thing changed in each of the others):

  | submission | total of 10 | detail |
  |---|---|---|
  | model solutions | 8 | everything autograded is right; the plot (2) is for the instructor |
  | problem 3 applied in the wrong order | 7.75 | problem 3 gets 1.75 of 2: the instructor's half credit for the other order |
  | problem 2 without the errors | 7 | problem 2 gets 1 of 2: the error handling is worth a point |
  | problem 1a with the negated dictionary | 7.75 | problem 1a gets .75 (it got 0 before the fix below) |
  | problem 1a, right keys, all values False | 7.25 | problem 1a gets .25 |
  | the release as handed out | 0 | |

  The Sage kernel was started with the system Python (the one that has Sage), because `jupyter_client`
  replaces a kernelspec's `python` with the interpreter that runs nbgrader.
- **A flaw of the original, fixed**: the negated dictionary of problem 1a should get .75 (its first case) but
  got 0, because the *visible* assertions come first in the cell and `assert D[2]` already failed: the cell
  stopped with an error, and nbgrader gives 0 for an error. So the cases whose dictionary is wrong for 2 or 3 (the
  negation, and the ".25" case of the right keys with wrong values) could never get their partial credit, in the
  source either. The two assertions on the values are now messages (`if not D[2]: print('Incorrect answer:
  D[2] should be True')`), as in problem 3; `assert isinstance(D, dict)` stays, as the hidden part needs a
  dictionary. Run again with Sage: the negated dictionary gets .75 (total 7.75) and a dictionary with the right
  keys and all values False gets .25 (total 7.25); both got 0 before. The other questions keep their visible
  assertions, which is a policy rather than a mistake (an answer that fails an example given in the statement
  is worth 0); turning them into messages is the same one-line change.

## Not done

- No English "exam" for a kernel other than Sage; the code uses Sage names (`ZZ`, `QQ`, `Integer`,
  `var`, `plot`, `region_plot`). Change the kernel and the Sage calls to adapt it.
- The original files (`ExGen2526.ipynb`, `ExGen2526_source.ipynb`) were not modified and are not committed.
