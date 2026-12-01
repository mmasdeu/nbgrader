import pytest

from nbformat.v4 import new_notebook

from ...preview import student_version, preview_html
from .. import create_grade_cell, create_solution_cell, create_locked_cell


def _notebook():
    solution = create_solution_cell("def f():\n    ### BEGIN SOLUTION\n    return 1\n    ### END SOLUTION", "code", "sol")
    tests = create_grade_cell(
        "assert f() == 1\n### BEGIN HIDDEN TESTS\nassert f() != 2\n### END HIDDEN TESTS", "code", "tests", 2)
    locked = create_locked_cell("read me", "markdown", "intro")
    nb = new_notebook(cells=[locked, solution, tests])
    nb.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
    return nb


def test_student_version():
    nb = student_version(_notebook())
    locked, solution, tests = nb.cells
    assert "return 1" not in solution.source
    assert "NotImplementedError" in solution.source
    assert "HIDDEN" not in tests.source and "!= 2" not in tests.source
    assert "assert f() == 1" in tests.source
    assert locked.metadata.get("deletable") is False
    assert tests.metadata.get("deletable") is False


def test_student_version_reports_errors():
    nb = _notebook()
    nb.cells[1].source = "### BEGIN SOLUTION\nreturn 1"
    with pytest.raises(RuntimeError):
        student_version(nb)


def test_preview_html():
    html = preview_html(_notebook())
    assert html.lstrip().lower().startswith("<!doctype html") or "<html" in html
    assert "NotImplementedError" in html
    assert "return 1" not in html
