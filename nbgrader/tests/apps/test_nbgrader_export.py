import os

from os.path import join
from ...api import Gradebook
from ...utils import remove
from .. import run_nbgrader
from .base import BaseTestApp


class TestNbGraderExport(BaseTestApp):

    def test_help(self):
        """Does the help display without error?"""
        run_nbgrader(["export", "--help-all"])

    def test_export(self, db, course_dir):
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db, "--duedate",
                      "2015-02-02 14:58:23.948203 America/Los_Angeles"])
        run_nbgrader(["db", "assignment", "add", "ps2", "--db", db, "--duedate",
                      "2015-02-02 14:58:23.948203 America/Los_Angeles"])
        run_nbgrader(["db", "student", "add", "foo", "--db", db])
        run_nbgrader(["db", "student", "add", "bar", "--db", db])

        self._copy_file(join("files", "submitted-unchanged.ipynb"), join(course_dir, "source", "ps1", "p1.ipynb"))
        self._copy_file(join("files", "submitted-unchanged.ipynb"), join(course_dir, "source", "ps2", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])
        run_nbgrader(["generate_assignment", "ps2", "--db", db])

        self._copy_file(join("files", "submitted-changed.ipynb"), join(course_dir, "submitted", "bar", "ps1", "p1.ipynb"))
        self._copy_file(join("files", "submitted-changed.ipynb"), join(course_dir, "submitted", "foo", "ps2", "p1.ipynb"))
        run_nbgrader(["autograde", "ps1", "--db", db])
        run_nbgrader(["autograde", "ps2", "--db", db])

        run_nbgrader(["export", "--db", db])
        assert os.path.isfile("grades.csv")
        with open("grades.csv", "r") as fh:
            contents = fh.readlines()
        assert len(contents) == 5

        run_nbgrader(["export", "--db", db, "--to", "mygrades.csv"])
        assert os.path.isfile("mygrades.csv")

        remove("grades.csv")
        run_nbgrader(["export", "--db", db, "--exporter", "nbgrader.plugins.CsvExportPlugin"])
        assert os.path.isfile("grades.csv")

        run_nbgrader(["export", "--db", db, "--exporter=nbgrader.tests.apps.files.myexporter.MyExporter", "--to", "foo.txt"])
        assert os.path.isfile("foo.txt")

        run_nbgrader(["export", "--db", db, "--student", "['bar']"])
        assert os.path.isfile("grades.csv")
        with open("grades.csv", "r") as fh:
            contents = fh.readlines()
        assert len(contents) == 3

        run_nbgrader(["export", "--db", db, "--assignment", "['ps1']"])
        assert os.path.isfile("grades.csv")
        with open("grades.csv", "r") as fh:
            contents = fh.readlines()
        assert len(contents) == 3

        run_nbgrader(["export", "--db", db, "--assignment", "['ps1']", "--student", "['foo']"])
        assert os.path.isfile("grades.csv")
        with open("grades.csv", "r") as fh:
            contents = fh.readlines()
        assert len(contents) == 2

    def test_export_late_penalty_after_manual_grading(self, db, course_dir):
        """Is the penalty computed from the score after manual grading?"""
        run_nbgrader(["db", "assignment", "add", "ps1", "--db", db, "--duedate",
                      "2015-02-02 14:58:23.948203 America/Los_Angeles"])
        run_nbgrader(["db", "student", "add", "bar", "--db", db])
        with open("nbgrader_config.py", "a") as fh:
            fh.write("c.LateSubmissionPlugin.penalty_method = 'zero'")

        self._copy_file(join("files", "submitted-unchanged.ipynb"), join(course_dir, "source", "ps1", "p1.ipynb"))
        run_nbgrader(["generate_assignment", "ps1", "--db", db])

        # 1h late
        self._copy_file(join("files", "submitted-changed.ipynb"), join(course_dir, "submitted", "bar", "ps1", "p1.ipynb"))
        self._make_file(join(course_dir, "submitted", "bar", "ps1", "timestamp.txt"), "2015-02-02 15:58:23.948203 America/Los_Angeles")
        run_nbgrader(["autograde", "ps1", "--db", db])

        # a grader now assigns the manual grades
        with Gradebook(db) as gb:
            nb = gb.find_submission_notebook("p1", "ps1", "bar")
            auto_score = nb.score
            for grade in nb.grades:
                if grade.needs_manual_grade:
                    grade.manual_score = grade.max_score
                    grade.needs_manual_grade = False
            gb.db.commit()
            gb.db.expire_all()
            assert gb.find_submission_notebook("p1", "ps1", "bar").score > auto_score

        run_nbgrader(["export", "--db", db])
        with open("grades.csv", "r") as fh:
            lines = [l.strip().split(",") for l in fh.readlines()]
        header, row = lines[0], lines[1]
        record = dict(zip(header, row))
        assert float(record["raw_score"]) > auto_score
        # the 'zero' method: the penalty is the whole (current) score
        assert float(record["late_submission_penalty"]) == float(record["raw_score"])
        assert float(record["score"]) == 0.0
