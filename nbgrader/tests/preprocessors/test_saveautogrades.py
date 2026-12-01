import pytest

from nbformat.v4 import new_notebook, new_output

from ...preprocessors import SaveCells, SaveAutoGrades
from ...api import Gradebook
from ...utils import compute_checksum
from .base import BaseTestPreprocessor
from .. import (
    create_grade_cell, create_grade_and_solution_cell, create_solution_cell)


@pytest.fixture
def preprocessors():
    return (SaveCells(), SaveAutoGrades())


@pytest.fixture
def gradebook(request, db):
    gb = Gradebook(db)
    gb.add_assignment("ps0")
    gb.add_student("bar")

    def fin():
        gb.close()
    request.addfinalizer(fin)

    return gb


@pytest.fixture
def resources(db):
    return {
        "nbgrader": {
            "db_url": db,
            "assignment": "ps0",
            "notebook": "test",
            "student": "bar"
        }
    }


class TestSaveAutoGrades(BaseTestPreprocessor):

    def test_grade_correct_code(self, preprocessors, gradebook, resources):
        """Is a passing code cell correctly graded?"""
        cell = create_grade_cell("hello", "code", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        preprocessors[1].preprocess(nb, resources)

        grade_cell = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade_cell.score == 1
        assert grade_cell.max_score == 1
        assert grade_cell.auto_score == 1
        assert grade_cell.manual_score == None
        assert not grade_cell.needs_manual_grade

    def test_grade_incorrect_code(self, preprocessors, gradebook, resources):
        """Is a failing code cell correctly graded?"""
        cell = create_grade_cell("hello", "code", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        cell.outputs = [new_output('error', ename="NotImplementedError", evalue="", traceback=["error"])]
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        preprocessors[1].preprocess(nb, resources)

        grade_cell = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade_cell.score == 0
        assert grade_cell.max_score == 1
        assert grade_cell.auto_score == 0
        assert grade_cell.manual_score == None
        assert not grade_cell.needs_manual_grade

    def test_grade_unchanged_markdown(self, preprocessors, gradebook, resources):
        """Is an unchanged markdown cell correctly graded?"""
        cell = create_grade_and_solution_cell("hello", "markdown", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        preprocessors[1].preprocess(nb, resources)

        grade_cell = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade_cell.score == 0
        assert grade_cell.max_score == 1
        assert grade_cell.auto_score == 0
        assert grade_cell.manual_score == None
        assert not grade_cell.needs_manual_grade

    def test_grade_changed_markdown(self, preprocessors, gradebook, resources):
        """Is a changed markdown cell correctly graded?"""
        cell = create_grade_and_solution_cell("hello", "markdown", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        cell.source = "hello!"
        preprocessors[1].preprocess(nb, resources)

        grade_cell = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade_cell.score == 0
        assert grade_cell.max_score == 1
        assert grade_cell.auto_score == None
        assert grade_cell.manual_score == None
        assert grade_cell.needs_manual_grade

    def test_comment_unchanged_code(self, preprocessors, gradebook, resources):
        """Is an unchanged code cell given the correct comment?"""
        cell = create_solution_cell("hello", "code", "foo")
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        preprocessors[1].preprocess(nb, resources)

        comment = gradebook.find_comment("foo", "test", "ps0", "bar")
        assert comment.auto_comment == "No response."

    def test_comment_changed_code(self, preprocessors, gradebook, resources):
        """Is a changed code cell given the correct comment?"""
        cell = create_solution_cell("hello", "code", "foo")
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        cell.source = "hello!"
        preprocessors[1].preprocess(nb, resources)

        comment = gradebook.find_comment("foo", "test", "ps0", "bar")
        assert comment.auto_comment is None

    def test_comment_unchanged_markdown(self, preprocessors, gradebook, resources):
        """Is an unchanged markdown cell given the correct comment?"""
        cell = create_grade_and_solution_cell("hello", "markdown", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        preprocessors[1].preprocess(nb, resources)

        comment = gradebook.find_comment("foo", "test", "ps0", "bar")
        assert comment.auto_comment == "No response."

    def test_comment_changed_markdown(self, preprocessors, gradebook, resources):
        """Is a changed markdown cell given the correct comment?"""
        cell = create_grade_and_solution_cell("hello", "markdown", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        cell.source = "hello!"
        preprocessors[1].preprocess(nb, resources)

        comment = gradebook.find_comment("foo", "test", "ps0", "bar")
        assert comment.auto_comment is None

    def test_grade_existing_manual_grade(self, preprocessors, gradebook, resources):
        """Is a failing code cell correctly graded?"""
        cell = create_grade_and_solution_cell("hello", "markdown", "foo", 1)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        cell.source = "hello!"
        preprocessors[1].preprocess(nb, resources)

        grade_cell = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade_cell.score == 0
        assert grade_cell.max_score == 1
        assert grade_cell.auto_score == None
        assert grade_cell.manual_score == None
        assert grade_cell.needs_manual_grade

        grade_cell.manual_score = 1
        grade_cell.needs_manual_grade = False
        gradebook.db.commit()

        preprocessors[1].preprocess(nb, resources)

        grade_cell = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade_cell.score == 1
        assert grade_cell.max_score == 1
        assert grade_cell.auto_score == None
        assert grade_cell.manual_score == 1
        assert grade_cell.needs_manual_grade

    def test_grade_existing_auto_comment(self, preprocessors, gradebook, resources):
        """Is a failing code cell correctly graded?"""
        cell = create_grade_and_solution_cell("hello", "markdown", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        preprocessors[1].preprocess(nb, resources)

        comment = gradebook.find_comment("foo", "test", "ps0", "bar")
        assert comment.auto_comment == "No response."

        nb.cells[-1].source = 'goodbye'
        preprocessors[1].preprocess(nb, resources)

        gradebook.db.refresh(comment)
        assert comment.auto_comment is None

    def test_duplicated_answer_cell_needs_review(self, preprocessors, gradebook, resources):
        """Is a submission with a pasted copy of an answer cell flagged for review?"""
        cell = create_grade_and_solution_cell("hello", "markdown", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        cell.metadata['nbgrader_duplicates'] = {'copies': 2, 'ambiguous': False}
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        nb, _ = preprocessors[1].preprocess(nb, resources)

        grade = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade.needs_manual_grade
        comment = gradebook.find_comment("foo", "test", "ps0", "bar")
        assert "copied 2 time(s)" in comment.auto_comment
        assert gradebook.find_submission_notebook("test", "ps0", "bar").flagged
        # the marker must not leak into the autograded notebook
        assert 'nbgrader_duplicates' not in nb.cells[0].metadata

    def test_duplicated_test_cell_is_not_flagged(self, preprocessors, gradebook, resources):
        """A copy of a test cell (whose content is restored) is harmless."""
        cell = create_grade_cell("hello", "code", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        cell.metadata['nbgrader_duplicates'] = {'copies': 1, 'ambiguous': False}
        nb = new_notebook()
        nb.cells.append(cell)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        nb, _ = preprocessors[1].preprocess(nb, resources)

        assert not gradebook.find_grade("foo", "test", "ps0", "bar").needs_manual_grade
        assert not gradebook.find_submission_notebook("test", "ps0", "bar").flagged
        assert 'nbgrader_duplicates' not in nb.cells[0].metadata

    @pytest.mark.parametrize("text, setting, auto_score, manual", [
        ("np.float64(0.5)", "full", 0.5, False),
        ("False", "full", 0, False),
        ("True", "full", 2, False),
        ("inf", "full", 2, False),
        ("'oops'", "full", 2, False),
        ("'oops'", "zero", 0, False),
        ("'oops'", "manual", None, True),
        ("-1", "manual", None, True),
    ])
    def test_partial_credit_output(self, gradebook, resources, text, setting, auto_score, manual):
        """Are unusual test outputs graded as configured?"""
        from traitlets.config import Config
        savecells = SaveCells()
        saveautogrades = SaveAutoGrades(config=Config({"SaveAutoGrades": {"unparseable_output": setting}}))
        cell = create_grade_cell("hello", "code", "foo", 2)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        cell.outputs = [new_output('execute_result', execution_count=1, data={"text/plain": text})]
        nb = new_notebook()
        nb.cells.append(cell)
        savecells.preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        saveautogrades.preprocess(nb, resources)

        grade = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade.auto_score == auto_score
        assert grade.needs_manual_grade == manual

    @pytest.mark.parametrize("fail_on_stderr, auto_score", [(True, 0), (False, 1)])
    def test_stderr_output(self, gradebook, resources, fail_on_stderr, auto_score):
        """Does output on stderr (e.g. a warning) fail a test cell only if configured?"""
        from traitlets.config import Config
        saveautogrades = SaveAutoGrades(config=Config({"SaveAutoGrades": {"fail_on_stderr": fail_on_stderr}}))
        cell = create_grade_cell("hello", "code", "foo", 1)
        cell.metadata.nbgrader['checksum'] = compute_checksum(cell)
        cell.outputs = [new_output('stream', name='stderr', text="UserWarning: slow\n")]
        nb = new_notebook()
        nb.cells.append(cell)
        SaveCells().preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")
        saveautogrades.preprocess(nb, resources)

        assert gradebook.find_grade("foo", "test", "ps0", "bar").auto_score == auto_score

    def test_whitespace_only_changes_count_as_no_response(self, preprocessors, gradebook, resources):
        """Is a solution cell that only differs from what students got in whitespace unanswered?"""
        stub = create_grade_and_solution_cell("YOUR ANSWER HERE", "markdown", "foo", 2)
        stub.metadata.nbgrader['checksum'] = compute_checksum(stub)
        nb = new_notebook()
        nb.cells.append(stub)
        preprocessors[0].preprocess(nb, resources)  # SaveCells stores the source as students got it
        gradebook.add_submission("ps0", "bar")

        student = new_notebook()
        edited = create_grade_and_solution_cell("YOUR ANSWER HERE  \n\n", "markdown", "foo", 2)
        edited.metadata.nbgrader['checksum'] = stub.metadata.nbgrader['checksum']
        student.cells.append(edited)
        preprocessors[1].preprocess(student, resources)

        grade = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade.auto_score == 0
        assert not grade.needs_manual_grade
        assert gradebook.find_comment("foo", "test", "ps0", "bar").auto_comment == "No response."

    def test_real_answers_still_need_manual_grading(self, preprocessors, gradebook, resources):
        stub = create_grade_and_solution_cell("YOUR ANSWER HERE", "markdown", "foo", 2)
        stub.metadata.nbgrader['checksum'] = compute_checksum(stub)
        nb = new_notebook()
        nb.cells.append(stub)
        preprocessors[0].preprocess(nb, resources)
        gradebook.add_submission("ps0", "bar")

        student = new_notebook()
        answered = create_grade_and_solution_cell("The answer is 42", "markdown", "foo", 2)
        answered.metadata.nbgrader['checksum'] = stub.metadata.nbgrader['checksum']
        student.cells.append(answered)
        preprocessors[1].preprocess(student, resources)

        grade = gradebook.find_grade("foo", "test", "ps0", "bar")
        assert grade.auto_score is None
        assert grade.needs_manual_grade
        assert gradebook.find_comment("foo", "test", "ps0", "bar").auto_comment is None
