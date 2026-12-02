"""The cells that the "Multiple choice question" type of the Create assignment
tool writes (see src/create_assignment/choice.ts) work with nbgrader."""
import pytest

from nbformat.v4 import new_code_cell, new_notebook

from ...preview import student_version

# The text written by choiceAnswerSource / choiceTestSource for the options
# Paris, Rome, Madrid (the correct one is C).
ANSWER = '''# Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".
#   A) Paris
#   B) Rome
#   C) Madrid
answer = None
### BEGIN SOLUTION
answer = "C"
### END SOLUTION'''

TESTS = '''assert answer in ("A", "B", "C"), "Set answer to one of: A, B, C"
### BEGIN HIDDEN TESTS
assert answer == "C"
### END HIDDEN TESTS'''


def _notebook():
    answer = new_code_cell(ANSWER, metadata={"nbgrader": {
        "schema_version": 3, "grade_id": "q1-answer", "solution": True, "grade": False, "locked": False}})
    tests = new_code_cell(TESTS, metadata={"nbgrader": {
        "schema_version": 3, "grade_id": "q1-tests", "solution": False, "grade": True,
        "locked": True, "points": 2}})
    return new_notebook(cells=[answer, tests])


def _run(sources, student_answer=None):
    """Run the cells; the student's answer replaces the stub."""
    namespace = {}
    first = sources[0]
    if student_answer is not None:
        # what the student does: replace the placeholder under the options
        first = first.split("# YOUR CODE HERE")[0] + 'answer = "{}"'.format(student_answer)
    exec(first, namespace)
    exec(sources[1], namespace)


def test_instructor_version_passes():
    nb = _notebook()
    _run([c.source for c in nb.cells])


def test_student_version_hides_the_answer():
    nb = student_version(_notebook())
    answer, tests = nb.cells
    assert 'answer = "C"' not in answer.source
    assert "A) Paris" in answer.source and "C) Madrid" in answer.source
    assert "== " not in tests.source
    assert 'answer in ("A", "B", "C")' in tests.source


def test_student_answers():
    nb = student_version(_notebook())
    sources = [c.source for c in nb.cells]
    # nothing chosen: the stub raises
    with pytest.raises(NotImplementedError):
        _run(sources)
    # a letter that is not an option fails the visible check
    with pytest.raises(AssertionError):
        _run(sources, "Z")
    # the right letter passes both the visible check and the hidden test of the instructor
    _run(sources, "C")
    _run([sources[0], _notebook().cells[1].source], "C")
    # a wrong letter passes the visible check and fails the hidden test
    _run(sources, "B")
    with pytest.raises(AssertionError):
        _run([sources[0], _notebook().cells[1].source], "B")
