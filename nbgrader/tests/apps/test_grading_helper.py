import os

import nbformat
import nbgrader

from os.path import join
from nbformat.v4 import new_code_cell, new_notebook

from ...api import Gradebook
from .. import create_grade_cell, create_solution_cell, run_nbgrader
from .base import BaseTestApp


class TestGradingHelper(BaseTestApp):

    def test_partial_credit_in_a_cell(self, db, course_dir, monkeypatch):
        """checks() gives a fraction of the points of a cell, and a report in the feedback."""
        # the kernel must import this version of nbgrader, not an installed one
        monkeypatch.setenv("PYTHONPATH", os.path.dirname(os.path.dirname(nbgrader.__file__)))
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        run_nbgrader(["db", "student", "add", "foo", "--db", db])

        source = new_notebook()
        source.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
        source.cells = [
            create_solution_cell("def f(x):\n    ### BEGIN SOLUTION\n    return 2 * x\n    ### END SOLUTION", "code", "sol"),
            create_grade_cell(
                "from nbgrader.grading import checks\n"
                "with checks(4) as c:\n"
                "    c.check('f(0) is 0', f(0) == 0)\n"
                "    c.check('f(1) is 2', f(1) == 2)\n"
                "    c.check('f(-1) is -2', f(-1) == -2)\n"
                "    c.check('f(0.5) is 1', f(0.5) == 1)\n",
                "code", "tests", 4),
        ]
        os.makedirs(join(course_dir, "source", "ps1"))
        nbformat.write(source, join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

        # a student whose f is right for 2 of the 4 checks
        submitted = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        submitted.cells[0].source = "def f(x):\n    return 2 if x == 1 else (-2 if x == -1 else 5)"
        os.makedirs(join(course_dir, "submitted", "foo", "ps1"))
        nbformat.write(submitted, join(course_dir, "submitted", "foo", "ps1", "p1.ipynb"))
        run_nbgrader(["autograde", "ps1", "--db", db])

        with Gradebook(db) as gb:
            assert gb.find_grade("tests", "p1", "ps1", "foo").auto_score == 2.0

        graded = nbformat.read(join(course_dir, "autograded", "foo", "ps1", "p1.ipynb"), 4)
        text = "".join(o.get("text", "") for o in graded.cells[1].outputs if o.output_type == "stream")
        assert "FAILED f(0) is 0" in text
        assert "PASSED f(1) is 2" in text
        assert "2 of 4 checks passed" in text
