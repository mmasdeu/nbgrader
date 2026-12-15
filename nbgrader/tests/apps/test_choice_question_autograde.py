"""A multiple choice question, as written by the "Multiple choice question" type of the
Create assignment tool (src/create_assignment/choice.ts), is graded by nbgrader: a right
answer gets the points, a wrong one a negative score, and no (or an invalid) answer 0."""
import os

import nbformat
import nbgrader

from os.path import join
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from ...api import Gradebook
from .. import run_nbgrader
from .base import BaseTestApp

# The text written by choiceAnswerSource / choiceTestSource (see choice.ts) for the
# question "Which is the capital of Spain?", the options Paris, Rome, Madrid, Berlin,
# the correct option C and the default penalty 1/(n-1). Keep it in step with choice.ts.
ANSWER = (
    '# Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".\n'
    '# Which is the **capital** of Spain?\n'
    '#\n'
    '# Use $x$ if needed.\n'
    '#   A) Paris\n#   B) Rome\n#   C) Madrid\n#   D) Berlin\n'
    'answer = None\n'
    '### BEGIN SOLUTION\n'
    'answer = "C"\n'
    '### END SOLUTION')
TESTS = (
    'assert answer in ("A", "B", "C", "D"), "Set answer to one of: A, B, C, D"\n'
    '### BEGIN HIDDEN TESTS\n'
    '# a wrong answer costs a fraction of the points of the question; no answer costs nothing\n'
    'if answer != "C":\n'
    '    display({"application/vnd.nbgrader.score+json": {"fraction": -0.3333333333333333}}, raw=True)\n'
    '### END HIDDEN TESTS')


def _cell():
    """The cell of the instructor: the answer and the tests, split by one line (see
    nbgrader/preprocessors/splitcells.py); it is split in two for the students."""
    return new_code_cell(ANSWER + "\n\n### AUTOGRADER TESTS\n" + TESTS, metadata={"nbgrader": {
        "schema_version": 3, "grade_id": "q1", "solution": True, "grade": True, "locked": False, "points": 3}})


class TestChoiceQuestionAutograde(BaseTestApp):

    def test_scores(self, db, course_dir, monkeypatch):
        monkeypatch.setenv("PYTHONPATH", os.path.dirname(os.path.dirname(nbgrader.__file__)))
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        students = {"right": "C", "wrong": "B", "invalid": "Z", "blank": None}
        for name in students:
            run_nbgrader(["db", "student", "add", name, "--db", db])

        source = new_notebook(cells=[new_markdown_cell("intro"), _cell()])
        source.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
        os.makedirs(join(course_dir, "source", "ps1"))
        nbformat.write(source, join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

        released = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        # one cell for the instructor, two for the students: the answer, and the tests
        # the question as a cell of its own, the answer, and the tests
        assert [c.cell_type for c in released.cells] == ["markdown", "markdown", "code", "code"]
        assert released.cells[1].metadata.nbgrader.grade_id == "q1-question" and released.cells[1].metadata.nbgrader.locked
        assert released.cells[2].metadata.nbgrader.grade_id == "q1" and released.cells[2].metadata.nbgrader.solution
        assert released.cells[3].metadata.nbgrader.grade_id == "q1-tests" and released.cells[3].metadata.nbgrader.grade
        student_answer = released.cells[2].source
        # the correct option and the penalty are not in what the students get
        assert 'answer = "C"' not in student_answer
        assert "fraction" not in released.cells[3].source and "!= " not in released.cells[3].source
        # the options are in the answer, the question (rendered Markdown) is the cell above it, and only there
        assert "C) Madrid" in student_answer and "Which is the **capital**" not in student_answer
        assert released.cells[1].source == "Which is the **capital** of Spain?\n\nUse $x$ if needed."

        for name, letter in students.items():
            submitted = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
            if letter is not None:
                # what clicking an option does (choice_ui.ts): the stub is replaced by the answer
                submitted.cells[2].source = student_answer.split("# YOUR CODE HERE")[0] + 'answer = "{}"'.format(letter)
            os.makedirs(join(course_dir, "submitted", name, "ps1"))
            nbformat.write(submitted, join(course_dir, "submitted", name, "ps1", "p1.ipynb"))
        run_nbgrader(["autograde", "ps1", "--db", db])

        with Gradebook(db) as gb:
            score = lambda name: gb.find_grade("q1-tests", "p1", "ps1", name).auto_score
            assert score("right") == 3.0
            assert abs(score("wrong") - (-1.0)) < 1e-9     # 1/(4-1) of 3 points
            assert score("invalid") == 0.0                 # not an option: fails the visible check
            assert score("blank") == 0.0                   # no answer: the stub raises
            # and the submission total follows
            assert abs(gb.find_submission("ps1", "wrong").score - (-1.0)) < 1e-9
