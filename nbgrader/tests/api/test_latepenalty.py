import datetime
import pytest

from traitlets.config import Config

from ...api import Gradebook
from ...latepenalty import update_late_penalty
from ...plugins import BasePlugin, LateSubmissionPlugin

import logging

LOG = logging.getLogger("test")
HOUR = 3600
DAY = 86400


def penalty(seconds_late, score=10.0, max_score=20.0, **config):
    plugin = LateSubmissionPlugin(config=Config({"LateSubmissionPlugin": config}))
    return plugin.late_submission_penalty("foo", score, seconds_late, max_score=max_score)


def test_none_and_zero():
    assert penalty(5 * HOUR) is None
    assert penalty(5 * HOUR, penalty_method="zero") == 10
    assert penalty(0, penalty_method="zero") is None  # not late: no penalty


@pytest.mark.parametrize("late, expected", [
    (1, 1.0),                  # any part of a day counts as a day
    (DAY, 1.0),
    (DAY + 1, 2.0),
    (2 * DAY, 2.0),
    (3.5 * DAY, 4.0),
    (20 * DAY, 10.0),          # capped at 100% of the score
])
def test_percent_per_day(late, expected):
    assert penalty(late, penalty_method="percent_per_day", penalty_percent=10) == pytest.approx(expected)


def test_percent_per_hour():
    assert penalty(90 * 60, penalty_method="percent_per_hour", penalty_percent=5) == pytest.approx(1.0)  # 2 h
    assert penalty(3 * HOUR, penalty_method="percent_per_hour", penalty_percent=5) == pytest.approx(1.5)


def test_max_penalty_percent():
    assert penalty(10 * DAY, penalty_method="percent_per_day", penalty_percent=10,
                   max_penalty_percent=30) == pytest.approx(3.0)


def test_penalty_base_max_score():
    assert penalty(DAY, penalty_method="percent_per_day", penalty_percent=10,
                   penalty_base="max_score") == pytest.approx(2.0)
    # without the maximum score, the score is used
    plugin = LateSubmissionPlugin(config=Config({"LateSubmissionPlugin": {
        "penalty_method": "percent_per_day", "penalty_percent": 10, "penalty_base": "max_score"}}))
    assert plugin.late_submission_penalty("foo", 10.0, DAY) == pytest.approx(1.0)


def test_grace_period():
    config = dict(penalty_method="percent_per_hour", penalty_percent=10, grace_period=15 * 60)
    assert penalty(10 * 60, **config) is None             # within the grace period
    assert penalty(15 * 60, **config) is None
    assert penalty(16 * 60, **config) == pytest.approx(1.0)   # 1 minute beyond it: one hour
    assert penalty(HOUR + 15 * 60, **config) == pytest.approx(1.0)
    assert penalty(HOUR + 16 * 60, **config) == pytest.approx(2.0)
    # the grace period applies to 'zero', too
    assert penalty(10 * 60, penalty_method="zero", grace_period=15 * 60) is None


# --- through the gradebook, with plugins with and without max_score

class OldPlugin(BasePlugin):
    """A plugin written for earlier versions: no max_score"""

    def late_submission_penalty(self, student_id, score, total_seconds_late):
        return 1.0


class KwargsPlugin(BasePlugin):
    def late_submission_penalty(self, student_id, score, total_seconds_late, **kwargs):
        return kwargs["max_score"] / 10


@pytest.fixture
def gradebook(tmpdir):
    gb = Gradebook("sqlite:///" + str(tmpdir.join("gb.db")))
    gb.add_assignment("ps1", duedate=datetime.datetime(2020, 1, 1))
    gb.add_notebook("p1", "ps1")
    gb.add_grade_cell("a", "p1", "ps1", max_score=8, cell_type="code")
    gb.add_student("foo")
    gb.add_submission("ps1", "foo", timestamp=datetime.datetime(2020, 1, 3))  # two days late
    gb.find_grade("a", "p1", "ps1", "foo").auto_score = 6
    gb.db.commit()
    yield gb
    gb.close()


def test_update_with_builtin_percentages(gradebook):
    plugin = LateSubmissionPlugin(config=Config({"LateSubmissionPlugin": {
        "penalty_method": "percent_per_day", "penalty_percent": 10, "penalty_base": "max_score"}}))
    assert update_late_penalty(gradebook, plugin, "p1", "ps1", "foo", LOG) == pytest.approx(1.6)  # 2 days of 10% of 8


def test_old_plugins_still_work(gradebook):
    assert update_late_penalty(gradebook, OldPlugin(), "p1", "ps1", "foo", LOG) == 1.0


def test_plugin_with_kwargs_gets_max_score(gradebook):
    assert update_late_penalty(gradebook, KwargsPlugin(), "p1", "ps1", "foo", LOG) == pytest.approx(0.8)


def test_penalty_never_exceeds_the_score(gradebook):
    plugin = LateSubmissionPlugin(config=Config({"LateSubmissionPlugin": {
        "penalty_method": "percent_per_day", "penalty_percent": 100, "penalty_base": "max_score"}}))
    assert update_late_penalty(gradebook, plugin, "p1", "ps1", "foo", LOG) == 6.0  # capped at the score
