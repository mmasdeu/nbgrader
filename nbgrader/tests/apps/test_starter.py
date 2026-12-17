import importlib.util
import os

import nbformat
import pytest

from os.path import join

from ...api import Gradebook
from ...nbgraderformat import MetadataValidator
from ...preprocessors import SplitCells
from ...choice import CHOICE_HEADERS, choice_question
from ...starter import (EXAM_TEMPLATE, TEMPLATE_CHOICES, TEMPLATES, blank_notebook, exam_notebook,
                        new_notebook_from_template, starter_notebook)
from .. import run_nbgrader
from .base import BaseTestApp


class TestStarterNotebooks(BaseTestApp):

    def test_templates(self):
        assert set(TEMPLATES) == {"blank", "starter", "exam", "exam_ca", "ca_tipus", "ca_test", "ca_manual", "ca_buida"}
        assert [name for name, _, _, _ in TEMPLATE_CHOICES] == [
            "ca_tipus", "ca_test", "ca_manual", "ca_buida", "exam_ca", "starter", "exam", "blank"]
        assert blank_notebook().cells == []

    def test_the_kernel_is_chosen_unless_the_template_has_its_own(self):
        nb = new_notebook_from_template("ca_tipus", "sagemath")
        assert nb.metadata.kernelspec == {"name": "sagemath", "language": "sage", "display_name": "SageMath"}
        assert new_notebook_from_template("ca_tipus").metadata.kernelspec.name == "python3"
        assert new_notebook_from_template("exam", "python3").metadata.kernelspec.language == "sage"
        # an installed kernel is described as installed
        specs = {"sagemath": {"spec": {"language": "sage", "display_name": "SageMath 10.9"}}}
        nb = new_notebook_from_template("ca_buida", "sagemath", specs)
        assert nb.metadata.kernelspec.display_name == "SageMath 10.9"
        with pytest.raises(KeyError):
            new_notebook_from_template("ca_buida", "nonexistent")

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


def _builder():
    """tools/make_catalan_templates.py, as a module."""
    path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "tools", "make_catalan_templates.py")
    if not os.path.isfile(path):
        pytest.skip("the tools folder is not here (an installed nbgrader)")
    spec = importlib.util.spec_from_file_location("make_catalan_templates", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CATALAN = ["ca_tipus", "ca_test", "ca_manual", "ca_buida"]


class TestCatalanTemplates(BaseTestApp):
    """The Catalan templates: one of each type of question, a quiz, all graded by hand, and a blank one."""

    def test_the_files_are_those_of_the_script(self, tmp_path):
        builder = _builder()
        builder.OUT = str(tmp_path)
        for make in (builder.blank, builder.every_type, builder.manual, builder.quiz):
            make()
        for name in CATALAN:
            assert nbformat.read(str(tmp_path / (name + ".ipynb")), 4) == TEMPLATES[name](), \
                "run tools/make_catalan_templates.py"

    @pytest.mark.parametrize("name", CATALAN)
    def test_valid(self, name):
        nb = TEMPLATES[name]()
        nbformat.validate(nb)
        MetadataValidator().validate_nb(nb)
        ids = [c.metadata.nbgrader.grade_id for c in nb.cells if "nbgrader" in c.metadata]
        assert len(ids) == len(set(ids))
        split, _ = SplitCells().preprocess(TEMPLATES[name](), {})
        ids = [c.metadata.nbgrader.grade_id for c in split.cells if "nbgrader" in c.metadata]
        assert len(ids) == len(set(ids))
        points = sum(c.metadata.nbgrader.get("points", 0) for c in nb.cells
                     if "nbgrader" in c.metadata and (c.metadata.nbgrader.get("grade") or c.metadata.nbgrader.get("task")))
        assert points == (0 if name == "ca_buida" else 10)
        # Python and SageMath: no ^ for powers in the code
        for cell in nb.cells:
            if cell.cell_type == "code":
                code = [line for line in cell.source.split("\n") if not line.lstrip().startswith("#")]
                assert "^" not in "\n".join(code), cell.source

    def test_the_types(self):
        def types(nb):
            found = set()
            for cell in nb.cells:
                meta = cell.metadata.get("nbgrader", {})
                if meta.get("task"):
                    found.add("task")
                elif meta.get("grade") and meta.get("solution"):
                    if choice_question(cell.source):
                        found.add("choice")
                    elif "AUTOGRADER TESTS" in cell.source:
                        found.add("question")
                    else:
                        found.add("manual-" + cell.cell_type)
                elif meta.get("solution"):
                    found.add("answer")
                elif meta.get("grade"):
                    found.add("tests")
                elif meta.get("locked"):
                    found.add("readonly")
            return found
        assert types(TEMPLATES["ca_tipus"]()) == {
            "readonly", "question", "answer", "tests", "choice", "manual-markdown", "manual-code", "task"}
        assert types(TEMPLATES["ca_manual"]()) == {"manual-markdown", "manual-code", "task"}
        assert types(TEMPLATES["ca_test"]()) == {"choice"}
        assert types(TEMPLATES["ca_buida"]()) == set()

    def test_the_quiz_is_in_catalan(self):
        cells = [c for c in TEMPLATES["ca_test"]().cells if choice_question(c.source)]
        assert len(cells) == 10
        for cell in cells:
            assert cell.source.split("\n")[0] == CHOICE_HEADERS["ca"]
            assert "Assigneu a answer una de les lletres" in cell.source

    def test_generate_and_autograde(self, db, course_dir, monkeypatch):
        """With a Python kernel: the solutions get every autograded point, the notebook as released gets 0 (and
        the tasks and written answers are left to grade by hand), a wrong choice costs 1/(n-1)."""
        run_nbgrader(["db", "assignment", "add", "a", "--db", db])
        for student in ("sol", "blank", "wrong"):
            run_nbgrader(["db", "student", "add", student, "--db", db])
            os.makedirs(join(course_dir, "submitted", student, "a"))
        os.makedirs(join(course_dir, "source", "a"))
        for name in CATALAN:
            nbformat.write(new_notebook_from_template(name, "python3"), join(course_dir, "source", "a", name + ".ipynb"))
        run_nbgrader(["generate_assignment", "a", "--db", db])

        for name in CATALAN:
            released = nbformat.read(join(course_dir, "release", "a", name + ".ipynb"), 4)
            text = "\n".join(c.source for c in released.cells)
            assert "SOLUTION" not in text and "HIDDEN" not in text and "Per al professor" not in text
            nbformat.write(released, join(course_dir, "submitted", "blank", "a", name + ".ipynb"))
            solved, _ = SplitCells().preprocess(TEMPLATES[name](), {})
            for cell in solved.cells:
                cell.source = "\n".join(line for line in cell.source.split("\n") if "SOLUTION" not in line)
            nbformat.write(solved, join(course_dir, "submitted", "sol", "a", name + ".ipynb"))
            for cell in released.cells:
                if "answer = None" in cell.source:
                    right = [line for line in cell.source.split("\n") if line.startswith("#   ")]
                    # D (of four options) is right only in question 4 of the quiz; A (of two) is wrong
                    cell.source = cell.source.replace("answer = None", 'answer = "D"' if len(right) == 4 else 'answer = "A"')
            nbformat.write(released, join(course_dir, "submitted", "wrong", "a", name + ".ipynb"))
        run_nbgrader(["autograde", "a", "--db", db])

        with Gradebook(db) as gb:
            def scores(name, student):
                notebook = gb.find_submission_notebook(name, "a", student)
                return ({g.name: g.auto_score for g in notebook.grades if g.auto_score is not None},
                        {g.name for g in notebook.grades if g.needs_manual_grade})
            auto, manual = scores("ca_tipus", "sol")
            assert auto == {"pregunta-1-tests": 1, "pregunta-2-tests": 3, "pregunta-3-quadrats": 1,
                            "pregunta-3-es-quadrat": 1, "pregunta-4-tests": 1}
            assert manual == {"pregunta-5", "pregunta-6", "pregunta-7"}
            auto, manual = scores("ca_test", "sol")
            assert sum(auto.values()) == 10 and manual == set()
            assert scores("ca_manual", "sol") == ({}, {"pregunta-1", "pregunta-2", "pregunta-3", "pregunta-4"})
            for name in CATALAN:
                auto, _ = scores(name, "blank")
                assert all(score == 0 for score in auto.values())
            auto, _ = scores("ca_test", "wrong")
            # D is wrong in the questions of four options but question 4; A is wrong in question 7 (two options)
            assert auto["pregunta-7-tests"] == -1
            assert sorted(round(score, 6) for name, score in auto.items() if name != "pregunta-7-tests") == \
                [-0.333333] * 8 + [1]


def test_the_kernels_offered_are_those_of_the_server():
    from ...server_extensions.formgrader.apihandlers import _template_kernels

    def spec(language, display):
        return {"spec": {"language": language, "display_name": display}}
    # nb_conda_kernels: no kernel called python3 or sagemath
    kernels, default = _template_kernels({
        "conda-env-sage-py": spec("python", "Python [conda env:sage]"),
        "conda-env-sage-sagemath": spec("sage", "SageMath [conda env:sage]"),
        "julia-1.10": spec("julia", "Julia 1.10")})
    assert [k["name"] for k in kernels] == ["conda-env-sage-sagemath", "conda-env-sage-py"]
    assert default == "conda-env-sage-sagemath"
    kernels, default = _template_kernels({"python3": spec("python", "Python 3"), "sagemath": spec("sage", "SageMath")})
    assert default == "sagemath" and all(k["installed"] for k in kernels)
    kernels, default = _template_kernels({})
    assert default == "sagemath" and not any(k["installed"] for k in kernels)
