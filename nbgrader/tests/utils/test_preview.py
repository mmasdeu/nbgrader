import re

import pytest

from nbformat.v4 import new_markdown_cell, new_notebook

from ... import preview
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

@pytest.fixture
def fake_mathjax(tmp_path, monkeypatch):
    """A small stand-in for MathJax, whose minified source would match the
    assertions on the notebook content."""
    path = tmp_path / "tex-svg.js"
    path.write_text("window.FAKE_MATHJAX_LIBRARY = true;")
    monkeypatch.setattr(preview, "MATHJAX_PATH", str(path))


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


def test_preview_html(fake_mathjax):
    html = preview_html(_notebook())
    assert html.lstrip().lower().startswith("<!doctype html") or "<html" in html
    assert "NotImplementedError" in html
    assert "return 1" not in html


def test_preview_html_bundles_mathjax(fake_mathjax):
    """The maths is rendered by the bundled MathJax, not one loaded from a CDN."""
    nb = _notebook()
    nb.cells.append(new_markdown_cell(r"Euler: $e^{i\pi} + 1 = 0$"))
    html = preview_html(nb)
    assert "window.MathJax = " in html
    assert "FAKE_MATHJAX_LIBRARY" in html  # inlined, not linked
    # nothing is loaded from the network (scripts, stylesheets)
    assert not re.search(r'<(script|link)[^>]+(src|href)="https?:', html)
    assert r"e^{i\pi} + 1 = 0" in html
    # configuration comes before the library
    assert html.index("window.MathJax = ") < html.index("FAKE_MATHJAX_LIBRARY")


def test_mathjax_is_shipped():
    """The real library is part of the formgrader's static files."""
    import os
    assert os.path.getsize(preview.MATHJAX_PATH) > 1_000_000
