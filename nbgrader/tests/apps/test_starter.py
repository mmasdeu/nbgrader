import os

import nbformat

from os.path import join

from ...api import Gradebook
from ...nbgraderformat import MetadataValidator
from ...preprocessors import SplitCells
from ...starter import EXAM_TEMPLATE, TEMPLATES, blank_notebook, exam_notebook, starter_notebook
from .. import run_nbgrader
from .base import BaseTestApp


class TestStarterNotebooks(BaseTestApp):

    def test_templates(self):
        assert set(TEMPLATES) == {"blank", "starter", "exam", "exam_ca"}
        assert blank_notebook().cells == []

    def test_starter_metadata_is_valid(self):
        nb = starter_notebook()
        MetadataValidator().validate_nb(nb)
        nbformat.validate(nb)
        ids = [c.metadata.nbgrader.grade_id for c in nb.cells if "nbgrader" in c.metadata]
        assert len(ids) == len(set(ids)) == 3   # the question is one cell: its tests are split off later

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
            if cell.get("metadata", {}).get("nbgrader", {}).get("grade_id") == "question-1":
                cell.source = "def double(x):\n    return 2 * x"
        nbformat.write(released_solved, join(course_dir, "submitted", "foo", "ps1", "p1.ipynb"))
        run_nbgrader(["autograde", "ps1", "--db", db])
        with Gradebook(db) as gb:
            grade = gb.find_grade("question-1-tests", "p1", "ps1", "foo")
            assert grade.score == 2


class TestExamTemplate(BaseTestApp):
    """The exam template: a translation of a real exam, in the single-cell format."""

    def test_the_file_is_a_template(self):
        assert os.path.isfile(EXAM_TEMPLATE)
        nb = exam_notebook()
        nbformat.validate(nb)
        MetadataValidator().validate_nb(nb)
        assert nb.metadata.kernelspec.language == "sage"
        ids = [c.metadata.nbgrader.grade_id for c in nb.cells if "nbgrader" in c.metadata]
        assert len(ids) == len(set(ids)) == 15   # 7 statements, 6 questions, the setup of problem 5, problem 5
        # nothing of the original (Catalan) is left in the text, and nothing is a leftover of a release
        text = "\n".join(c.source for c in nb.cells)
        assert "ESCRIVIU" not in text and "EL CODI AQU" not in text and "punt" not in text
        assert all("checksum" not in c.metadata.nbgrader for c in nb.cells if "nbgrader" in c.metadata)

    def test_ten_points_of_which_two_are_graded_by_hand(self):
        nb = exam_notebook()
        points = {c.metadata.nbgrader.grade_id: c.metadata.nbgrader.points
                  for c in nb.cells if "nbgrader" in c.metadata and c.metadata.nbgrader.get("grade")}
        assert sum(points.values()) == 10
        assert points["problem-5"] == 2 and len(points) == 7
        manual = [c for c in nb.cells if c.get("metadata", {}).get("nbgrader", {}).get("grade_id") == "problem-5"][0]
        assert "AUTOGRADER TESTS" not in manual.source

    def test_the_visible_checks_do_not_stop_the_partial_credit_of_problem_1a(self):
        """An assertion that fails stops the cell, which is then worth 0: the cases of the hidden part
        (the negated dictionary, a wrong value) would never get their partial credit."""
        cell = [c for c in exam_notebook().cells
                if c.get("metadata", {}).get("nbgrader", {}).get("grade_id") == "problem-1a"][0]
        visible = cell.source.split("### AUTOGRADER TESTS\n")[1].split("### BEGIN HIDDEN TESTS")[0]
        assert "assert D[2]" not in visible and "assert not D[3]" not in visible
        assert "assert isinstance(D, dict)" in visible      # the hidden part needs a dictionary

    def test_the_hidden_tests_give_partial_credit(self):
        """As in the instructor's original: the last expression of the tests is the score."""
        nb = exam_notebook()
        questions = [c for c in nb.cells if "AUTOGRADER TESTS" in c.source]
        assert len(questions) == 6
        for cell in questions:
            tests = cell.source.split("### AUTOGRADER TESTS\n")[1]
            hidden = tests.split("### BEGIN HIDDEN TESTS")[1].split("### END HIDDEN TESTS")[0]
            assert hidden.strip().splitlines()[-1] in ("ans", "mark")

    def test_the_questions_are_single_cells_split_for_the_students(self):
        split, _ = SplitCells().preprocess(exam_notebook(), {})
        # 18 cells, six of them questions in one cell: 24 cells for the students, as in the original exam
        assert len(exam_notebook().cells) == 18 and len(split.cells) == 24
        tests = [c for c in split.cells if "nbgrader" in c.metadata and c.metadata.nbgrader.get("grade")
                 and not c.metadata.nbgrader.get("solution")]
        assert len(tests) == 6 and all(c.metadata.nbgrader.grade_id.endswith("-tests") for c in tests)

    def test_generate_assignment(self, db, course_dir):
        """It can be generated as it is (this needs no Sage): the solutions and the hidden tests are not given."""
        run_nbgrader(["db", "assignment", "add", "exam1", "--db", db])
        os.makedirs(join(course_dir, "source", "exam1"))
        nbformat.write(exam_notebook(), join(course_dir, "source", "exam1", "exam.ipynb"))
        run_nbgrader(["generate_assignment", "exam1", "--db", db])
        released = nbformat.read(join(course_dir, "release", "exam1", "exam.ipynb"), 4)
        text = "\n".join(c.source for c in released.cells)
        assert len(released.cells) == 24
        assert "HIDDEN" not in text and "BEGIN SOLUTION" not in text
        # no solution, no hidden test (with its partial credit)
        assert "raise TypeError" not in text and "Q2 = {a+b" not in text and "def reduction" not in text
        assert "good_cases" not in text and "_Dgood" not in text and "ans = " not in text
        assert text.count("# YOUR CODE HERE") == 7     # one stub for each answer
        assert "Incorrect answer" in text                # the visible part of the tests is given
        with Gradebook(db) as gb:
            assert gb.find_notebook("exam", "exam1").max_score == 10
