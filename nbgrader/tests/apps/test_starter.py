import os

import nbformat

from os.path import join

from ...api import Gradebook
from ...nbgraderformat import MetadataValidator
from ...starter import TEMPLATES, blank_notebook, starter_notebook
from .. import run_nbgrader
from .base import BaseTestApp


class TestStarterNotebooks(BaseTestApp):

    def test_templates(self):
        assert set(TEMPLATES) == {"blank", "starter"}
        assert blank_notebook().cells == []

    def test_starter_metadata_is_valid(self):
        nb = starter_notebook()
        MetadataValidator().validate_nb(nb)
        nbformat.validate(nb)
        ids = [c.metadata.nbgrader.grade_id for c in nb.cells if "nbgrader" in c.metadata]
        assert len(ids) == len(set(ids)) == 4

    def test_starter_goes_through_the_pipeline(self, db, course_dir):
        """The starter notebook can be generated and autograded as it is."""
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        run_nbgrader(["db", "student", "add", "foo", "--db", db])
        os.makedirs(join(course_dir, "source", "ps1"))
        nbformat.write(starter_notebook(), join(course_dir, "source", "ps1", "p1.ipynb"))

        run_nbgrader(["generate_assignment", "ps1", "--db", db])
        released = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        assert "return 2 * x" not in "\n".join(c.source for c in released.cells)
        assert "HIDDEN" not in "\n".join(c.source for c in released.cells)

        # a student who submits the solution gets the autograded points
        os.makedirs(join(course_dir, "submitted", "foo", "ps1"))
        released_solved = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        for cell in released_solved.cells:
            if cell.get("metadata", {}).get("nbgrader", {}).get("grade_id") == "question-1-answer":
                cell.source = "def double(x):\n    return 2 * x"
        nbformat.write(released_solved, join(course_dir, "submitted", "foo", "ps1", "p1.ipynb"))
        run_nbgrader(["autograde", "ps1", "--db", db])
        with Gradebook(db) as gb:
            grade = gb.find_grade("question-1-tests", "p1", "ps1", "foo")
            assert grade.score == 2
