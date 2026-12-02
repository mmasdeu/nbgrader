"""The cells that the "Multiple choice question" type of the Create assignment
tool writes (see src/create_assignment/choice.ts) work with nbgrader."""
import re

import pytest

from nbformat.v4 import new_code_cell, new_notebook

from ...preview import choice_question, student_version
from ..apps.test_choice_question_autograde import ANSWER, TESTS


def _notebook():
    answer = new_code_cell(ANSWER, metadata={"nbgrader": {
        "schema_version": 3, "grade_id": "q1-answer", "solution": True, "grade": False, "locked": False}})
    tests = new_code_cell(TESTS, metadata={"nbgrader": {
        "schema_version": 3, "grade_id": "q1-tests", "solution": False, "grade": True,
        "locked": True, "points": 3}})
    return new_notebook(cells=[answer, tests])


def _run(sources, student_answer=None):
    """Run the cells; the student's answer replaces the stub."""
    namespace = {"display": lambda *args, **kwargs: namespace.setdefault("shown", []).append(args)}
    first = sources[0]
    if student_answer is not None:
        # what the student does: replace the placeholder under the options
        first = first.split("# YOUR CODE HERE")[0] + 'answer = "{}"'.format(student_answer)
    exec(first, namespace)
    exec(sources[1], namespace)
    return namespace.get("shown", [])


def test_the_question_is_read_back():
    question, options = choice_question(ANSWER)
    assert question == "Which is the **capital** of Spain?\n\nUse $x$ if needed."
    assert options == ["Paris", "Rome", "Madrid", "Berlin"]
    assert choice_question("answer = None") is None


def test_a_question_that_looks_like_options():
    source = ANSWER.replace("# Use $x$ if needed.", "#   A) this line of the question is not an option")
    question, options = choice_question(source)
    assert "A) this line of the question" in question
    assert options == ["Paris", "Rome", "Madrid", "Berlin"]


def test_instructor_version_passes():
    nb = _notebook()
    assert _run([c.source for c in nb.cells]) == []


def test_student_version_hides_the_answer_and_the_penalty():
    nb = student_version(_notebook())
    answer, tests = nb.cells
    assert 'answer = "C"' not in answer.source
    assert "A) Paris" in answer.source and "D) Berlin" in answer.source
    assert "Which is the **capital**" in answer.source
    assert "fraction" not in tests.source and "!= " not in tests.source
    assert 'answer in ("A", "B", "C", "D")' in tests.source


def test_student_answers():
    sources = [c.source for c in student_version(_notebook()).cells]
    hidden = [_notebook().cells[1].source]
    # nothing chosen: the stub raises
    with pytest.raises(NotImplementedError):
        _run(sources)
    # a letter that is not an option fails the visible check
    with pytest.raises(AssertionError):
        _run(sources, "Z")
    # the student's own tests (without the hidden ones) accept any option
    assert _run(sources, "C") == []
    assert _run(sources, "B") == []
    # with the hidden tests: the right letter gives no output (all the points), a wrong one
    # displays a negative fraction of the points
    assert _run([sources[0], hidden[0]], "C") == []
    shown = _run([sources[0], hidden[0]], "B")
    assert len(shown) == 1
    fraction = shown[0][0]["application/vnd.nbgrader.score+json"]["fraction"]
    assert fraction == pytest.approx(-1 / 3)


def test_preview_shows_the_question_and_the_options(tmp_path, monkeypatch):
    """The preview of the student version draws the question and its options."""
    from ... import preview
    path = tmp_path / "tex-svg.js"
    path.write_text("window.FAKE_MATHJAX_LIBRARY = true;")
    monkeypatch.setattr(preview, "MATHJAX_PATH", str(path))

    html = preview.preview_html(_notebook())
    assert html.count('class="nbgrader-ChoiceBox-option"') == 4
    assert "Paris" in html and "Berlin" in html and 'type="radio"' in html
    # the question is rendered as Markdown (the maths is left to MathJax)
    assert "<strong>capital</strong>" in html and "$x$" in html
    # the code of the cell is gone, and the answer is not given away
    assert "answer = None" not in html
    assert 'answer = "C"' not in html and "fraction" not in html
    assert "Set answer to one of" in html


def test_preview_escapes_the_options():
    from ...preview import _choice_box
    box = _choice_box(["<b>x</b> & y", "z"], "n")
    assert "<b>x</b>" not in box
    assert "&lt;b&gt;x&lt;/b&gt; &amp; y" in box
