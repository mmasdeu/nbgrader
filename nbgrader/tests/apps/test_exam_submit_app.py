"""An exam handed in on paper, through generate_assignment and autograde (see nbgrader.exam_submit)."""
import os

import nbformat
from os.path import join

from ... import exam_submit
from ...api import Gradebook
from ...apps.api import NbGraderAPI
from ...coursedir import CourseDirectory
from ...starter import starter_notebook
from .. import run_nbgrader
from .base import BaseTestApp


class TestExamSubmit(BaseTestApp):

    def test_generate_and_autograde(self, db, course_dir):
        with open("nbgrader_config.py", "a") as fh:
            fh.write("c.ExamSubmit.assignments = ['exam1']\nc.ExamSubmit.language = 'ca'\n")
        for assignment in ("exam1", "ps1"):
            run_nbgrader(["db", "assignment", "add", assignment, "--db", db])
            os.makedirs(join(course_dir, "source", assignment))
            nbformat.write(starter_notebook(), join(course_dir, "source", assignment, "p1.ipynb"))
        run_nbgrader(["db", "student", "add", "foo", "--db", db])
        run_nbgrader(["generate_assignment", "exam1", "--db", db])
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

        exam = nbformat.read(join(course_dir, "release", "exam1", "p1.ipynb"), 4)
        homework = nbformat.read(join(course_dir, "release", "ps1", "p1.ipynb"), 4)
        assert exam.metadata[exam_submit.METADATA_KEY] == {"algorithm": "md5", "language": "ca", "digits": 5}
        assert exam_submit.METADATA_KEY not in homework.metadata
        assert len(exam.cells) == len(homework.cells) + 2
        assert "Entrega de l'examen" in exam.cells[-2].source
        assert exam.cells[-1].metadata[exam_submit.METADATA_KEY] == {"cell": True}

        # the student submits it (the cell was run in their session: it has an output)
        submitted = join(course_dir, "submitted", "foo", "exam1")
        os.makedirs(submitted)
        exam.cells[-1].outputs = [nbformat.v4.new_output("stream", name="stdout", text="d41d 8cd9")]
        nbformat.write(exam, join(submitted, "p1.ipynb"))
        run_nbgrader(["autograde", "exam1", "--db", db])
        graded = nbformat.read(join(course_dir, "autograded", "foo", "exam1", "p1.ipynb"), 4)
        # the cell is not run when grading (it would lock the instructor's file, or fail)
        assert graded.cells[-1].outputs == [] and graded.cells[-1].execution_count is None
        with Gradebook(db) as gb:
            assert gb.find_submission("exam1", "foo") is not None

        # the instructor's list of codes is the hash of the submitted file
        coursedir = CourseDirectory(root=course_dir)
        rows = exam_submit.submission_hashes(coursedir, "exam1")
        assert [(row["student"], row["notebook"]) for row in rows] == [("foo", "p1")]
        assert rows[0]["hash"] == exam_submit.file_hash(join(submitted, "p1.ipynb"))

    def test_the_api_says_which_assignments_are_exams(self, db, course_dir):
        with open("nbgrader_config.py", "a") as fh:
            fh.write("c.ExamSubmit.assignments = ['exam1']\n")
        for assignment in ("exam1", "ps1"):
            run_nbgrader(["db", "assignment", "add", assignment, "--db", db])
            os.makedirs(join(course_dir, "source", assignment))
        from traitlets.config import Config
        config = Config()
        config.CourseDirectory.root = course_dir
        config.CourseDirectory.db_url = db
        config.ExamSubmit.assignments = ["exam1"]
        api = NbGraderAPI(CourseDirectory(config=config), config=config)
        assert api.get_assignment("exam1")["exam_submit"] is True
        assert api.get_assignment("exam1")["exam_algorithm"] == "md5" and api.get_assignment("exam1")["exam_digits"] == 5
        assert api.get_assignment("ps1")["exam_submit"] is False
