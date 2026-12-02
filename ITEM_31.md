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
- **The original** was a *student release* (checksums, `YOUR CODE HERE` stubs, no solutions, no hidden
  tests), in Catalan. The template is in **source format**: 18 cells, of which six are questions with
  the answer and the tests in one cell, which `generate_assignment` splits into the 24 cells of the
  original. Ten points: 1 + 1 + 2 + 2 + 1 + 1 autograded and 2 for the plot, graded by hand.
- **Translation**: the statements, the instructions and the comments of the given code. Names were
  translated too: `Compta1` -> `Count1`, `Mou` -> `Move`, `Diadic` -> `Dyadic`, `reduccio` ->
  `reduction`, and the identification cell is `FIRST_NAME`, `LAST_NAME`, `STUDENT_ID` (it was NOM,
  COGNOMS, NIU).
- **Model solutions and hidden tests** were added (the original had neither), so the template
  checks itself: the instructor can run the notebook, and the visible tests are the original ones.

## Changes to the original that you should know about

1. **Problem 3**: the statement said the transformations are applied "following the order of the
   word", but its three examples apply them from the *last* letter to the first (`TSTT(1,2) =
   TST(1,3) = ...`). The statement now says so ("starting with the last letter of the word, as when
   composing functions") and the solution does it.
2. **Problem 3, the original tests**: two of them were `if Mou(...) != (4,5): print('Resposta
   incorrecta')`, which never fails, so any answer got the full points. They are `assert`s now.
3. **Problem 4**: the student writes the *body* of `reduction`, not the whole method: a student
   stub that is `raise NotImplementedError()` at the level of the class body would stop the class
   from being defined. For the same reason the second class (the `/` representation) asks for the
   body of `__repr__`. (The typo "n és un nombre entre," is "n is an integer".)
4. **Problem 5**: the setup cell (`f`, `g`) is a read-only cell, as before; the plot is manually graded.
   The model solution gives exactly what is asked: lilac curves, the region between them in blue,
   axes hidden, x in [-3, 2], y in [-9, 5] (checked by looking at the plot).
5. `ClearSolutions.code_stub` now has a default for the language `sage`, as Sage is Python (without
   it `generate_assignment` refuses a notebook whose kernel language is `sage`).

## Validated

- Python tests (`TestExamTemplate`, `test_starter.py`, 9 pass, no Sage needed): the file is valid
  nbformat and nbgrader metadata, 15 marked cells with unique ids, 10 points, two graded by hand,
  the six questions are split into 24 cells, nothing of the Catalan is left, and `generate_assignment`
  gives a release with no solutions and no hidden tests and a maximum score of 10.
- **Run with SageMath** (not part of the test suite): `generate_solution` executed every solution,
  visible test and hidden test with no error, and produced the plot. Then `autograde` on three
  submissions: the model solutions got 8 of 10 (the plot is for the instructor), a submission with
  Problem 3 applied in the wrong order and Problem 2 without the `TypeError` got 4 (it was caught by
  the visible test for Problem 3 and by a hidden test for Problem 2), and the release as handed out
  got 0.
- The Sage kernel was started with the system Python (the one that has Sage), because
  `jupyter_client` replaces a kernelspec's `python` with the interpreter that runs nbgrader.

## Not done

- No English "exam" for a kernel other than Sage; the code uses Sage names (`ZZ`, `QQ`, `Integer`,
  `var`, `plot`, `region_plot`). Change the kernel and the Sage calls to adapt it.
- The original files (including the copies in other directories) were not modified.
