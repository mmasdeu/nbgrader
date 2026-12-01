import pytest

from nbformat.v4 import new_output

from .. import create_grade_cell
from ... import utils
from ...grading import SCORE_MIME_TYPE, PartialCredit, checks, partial_credit


def test_mime_type_is_the_one_nbgrader_reads():
    assert SCORE_MIME_TYPE == utils.SCORE_MIME_TYPE


def test_partial_credit_mimebundle():
    bundle = partial_credit(1.5)._repr_mimebundle_()
    assert bundle == {SCORE_MIME_TYPE: {"score": 1.5}, "text/plain": "1.5"}
    assert repr(partial_credit(2)) == "2"


def test_checks_score_and_report():
    c = checks(4)
    assert c.check("a", True) is True
    assert c.check("b", False) is False
    c.check("c", 1)
    c.check("d", [])
    assert c.score == pytest.approx(2.0)
    report = c.report()
    assert report.splitlines()[0] == "PASSED a" and report.splitlines()[1] == "FAILED b"
    assert report.splitlines()[-1] == "2 of 4 checks passed: 2 of 4 points"


def test_checks_weights():
    c = checks(10)
    c.check("easy", True, weight=1)
    c.check("hard", False, weight=3)
    assert c.score == pytest.approx(2.5)


def test_checks_can_hide_names():
    c = checks(2, show_names=False)
    c.check("secret test of the edge case", False)
    assert "secret" not in c.report()
    assert "FAILED check 1" in c.report()


def test_no_checks():
    c = checks(3)
    assert c.score == 0.0
    assert c.report() == "No checks were run."


def test_context_manager_prints_and_displays(capsys):
    shown = []
    from ... import grading
    original = grading._display
    grading._display = shown.append
    try:
        with checks(2) as c:
            c.check("one", True)
            c.check("two", False)
    finally:
        grading._display = original
    assert "1 of 2 checks passed" in capsys.readouterr().out
    assert [x.score for x in shown] == [1.0]


def test_an_exception_gives_no_score(capsys):
    shown = []
    from ... import grading
    original = grading._display
    grading._display = shown.append
    try:
        with pytest.raises(ZeroDivisionError):
            with checks(2) as c:
                c.check("one", True)
                1 / 0
    finally:
        grading._display = original
    assert shown == [] and capsys.readouterr().out == ""


def _cell(points, outputs):
    cell = create_grade_cell("x", "code", "t", points)
    cell.outputs = outputs
    return cell


def test_displayed_score_is_graded():
    """The score displayed by the helpers is read by nbgrader, as a display_data output."""
    shown = new_output("display_data", data=PartialCredit(1.5)._repr_mimebundle_())
    assert utils.determine_grade(_cell(2, [shown])) == (1.5, 2)
    # more than the points of the cell: capped
    assert utils.determine_grade(_cell(1, [shown])) == (1, 1)
    # preceded by the report, and by an error: no credit
    report = new_output("stream", name="stdout", text="PASSED a\n")
    assert utils.determine_grade(_cell(2, [report, shown])) == (1.5, 2)
    error = new_output("error", ename="ValueError", evalue="", traceback=["x"])
    assert utils.determine_grade(_cell(2, [error, shown])) == (0, 2)


def test_other_display_data_is_not_a_score():
    image = new_output("display_data", data={"text/plain": "0.5"})
    assert utils.determine_grade(_cell(2, [image])) == (2, 2)
