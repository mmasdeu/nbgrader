"""A question can be written in a single cell (the answer, a line "### AUTOGRADER TESTS", the
tests); generate_assignment splits it in two cells for the students, who are autograded as
for any answer and tests (see nbgrader/preprocessors/splitcells.py)."""
import os

import nbformat

from os.path import join
from nbformat.v4 import new_code_cell, new_notebook

from ...api import Gradebook
from .. import run_nbgrader
from .base import BaseTestApp

SOURCE = (
    "def double(x):\n"
    "    ### BEGIN SOLUTION\n"
    "    return 2 * x\n"
    "    ### END SOLUTION\n"
    "\n"
    "### AUTOGRADER TESTS\n"
    "assert double(2) == 4\n"
    "### BEGIN HIDDEN TESTS\n"
    "assert double(-1) == -2\n"
    "### END HIDDEN TESTS")


class TestSplitCellsAutograde(BaseTestApp):

    def test_one_cell_for_the_instructor_two_for_the_students(self, db, course_dir):
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        for name in ("good", "visible_only", "blank"):
            run_nbgrader(["db", "student", "add", name, "--db", db])

        cell = new_code_cell(SOURCE, metadata={"nbgrader": {
            "schema_version": 3, "grade_id": "double", "solution": True, "grade": True,
            "locked": False, "points": 4}})
        source = new_notebook(cells=[cell])
        source.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
        os.makedirs(join(course_dir, "source", "ps1"))
        nbformat.write(source, join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

        released = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        answer, tests = released.cells
        assert answer.source == "def double(x):\n    # YOUR CODE HERE\n    raise NotImplementedError()"
        assert tests.source == "assert double(2) == 4"          # the hidden test is not given
        assert tests.metadata.nbgrader.locked and tests.metadata.nbgrader.points == 4
        assert tests.metadata.deletable is False and tests.metadata.editable is False

        solutions = {
            "good": "def double(x):\n    return 2 * x",
            "visible_only": "def double(x):\n    return 4 if x == 2 else 0",   # fails the hidden test
            "blank": None,
        }
        for name, code in solutions.items():
            submitted = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
            if code is not None:
                submitted.cells[0].source = code
            os.makedirs(join(course_dir, "submitted", name, "ps1"))
            nbformat.write(submitted, join(course_dir, "submitted", name, "ps1", "p1.ipynb"))
        run_nbgrader(["autograde", "ps1", "--db", db])

        with Gradebook(db) as gb:
            assert gb.find_grade("double-tests", "p1", "ps1", "good").auto_score == 4
            assert gb.find_grade("double-tests", "p1", "ps1", "visible_only").auto_score == 0
            assert gb.find_grade("double-tests", "p1", "ps1", "blank").auto_score == 0
            # the answer cell is not worth points itself
            assert gb.find_comment("double", "p1", "ps1", "blank").auto_comment == "No response."
            assert gb.find_comment("double", "p1", "ps1", "good").auto_comment is None
