"""Collecting from Moodle's zip and worksheet, and giving the grades back (nbgrader.moodle), with the files
that the Campus Virtual of the UAB gives (invented participants)."""
import csv
import io
import os
import zipfile

import nbformat
import nbgrader
import pytest

from datetime import datetime, timezone
from os.path import join
from nbformat.v4 import new_code_cell, new_notebook

from tornado import web
from traitlets.config import Config

from ...api import Gradebook
from ...apps import NbGraderAPI
from ...coursedir import CourseDirectory
from ...server_extensions.formgrader.apihandlers import MoodleHandler
from ...moodle import (
    LANGUAGES, PROFILES, ExistsError, MoodleSheet, ProfileError, SheetError, create_course, describe_course,
    format_grade, valid_course_id,
    parse_moodle_datetime, parse_submission_name)
from ...starter import TEMPLATES, exam_ca_notebook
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

HEADER_CA = [
    "Identificador", "Nom complet", "Número ID", "Estat", "Qualificació", "Qualificació màxima",
    "Es pot canviar la qualificació", "Darrera modificació (tramesa)", "Comentaris de retroacció"]
SUBMITTED_CA = "S'ha tramès per ser qualificat"

#: participant, name, id number, status, when (as Moodle shows it), what the student uploaded
PEOPLE = [
    ("1001", "Anna Puig", "1111111", SUBMITTED_CA, "dimarts, 1 de desembre de 2026, 20:15", "def double(x):\n    return 2 * x"),
    ("1002", "Biel Roca", "2222222", SUBMITTED_CA, "dimecres, 2 de desembre de 2026, 10:30", "def double(x):\n    return 2 * x"),
    ("1003", "Carla Vidal", "3333333", SUBMITTED_CA, "dimarts, 1 de desembre de 2026, 9:00", "def double(x):\n    return 4 if x == 2 else 0"),
    ("1004", "Dani Soler", "4444444", "Sense trametre", "-", None),
    ("1005", "Eva Mas", "5555555", SUBMITTED_CA, "dimarts, 1 de desembre de 2026, 11:00", None),   # submitted, but no file
]


def write_moodle_files(imports_dir, release, header=HEADER_CA, delimiter=","):
    os.makedirs(imports_dir, exist_ok=True)
    with open(join(imports_dir, "tasca.csv"), "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerow(header)
        for participant, name, idnumber, status, when, _ in PEOPLE:
            writer.writerow([f"Participant{participant}", name, idnumber, status, "", "10", "Sí", when, ""])
    with zipfile.ZipFile(join(imports_dir, "tasca.zip"), "w") as z:
        for participant, name, idnumber, status, when, code in PEOPLE:
            if code is None:
                continue
            # a student edits the notebook that was released, and uploads it with any name
            nb = nbformat.read(release, 4)
            nb.cells[0].source = code
            z.writestr(f"{name}_{participant}_assignsubmission_file_la meva resposta.ipynb", nbformat.writes(nb))


@pytest.fixture
def course(db, course_dir):
    """A course with the assignment generated, as it would be before the submissions arrive."""
    run_nbgrader(["db", "assignment", "add", "tasca", "--db", db, "--duedate", "2026-12-01 23:59:00 Europe/Madrid"])
    with open("nbgrader_config.py", "a") as fh:
        fh.write("c.LateSubmissionPlugin.penalty_method = 'percent_per_day'\n")
        fh.write("c.LateSubmissionPlugin.penalty_percent = 10\n")
    source = new_notebook(cells=[new_code_cell(SOURCE, metadata={"nbgrader": {
        "schema_version": 3, "grade_id": "double", "solution": True, "grade": True, "locked": False, "points": 10}})])
    source.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
    os.makedirs(join(course_dir, "source", "tasca"))
    nbformat.write(source, join(course_dir, "source", "tasca", "p1.ipynb"))
    run_nbgrader(["generate_assignment", "tasca", "--db", db])
    write_moodle_files(join(course_dir, "imports"), join(course_dir, "release", "tasca", "p1.ipynb"))
    return course_dir


class TestMoodleWorkflow(BaseTestApp):

    def test_collect_autograde_export(self, db, course):
        # ---- collect
        run_nbgrader(["moodle_collect", "tasca", "--db", db, "--timestamps=sheet"])
        for niu in ("1111111", "2222222", "3333333"):
            # the notebook is p1.ipynb, the only notebook of the assignment, whatever the student called it
            assert os.path.isfile(join(course, "submitted", niu, "tasca", "p1.ipynb")), niu
        assert not os.path.exists(join(course, "submitted", "4444444"))     # did not submit
        assert not os.path.exists(join(course, "submitted", "5555555"))     # submitted, but the file is missing

        # the times (Moodle shows them in the time zone of the instructor); nbgrader keeps them in UTC
        with open(join(course, "submitted", "2222222", "tasca", "timestamp.txt")) as f:
            assert datetime.fromisoformat(f.read().strip()) == datetime(2026, 12, 2, 9, 30)

        # everybody of the worksheet is a student, with the name of Moodle
        with Gradebook(db) as gb:
            assert {s.id for s in gb.students} == {"1111111", "2222222", "3333333", "4444444", "5555555"}
            assert gb.find_student("1111111").first_name == "Anna Puig"

        # ---- autograde and feedback
        run_nbgrader(["autograde", "tasca", "--db", db])
        run_nbgrader(["generate_feedback", "tasca", "--db", db])

        # ---- export: the grade is the score after the late penalty
        run_nbgrader(["moodle_export", "tasca", "--db", db])
        with open(join(course, "exports", "tasca.csv"), encoding="utf-8", newline="") as f:
            rows = {r["Número ID"]: r for r in csv.DictReader(f)}
        assert set(rows) == {"1111111", "2222222", "3333333"}               # those with a submission
        assert rows["1111111"]["Qualificació"] == "10"                       # on time
        assert rows["2222222"]["Qualificació"] == "9"                        # a day late: 10 % of 10
        assert rows["3333333"]["Qualificació"] == "0"                        # fails the hidden test
        assert rows["1111111"]["Qualificació màxima"] == "10"
        assert rows["1111111"]["Nom complet"] == "Anna Puig"                 # the other columns are kept

        # ---- the feedback, in the folders that Moodle wants
        with zipfile.ZipFile(join(course, "exports", "tasca_feedback.zip")) as z:
            names = sorted(z.namelist())
        assert names == [
            "Anna Puig_1001_assignsubmission_file_/p1.html",
            "Biel Roca_1002_assignsubmission_file_/p1.html",
            "Carla Vidal_1003_assignsubmission_file_/p1.html",
        ]

    def test_no_late_penalty_without_times(self, db, course):
        """By default the times of the worksheet are not used: nothing is late."""
        run_nbgrader(["moodle_collect", "tasca", "--db", db])
        assert not os.path.exists(join(course, "submitted", "2222222", "tasca", "timestamp.txt"))
        run_nbgrader(["autograde", "tasca", "--db", db])
        run_nbgrader(["moodle_export", "tasca", "--db", db, "--MoodleExportPlugin.feedback=False"])
        with open(join(course, "exports", "tasca.csv"), encoding="utf-8", newline="") as f:
            assert {r["Número ID"]: r["Qualificació"] for r in csv.DictReader(f)}["2222222"] == "10"
        assert not os.path.exists(join(course, "exports", "tasca_feedback.zip"))

    def test_decimal_comma(self, db, course):
        run_nbgrader(["moodle_collect", "tasca", "--db", db, "--timestamps=sheet"])
        run_nbgrader(["autograde", "tasca", "--db", db])
        run_nbgrader(["moodle_export", "tasca", "--db", db, "--decimal=,", "--MoodleExportPlugin.feedback=False"])
        with open(join(course, "exports", "tasca.csv"), encoding="utf-8", newline="") as f:
            grades = {r["Número ID"]: r["Qualificació"] for r in csv.DictReader(f)}
        assert grades["2222222"] == "9"

    def test_missing_files_are_explained(self, db, course):
        os.remove(join(course, "imports", "tasca.zip"))
        out = run_nbgrader(["moodle_collect", "tasca", "--db", db], retcode=1)
        assert "imports/" in out and "tasca.zip" in out


    def test_collecting_again(self, db, course, monkeypatch):
        """Importing again, for example when a student has submitted again, replaces the earlier collection."""
        run_nbgrader(["moodle_collect", "tasca", "--db", db])
        run_nbgrader(["autograde", "tasca", "--db", db])
        with Gradebook(db) as gb:
            assert gb.find_submission("tasca", "3333333").score == 0

        # Moodle now gives another submission of Carla's: the right one
        people = [p[:5] + ("def double(x):\n    return 2 * x",) if p[1] == "Carla Vidal" else p for p in PEOPLE]
        monkeypatch.setattr("nbgrader.tests.apps.test_moodle.PEOPLE", people)
        write_moodle_files(join(course, "imports"), join(course, "release", "tasca", "p1.ipynb"))
        run_nbgrader(["moodle_collect", "tasca", "--db", db])
        assert sorted(os.listdir(join(course, "submitted"))) == ["1111111", "2222222", "3333333"]
        run_nbgrader(["autograde", "tasca", "--db", db, "--force"])
        with Gradebook(db) as gb:
            assert gb.find_submission("tasca", "3333333").score == 10

    @pytest.mark.parametrize("extra", [[], ["--timestamps=sheet"]])
    def test_a_student_with_two_notebooks(self, db, course, extra):
        """The most recent upload is the submission (by the date in the zip, not by the name of the file), and
        it does not stop the collection of the others."""
        release = nbformat.read(join(course, "release", "tasca", "p1.ipynb"), 4)

        def notebook(code):
            release.cells[0].source = code
            return nbformat.writes(release)

        zip_path = join(course, "imports", "tasca.zip")
        with zipfile.ZipFile(zip_path, "a") as z:
            # Anna's second upload is the newest, and its name sorts first; the third one is older than that
            # (and the first, the original of the worksheet, is the oldest of the three)
            newer = zipfile.ZipInfo("Anna Puig_1001_assignsubmission_file_a.ipynb", (2030, 1, 1, 22, 0, 0))
            older = zipfile.ZipInfo("Anna Puig_1001_assignsubmission_file_z.ipynb", (2029, 1, 1, 18, 0, 0))
            z.writestr(newer, notebook("def double(x):\n    return 'newest'"))
            z.writestr(older, notebook("def double(x):\n    return 'older'"))
        out = run_nbgrader(["moodle_collect", "tasca", "--db", db] + extra)
        assert "uploaded 3 notebooks" in out and "'a.ipynb'" in out
        with open(join(course, "submitted", "1111111", "tasca", "p1.ipynb")) as f:
            assert "newest" in f.read()
        # the others are collected as usual
        assert sorted(os.listdir(join(course, "submitted"))) == ["1111111", "2222222", "3333333"]

    def test_api(self, db, course):
        """The formgrader uses the commands through the API."""
        config = Config()
        config.CourseDirectory.course_id = "abc101"
        config.CourseDirectory.root = course
        config.CourseDirectory.db_url = db
        api = NbGraderAPI(CourseDirectory(config=config), config=config)

        result = api.moodle_collect("tasca", timestamps="sheet", timezone="Europe/Madrid")
        assert result["success"], result.get("error")
        assert "3 submissions collected" in result["log"]
        assert os.path.isfile(join(course, "submitted", "2222222", "tasca", "timestamp.txt"))

        # the other time zone changes the times
        api.moodle_collect("tasca", timestamps="sheet", timezone="UTC")
        with open(join(course, "submitted", "2222222", "tasca", "timestamp.txt")) as f:
            assert datetime.fromisoformat(f.read().strip()) == datetime(2026, 12, 2, 10, 30)

        assert api.autograde("tasca", "1111111")["success"]
        assert api.autograde("tasca", "3333333")["success"]
        result = api.moodle_export("tasca")
        assert result["success"], result.get("error")
        with open(join(course, "exports", "tasca.csv"), encoding="utf-8", newline="") as f:
            assert {r["Número ID"]: r["Qualificació"] for r in csv.DictReader(f)} == {"1111111": "10", "3333333": "0"}

        # the formgrader generates the feedback itself before exporting, so that it is that of the final grades
        assert not os.path.exists(join(course, "feedback", "1111111"))
        result = api.moodle_export("tasca", generate_feedback=True)
        assert result["success"], result.get("error")
        with zipfile.ZipFile(join(course, "exports", "tasca_feedback.zip")) as z:
            assert sorted(z.namelist()) == [
                "Anna Puig_1001_assignsubmission_file_/p1.html", "Carla Vidal_1003_assignsubmission_file_/p1.html"]

        # without the files, the error is explained and nothing is raised
        os.remove(join(course, "imports", "tasca.zip"))
        result = api.moodle_collect("tasca")
        assert not result["success"] and "tasca.zip" in result.get("error", "") + result.get("log", "")


class TestHandlerChecks:
    """What the endpoints of the formgrader refuse (no server is needed)."""

    class Fake:
        def __init__(self, enabled):
            self.settings = {"nbgrader_formgrader": type("Formgrader", (), {"moodle_enabled": lambda self: enabled})()}

    def test_not_enabled(self):
        with pytest.raises(web.HTTPError) as e:
            MoodleHandler.check_moodle(self.Fake(False), "tasca")
        assert e.value.status_code == 404

    @pytest.mark.parametrize("name", ["", "../x", "a/b", ".hidden", "..", "a\\b"])
    def test_names_are_not_paths(self, name):
        with pytest.raises(web.HTTPError) as e:
            MoodleHandler.check_moodle(self.Fake(True), name)
        assert e.value.status_code == 400

    def test_a_name_is_fine(self):
        assert MoodleHandler.check_moodle(self.Fake(True), "Tasca 1") == "Tasca 1"


class TestSheet:

    def _write(self, tmp_path, header, rows):
        path = tmp_path / "w.csv"
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        return str(path)

    @pytest.mark.parametrize("language", ["ca", "es", "en"])
    def test_languages(self, tmp_path, language):
        n = LANGUAGES[language]
        header = [n["identifier"], n["fullname"], n["idnumber"], n["status"], n["grade"], n["max_grade"], n["modified"]]
        path = self._write(tmp_path, header, [
            ["Participant7", "Anna Puig", "1111111@uab.cat", n["submitted"] + " - 2 days late", "", "10", "x"],
            ["Participant8", "Biel Roca", "2222222", "-", "", "10", "-"]])
        sheet = MoodleSheet(path)
        assert sheet.language == language
        first, second = sheet.rows
        assert (first.participant, first.student_id, first.submitted) == ("7", "1111111", True)
        assert (second.student_id, second.submitted) == ("2222222", False)
        assert sheet.by_participant()["8"].fullname == "Biel Roca"

    def test_unknown_columns_are_explained(self, tmp_path):
        path = self._write(tmp_path, ["Foo", "Bar"], [["1", "2"]])
        with pytest.raises(SheetError) as e:
            MoodleSheet(path)
        assert "column_names" in str(e.value) and "'Foo'" in str(e.value)

    def test_column_names_can_be_given(self, tmp_path):
        header = ["Id", "Nom complet", "Matrícula", "Estat", "Qualificació", "Qualificació màxima"]
        path = self._write(tmp_path, header, [["Participant1", "Anna", "1234567", "S'ha tramès", "", "10"]])
        sheet = MoodleSheet(path, column_names={"identifier": "Id", "idnumber": "Matrícula"})
        assert sheet.rows[0].student_id == "1234567" and sheet.rows[0].participant == "1"


class TestNamesAndDates:

    def test_submission_names(self):
        assert parse_submission_name("/x/Anna Puig_1001_assignsubmission_file_a b.ipynb") == ("Anna Puig", "1001", "a b.ipynb")
        # accents, apostrophes and underscores in the name
        assert parse_submission_name("Núria d'Ors_Pla_22_assignsubmission_file_x.ipynb")[:2] == ("Núria d'Ors_Pla", "22")
        # "download in folders"
        assert parse_submission_name("/x/Anna Puig_1001_assignsubmission_file_/work.ipynb") == ("Anna Puig", "1001", "work.ipynb")
        assert parse_submission_name("/x/readme.txt") is None

    @pytest.mark.parametrize("text, expected", [
        ("dimecres, 2 de desembre de 2026, 10:30", datetime(2026, 12, 2, 9, 30)),
        ("dijous, 1 d'octubre de 2026, 9:05", datetime(2026, 10, 1, 7, 5)),        # summer time: UTC+2
        ("lunes, 5 de diciembre de 2022, 10:30", datetime(2022, 12, 5, 9, 30)),
        ("Monday, 5 December 2022, 10:30 AM", datetime(2022, 12, 5, 9, 30)),
        ("Monday, 5 December 2022, 10:30 PM", datetime(2022, 12, 5, 21, 30)),
        ("Friday, 12 August 2022, 12:05 AM", datetime(2022, 8, 11, 22, 5)),
        ("05/12/2022 10:30", datetime(2022, 12, 5, 9, 30)),
        ("2022-12-05 10:30:15", datetime(2022, 12, 5, 9, 30, 15)),
    ])
    def test_dates(self, text, expected):
        assert parse_moodle_datetime(text, "Europe/Madrid") == expected.replace(tzinfo=timezone.utc)

    @pytest.mark.parametrize("text", ["", "-", "ahir", "5 de foo de 2022, 10:30", None])
    def test_unreadable_dates(self, text):
        assert parse_moodle_datetime(text) is None

    def test_other_time_zone(self):
        assert parse_moodle_datetime("2022-12-05 10:30", "UTC") == datetime(2022, 12, 5, 10, 30, tzinfo=timezone.utc)

    def test_grades(self):
        assert format_grade(10.0) == "10" and format_grade(7.75) == "7.75" and format_grade(7.5, ",") == "7,5"
        assert format_grade(1 / 3) == "0.33" and format_grade(0.0) == "0"


class TestInit(BaseTestApp):
    """``nbgrader moodle_init`` and the Catalan exam."""

    @pytest.mark.parametrize("language", sorted(PROFILES))
    def test_course(self, tmp_path, language):
        course = tmp_path / "Algebra"
        written = create_course(str(course), language)
        assert {os.path.basename(p) for p in written} == {"nbgrader_config.py", "header.ipynb", "README.md"}
        assert (course / "imports").is_dir()

        # the configuration can be read, and has what the UAB uses
        namespace = {"get_config": Config}
        exec((course / "nbgrader_config.py").read_text(encoding="utf-8"), namespace)
        c = namespace["c"]
        assert c.CourseDirectory.course_id == "Algebra"
        assert c.IncludeHeaderFooter.header == "source/header.ipynb"
        assert c.FormgradeExtension.moodle is True
        assert set(c.ClearSolutions.code_stub) == {"sage", "python"}
        assert c.ClearSolutions.text_stub == PROFILES[language]["text_stub"]

        header = nbformat.read(str(course / "source" / "header.ipynb"), 4)
        nbformat.validate(header)
        assert [cell.cell_type for cell in header.cells] == ["markdown", "code", "markdown"]
        assert "NIU" in header.cells[1].source or "STUDENT_ID" in header.cells[1].source
        assert (course / "README.md").read_text(encoding="utf-8").startswith("# ")

    def test_catalan_is_the_default_and_is_the_uab_header(self, tmp_path):
        create_course(str(tmp_path / "c"))
        header = nbformat.read(str(tmp_path / "c" / "source" / "header.ipynb"), 4)
        assert header.cells[1].source == 'NOM = ""\nCOGNOMS = ""\nNIU = "" # (7 dígits)'
        assert header.cells[0].source.startswith("Abans d'entregar")

    def test_nothing_is_deleted(self, tmp_path):
        course = tmp_path / "c"
        create_course(str(course), "ca", course_id="uno")
        (course / "source" / "work").mkdir()
        (course / "source" / "work" / "mine.ipynb").write_text("{}")
        before = (course / "nbgrader_config.py").read_text(encoding="utf-8")
        with pytest.raises(ProfileError) as e:
            create_course(str(course), "es")
        assert "--force" in str(e.value)
        assert (course / "nbgrader_config.py").read_text(encoding="utf-8") == before      # untouched
        create_course(str(course), "es", course_id="dos", force=True)
        assert "course_id = 'dos'" in (course / "nbgrader_config.py").read_text(encoding="utf-8")
        assert (course / "source" / "work" / "mine.ipynb").read_text() == "{}"            # still there

    def test_the_course_name_cannot_inject_code(self, tmp_path):
        """The name ends up in a Python file (and the setup can be asked from the browser)."""
        for name in ['a"; import os; os.system("x") #', "a\nb", "x" * 65, "a/b", "a'b"]:
            assert not valid_course_id(name), name
            with pytest.raises(ProfileError):
                create_course(str(tmp_path / "c"), "ca", course_id=name)
        assert not (tmp_path / "c").exists()
        for name in ["Àlgebra Lineal 1", "MAT-101_2026", "a.b"]:
            assert valid_course_id(name)
        create_course(str(tmp_path / "ok"), "ca", course_id="Àlgebra Lineal")
        namespace = {"get_config": Config}
        exec((tmp_path / "ok" / "nbgrader_config.py").read_text(encoding="utf-8"), namespace)
        assert namespace["c"].CourseDirectory.course_id == "Àlgebra Lineal"

    def test_what_is_in_the_folder(self, tmp_path):
        info = describe_course(str(tmp_path))
        assert info["root"] == str(tmp_path) and info["course_id"] == tmp_path.name
        assert not info["config_exists"] and not info["header_exists"] and not info["moodle_configured"]
        assert set(info["languages"]) == {"ca", "es", "en"}
        create_course(str(tmp_path), "en")
        info = describe_course(str(tmp_path))
        assert info["config_exists"] and info["header_exists"] and info["moodle_configured"]
        with pytest.raises(ExistsError):          # the one that the browser shows as "already there"
            create_course(str(tmp_path), "en")

    def test_the_message_names_the_files(self, tmp_path):
        create_course(str(tmp_path), "ca")
        with pytest.raises(ExistsError) as both:
            create_course(str(tmp_path), "ca")
        assert both.value.files == ["nbgrader_config.py", os.path.join("source", "header.ipynb")]
        assert "exist already" in str(both.value) and "exists already" not in str(both.value)
        (tmp_path / "source" / "header.ipynb").unlink()
        with pytest.raises(ExistsError) as one:
            create_course(str(tmp_path), "ca")
        assert one.value.files == ["nbgrader_config.py"] and "exists already" in str(one.value)

    def test_unknown_language(self, tmp_path):
        with pytest.raises(ProfileError):
            create_course(str(tmp_path / "c"), "fr")

    def test_command(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        out = run_nbgrader(["moodle_init", "Curs", "--language=en", "--course-id=abc101"])
        assert "Wrote" in out
        assert "course_id = 'abc101'" in (tmp_path / "Curs" / "nbgrader_config.py").read_text(encoding="utf-8")
        run_nbgrader(["moodle_init", "Curs"], retcode=1)
        run_nbgrader(["moodle_init"], retcode=1)

    # ----------------------------------------------------------------- the Catalan exam
    def test_catalan_exam(self):
        nb = exam_ca_notebook()
        nbformat.validate(nb)
        assert "exam_ca" in TEMPLATES
        questions = [c for c in nb.cells if "AUTOGRADER TESTS" in c.source]
        assert len(questions) == 6 and len(nb.cells) == 15           # no header: it comes from source/header.ipynb
        text = "\n".join(c.source for c in nb.cells)
        assert "Problema 1" in text and "Compta1" in text and "Diadic" in text    # as the instructor wrote it
        assert "Count1" not in text and "Dyadic" not in text
        points = sum(c.metadata.nbgrader.points for c in nb.cells if c.metadata.get("nbgrader", {}).get("grade"))
        assert points == 10
        # the corrections of the English exam: the partial credit of 1a is reachable, 1b checks E
        first, second = questions[0].source, questions[1].source
        assert "assert D[2]" not in first and "ans = 0.0" in first
        assert "E == _Ebona" in second and "D ==" not in second.split("### AUTOGRADER TESTS")[1]
        # and the statement of problem 3 agrees with its examples
        assert "començant per l'última lletra" in text

    def test_catalan_exam_in_a_uab_course(self, db, course_dir, monkeypatch):
        """With the header of the course, it gives the 24 cells of the exam of the instructor."""
        # the tools that nbgrader starts (alembic) must find this version of nbgrader from the folder of the course
        monkeypatch.setenv("PYTHONPATH", os.path.dirname(os.path.dirname(nbgrader.__file__)))
        create_course(course_dir, "ca")
        os.makedirs(join(course_dir, "source", "ExGen"))
        nbformat.write(exam_ca_notebook(), join(course_dir, "source", "ExGen", "examen.ipynb"))
        monkeypatch.chdir(course_dir)
        run_nbgrader(["db", "assignment", "add", "ExGen", "--db", db])
        run_nbgrader(["generate_assignment", "ExGen", "--db", db])
        released = nbformat.read(join(course_dir, "release", "ExGen", "examen.ipynb"), 4)
        assert len(released.cells) == 24                       # 3 of the header, 6 questions in two cells...
        assert released.cells[1].source.startswith("NOM")
        stubs = [c.source for c in released.cells if c.metadata.get("nbgrader", {}).get("solution")]
        assert len(stubs) == 7 and all("ESCRIVIU EL CODI AQUÍ" in s for s in stubs)
        assert "BEGIN HIDDEN" not in "\n".join(c.source for c in released.cells)


class TestCompleteCourse:
    """A course with a configuration already gets what Moodle needs from the guide of the formgrader, without
    anything being replaced (see nbgrader.moodle.profile.complete_course)."""

    def _load(self, path):
        from traitlets.config.loader import PyFileConfigLoader
        return PyFileConfigLoader("nbgrader_config.py", path=str(path)).load_config()

    def test_adds_the_header_stubs_and_guide(self, tmp_path):
        from ...distribution import write_options
        from ...moodle.profile import complete_course, has_header
        config_path = tmp_path / "nbgrader_config.py"
        config_path.write_text("c = get_config()\nc.CourseDirectory.course_id = 'old'\n")
        assert not has_header(str(tmp_path), self._load(tmp_path))
        written, options = complete_course(str(tmp_path), "es", self._load(tmp_path))
        assert sorted(os.path.relpath(p, str(tmp_path)) for p in written) == ["README.md", join("source", "header.ipynb")]
        assert options["IncludeHeaderFooter.header"] == "source/header.ipynb"
        assert options["ClearSolutions.text_stub"] == PROFILES["es"]["text_stub"]
        assert options["ClearSolutions.code_stub"]["sage"] == PROFILES["es"]["code_stub"]
        assert options["ExamSubmit.language"] == "es"
        header = nbformat.read(str(tmp_path / "source" / "header.ipynb"), 4)
        assert "NIU" in header.cells[1].source
        write_options(str(config_path), options)
        config = self._load(tmp_path)
        assert config.CourseDirectory.course_id == "old" and has_header(str(tmp_path), config)
        # a second time nothing is added
        assert complete_course(str(tmp_path), "es", config) == ([], {})

    def test_nothing_is_replaced(self, tmp_path):
        from ...moodle.profile import complete_course
        (tmp_path / "source").mkdir()
        (tmp_path / "source" / "header.ipynb").write_text("mine")
        (tmp_path / "README.md").write_text("mine")
        (tmp_path / "nbgrader_config.py").write_text(
            "c = get_config()\nc.ClearSolutions.text_stub = 'MINE'\nc.ExamSubmit.language = 'en'\n")
        written, options = complete_course(str(tmp_path), "ca", self._load(tmp_path))
        assert written == []
        assert (tmp_path / "source" / "header.ipynb").read_text() == "mine"
        assert (tmp_path / "README.md").read_text() == "mine"
        # the existing header file is used; the options set already are kept
        assert options["IncludeHeaderFooter.header"] == "source/header.ipynb"
        assert "ClearSolutions.text_stub" not in options and "ExamSubmit.language" not in options
        assert "ClearSolutions.code_stub" in options
        # a header configured elsewhere is kept
        (tmp_path / "nbgrader_config.py").write_text("c = get_config()\nc.IncludeHeaderFooter.header = 'other.ipynb'\n")
        _, options = complete_course(str(tmp_path), "ca", self._load(tmp_path))
        assert "IncludeHeaderFooter.header" not in options
        with pytest.raises(ProfileError):
            complete_course(str(tmp_path), "fr", self._load(tmp_path))
