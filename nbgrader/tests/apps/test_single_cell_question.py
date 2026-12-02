"""A manually graded question can be a single Markdown cell: the question, then the answer
region between HTML comments (invisible when rendered), which students get as
"YOUR ANSWER HERE". This is what the "written question" template and the "Mark Solution
Region" command write for Markdown cells (src/create_assignment/snippets.ts)."""
import os

import nbformat

from os.path import join
from nbformat.v4 import new_notebook

from ...api import Gradebook
from .. import create_grade_and_solution_cell, run_nbgrader
from .base import BaseTestApp

QUESTION = (
    "### Question 1\n\nWhy is the sky blue? Use $\\lambda^{-4}$.\n\n"
    "<!-- BEGIN SOLUTION -->\nRayleigh scattering.\n<!-- END SOLUTION -->")


class TestSingleCellQuestion(BaseTestApp):

    def test_question_and_answer_in_one_cell(self, db, course_dir):
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db])
        for name in ("blank", "answered"):
            run_nbgrader(["db", "student", "add", name, "--db", db])

        source = new_notebook(cells=[create_grade_and_solution_cell(QUESTION, "markdown", "q1", 2)])
        source.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
        os.makedirs(join(course_dir, "source", "ps1"))
        nbformat.write(source, join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

        released = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        cell = released.cells[0]
        assert cell.source == "### Question 1\n\nWhy is the sky blue? Use $\\lambda^{-4}$.\n\nYOUR ANSWER HERE"
        assert "Rayleigh" not in cell.source

        for name in ("blank", "answered"):
            submitted = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
            if name == "answered":
                submitted.cells[0].source = submitted.cells[0].source.replace("YOUR ANSWER HERE", "Scattering.")
            os.makedirs(join(course_dir, "submitted", name, "ps1"))
            nbformat.write(submitted, join(course_dir, "submitted", name, "ps1", "p1.ipynb"))
        run_nbgrader(["autograde", "ps1", "--db", db])

        with Gradebook(db) as gb:
            blank = gb.find_grade("q1", "p1", "ps1", "blank")
            answered = gb.find_grade("q1", "p1", "ps1", "answered")
            # the question alone is not an answer: a student who did not write one gets 0
            assert blank.auto_score == 0 and not blank.needs_manual_grade
            assert gb.find_comment("q1", "p1", "ps1", "blank").auto_comment == "No response."
            # an answer is left to the instructor
            assert answered.needs_manual_grade
            assert gb.find_comment("q1", "p1", "ps1", "answered").auto_comment is None
