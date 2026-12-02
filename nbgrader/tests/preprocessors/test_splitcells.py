import pytest

from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from ...preprocessors import SplitCells
from .base import BaseTestPreprocessor
from .. import create_grade_and_solution_cell, create_grade_cell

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
    "### END HIDDEN TESTS\n")


@pytest.fixture
def preprocessor():
    return SplitCells()


def _cell(source=SOURCE, grade_id="q1", points=3):
    cell = create_grade_and_solution_cell(source, "code", grade_id, points)
    cell["id"] = "cellid1"
    return cell


class TestSplitCells(BaseTestPreprocessor):

    def test_split_into_an_answer_and_its_tests(self, preprocessor):
        nb = new_notebook(cells=[new_markdown_cell("intro"), _cell(), new_markdown_cell("outro")])
        nb, _ = preprocessor.preprocess(nb, {})
        assert [c.cell_type for c in nb.cells] == ["markdown", "code", "code", "markdown"]
        answer, tests = nb.cells[1], nb.cells[2]

        assert answer.source == "def double(x):\n    ### BEGIN SOLUTION\n    return 2 * x\n    ### END SOLUTION"
        assert answer.metadata.nbgrader == {
            "schema_version": 3, "grade_id": "q1", "solution": True, "grade": False, "locked": False}
        assert answer["id"] == "cellid1"

        assert tests.source == (
            "assert double(2) == 4\n### BEGIN HIDDEN TESTS\nassert double(-1) == -2\n### END HIDDEN TESTS")
        assert tests.metadata.nbgrader == {
            "schema_version": 3, "grade_id": "q1-tests", "solution": False, "grade": True,
            "locked": True, "points": 3}
        assert tests["id"] == "cellid1-tests"

    def test_cells_without_the_delimiter_are_left_alone(self, preprocessor):
        manual = create_grade_and_solution_cell("print(1)", "code", "q2", 2)
        markdown = create_grade_and_solution_cell("### AUTOGRADER TESTS\ntext", "markdown", "q3", 2)
        ordinary = new_code_cell("### AUTOGRADER TESTS\nassert True")
        tests = create_grade_cell("### AUTOGRADER TESTS\nassert True", "code", "q4", 1)
        nb = new_notebook(cells=[manual, markdown, ordinary, tests])
        nb, _ = preprocessor.preprocess(nb, {})
        assert len(nb.cells) == 4

    def test_no_tests(self, preprocessor):
        nb = new_notebook(cells=[_cell("x = 1\n### AUTOGRADER TESTS\n\n")])
        with pytest.raises(RuntimeError):
            preprocessor.preprocess(nb, {})

    def test_the_id_of_the_tests_is_free(self, preprocessor):
        other = create_grade_cell("assert True", "code", "q1-tests", 1)
        nb = new_notebook(cells=[_cell(), other])
        with pytest.raises(RuntimeError):
            preprocessor.preprocess(nb, {})

    def test_another_delimiter(self):
        preprocessor = SplitCells()
        preprocessor.tests_delimiter = "TESTS BELOW"
        nb = new_notebook(cells=[_cell("a = 1\n# TESTS BELOW\nassert a == 1")])
        nb, _ = preprocessor.preprocess(nb, {})
        assert [c.source for c in nb.cells] == ["a = 1", "assert a == 1"]

    def test_other_metadata_is_kept(self, preprocessor):
        cell = _cell()
        cell.metadata["tags"] = ["x"]
        nb = new_notebook(cells=[cell])
        nb, _ = preprocessor.preprocess(nb, {})
        assert nb.cells[0].metadata["tags"] == ["x"] and nb.cells[1].metadata["tags"] == ["x"]
