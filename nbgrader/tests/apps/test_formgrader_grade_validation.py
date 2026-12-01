import pytest

from ...server_extensions.formgrader.apihandlers import validate_manual_grade


def test_valid_grades():
    assert validate_manual_grade({"manual_score": 3, "extra_credit": 1}, 5) == (3.0, 1.0)
    assert validate_manual_grade({"manual_score": "2.5", "extra_credit": "0"}, 5) == (2.5, 0.0)
    assert validate_manual_grade({"manual_score": 0}, 5) == (0.0, None)
    assert validate_manual_grade({"manual_score": 5}, 5) == (5.0, None)


def test_empty_values_clear_the_grade():
    assert validate_manual_grade({"manual_score": None, "extra_credit": None}, 5) == (None, None)
    assert validate_manual_grade({"manual_score": "", "extra_credit": ""}, 5) == (None, None)
    assert validate_manual_grade({}, 5) == (None, None)


@pytest.mark.parametrize("data", [
    {"manual_score": -1},
    {"manual_score": 5.5},
    {"manual_score": "abc"},
    {"manual_score": float("nan")},
    {"manual_score": float("inf")},
    {"manual_score": True},
    {"manual_score": [1]},
    {"manual_score": 1, "extra_credit": -0.5},
    {"manual_score": 1, "extra_credit": "x"},
    {"extra_credit": float("-inf")},
    None,
    [],
    "3",
])
def test_invalid_grades(data):
    with pytest.raises(ValueError):
        validate_manual_grade(data, 5)
