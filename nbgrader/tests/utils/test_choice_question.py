"""The cells that the "Multiple choice question" type of the Create assignment
tool writes (see src/create_assignment/choice.ts) work with nbgrader."""
import re

import pytest

from nbformat.v4 import new_code_cell, new_notebook

from ...preview import choice_question, student_version
from ..apps.test_choice_question_autograde import ANSWER, TESTS


def _notebook():
    """The instructor's notebook: one cell with the answer and the tests."""
    cell = new_code_cell(ANSWER + "\n\n### AUTOGRADER TESTS\n" + TESTS, metadata={"nbgrader": {
        "schema_version": 3, "grade_id": "q1", "solution": True, "grade": True, "locked": False, "points": 3}})
    return new_notebook(cells=[cell])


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
    # the instructor's solution passes the visible and the hidden tests
    assert _run([ANSWER, TESTS]) == []


def test_student_version_hides_the_answer_and_the_penalty():
    nb = student_version(_notebook())
    assert len(nb.cells) == 3       # one cell for the instructor; the question, the answer and the tests for the students
    question, answer, tests = nb.cells
    # the question is a cell of its own, rendered by any Jupyter, and it is not repeated in the answer
    assert question.cell_type == "markdown"
    assert question.source == "Which is the **capital** of Spain?\n\nUse $x$ if needed."
    assert question.metadata.nbgrader.locked and question.metadata.nbgrader.grade_id == "q1-question"
    assert question.metadata.deletable is False and question.metadata.editable is False
    assert "Which is the **capital**" not in answer.source
    assert 'answer = "C"' not in answer.source
    assert "A) Paris" in answer.source and "D) Berlin" in answer.source
    assert "fraction" not in tests.source and "!= " not in tests.source
    assert 'answer in ("A", "B", "C", "D")' in tests.source


def test_student_answers():
    sources = [c.source for c in student_version(_notebook()).cells][1:]     # the answer and the tests
    hidden = [TESTS]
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
    # the options are not introduced by a heading
    assert "Choose one option" not in html and "nbgrader-ChoiceBox-title" not in html


def test_preview_escapes_the_options():
    from ...preview import _choice_box
    box = _choice_box(["<b>x</b> & y", "z"], "n")
    assert "<b>x</b>" not in box
    assert "&lt;b&gt;x&lt;/b&gt; &amp; y" in box


def test_the_question_can_be_in_catalan_or_spanish():
    from ...choice import CHOICE_HEADERS, choice_cell_source, without_question
    for language in ("ca", "es"):
        source = ANSWER.replace(CHOICE_HEADERS["en"], CHOICE_HEADERS[language])
        question, options = choice_question(source)
        assert options == ["Paris", "Rome", "Madrid", "Berlin"] and "capital" in question
        assert without_question(source).split("\n")[0] == CHOICE_HEADERS[language]
    assert choice_question("# Pregunta de resposta múltiple\n#   A) a\n#   B) b\nanswer = None") is None


def test_choice_cell_source_is_what_the_lab_extension_writes():
    """choice_cell_source (Python) writes the same cell as choiceCellSource (choice.ts)."""
    from ...choice import CHOICE_HEADERS, CHOICE_ONE_OF, choice_cell_source
    question = "Which is the **capital** of Spain?\n\nUse $x$ if needed."
    written = choice_cell_source(question, ["Paris", "Rome", "Madrid", "Berlin"], 2)
    assert written == ANSWER + "\n\n### AUTOGRADER TESTS\n" + TESTS
    catalan = choice_cell_source(question, ["Paris", "Rome", "Madrid", "Berlin"], 2, language="ca")
    assert catalan.split("\n")[0] == CHOICE_HEADERS["ca"]
    assert '"{}: A, B, C, D"'.format(CHOICE_ONE_OF["ca"]) in catalan
    no_penalty = choice_cell_source(question, ["Yes", "No"], 0, penalty=0)
    assert 'assert answer == "A"' in no_penalty and "fraction" not in no_penalty
    assert '"fraction": -1}' in choice_cell_source(question, ["Yes", "No"], 0)
