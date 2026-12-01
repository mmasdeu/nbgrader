import pytest

from ...apps.api import ASSIGNMENT_STAGES, assignment_stage


@pytest.mark.parametrize("args, expected", [
    # generated, released, releaseable, submissions, autograded, needs_manual, feedback
    ((False, False, True, 0, 0, 0, 0), ("draft", "generate")),
    ((True, False, True, 0, 0, 0, 0), ("generated", "release")),
    ((True, False, False, 0, 0, 0, 0), ("generated", None)),
    ((True, True, True, 0, 0, 0, 0), ("released", "collect")),
    ((True, True, False, 0, 0, 0, 0), ("released", None)),
    ((True, True, True, 3, 0, 0, 0), ("collected", "autograde")),
    ((True, True, True, 3, 2, 0, 0), ("collected", "autograde")),
    ((True, True, True, 3, 3, 3, 0), ("autograded", "grade")),
    ((True, True, True, 3, 3, 1, 0), ("autograded", "grade")),
    ((True, True, True, 3, 3, 0, 0), ("graded", "generate_feedback")),
    ((True, True, True, 3, 3, 0, 2), ("graded", "generate_feedback")),
    ((True, True, True, 3, 3, 0, 3), ("feedback", "release_feedback")),
    ((True, True, False, 3, 3, 0, 3), ("feedback", None)),
    # submissions can be collected by hand, without releasing
    ((True, False, False, 2, 0, 0, 0), ("collected", "autograde")),
])
def test_assignment_stage(args, expected):
    stage, next_step = assignment_stage(*args)
    assert (stage, next_step) == expected
    assert stage in ASSIGNMENT_STAGES
