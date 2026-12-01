import os

import nbformat

from os.path import join
from nbformat.v4 import new_notebook

from ...api import Gradebook
from .. import create_grade_and_solution_cell, run_nbgrader
from .base import BaseTestApp


class TestUnansweredCells(BaseTestApp):

    def _setup(self, db, course_dir):
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        run_nbgrader(["db", "student", "add", "foo", "--db", db])
        source = new_notebook()
        source.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
        source.cells = [create_grade_and_solution_cell("The answer is 42 (solution)", "markdown", "essay", 3)]
        os.makedirs(join(course_dir, "source", "ps1"))
        nbformat.write(source, join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

    def _submit(self, course_dir, text):
        nb = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        nb.cells[0].source = text
        os.makedirs(join(course_dir, "submitted", "foo", "ps1"), exist_ok=True)
        nbformat.write(nb, join(course_dir, "submitted", "foo", "ps1", "p1.ipynb"))

    def test_gradebook_keeps_the_student_version_as_source(self, db, course_dir):
        self._setup(db, course_dir)
        with Gradebook(db) as gb:
            assert gb.find_source_cell("essay", "p1", "ps1").source == "YOUR ANSWER HERE"

    def test_whitespace_changes_are_no_response(self, db, course_dir):
        self._setup(db, course_dir)
        self._submit(course_dir, "YOUR ANSWER HERE  \n\n")     # trailing spaces and a blank line
        run_nbgrader(["autograde", "ps1", "--db", db])
        with Gradebook(db) as gb:
            grade = gb.find_grade("essay", "p1", "ps1", "foo")
            assert grade.auto_score == 0
            assert not grade.needs_manual_grade
            assert gb.find_comment("essay", "p1", "ps1", "foo").auto_comment == "No response."

    def test_a_real_answer_is_graded_by_hand(self, db, course_dir):
        self._setup(db, course_dir)
        self._submit(course_dir, "My answer")
        run_nbgrader(["autograde", "ps1", "--db", db, "--force"])
        with Gradebook(db) as gb:
            grade = gb.find_grade("essay", "p1", "ps1", "foo")
            assert grade.auto_score is None
            assert grade.needs_manual_grade
