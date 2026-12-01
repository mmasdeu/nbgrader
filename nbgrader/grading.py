"""Helpers for writing tests that give partial credit within one cell.

A tests cell is worth a number of points. By default it gets all of them if it runs
without an error, but its last expression can be a number to give only part of them:
this module makes that easy, and gives the student a report of what passed.

    from nbgrader.grading import checks

    with checks(4) as c:
        c.check("f(0) is 0", f(0) == 0)
        c.check("f(1) is 2", f(1) == 2)
        c.check("f(-1) is -2", f(-1) == -2)
        c.check("f accepts floats", f(0.5) == 1.0)

prints which checks passed and failed, and gives that fraction of the 4 points.

Students' kernels may not have nbgrader installed. This module needs nothing but the
standard library (and IPython, if there is one), so it can be copied into the first
cell of an assignment, or the score can be produced by hand:

    from IPython.display import display
    display({"application/vnd.nbgrader.score+json": {"score": 1.5}, "text/plain": "1.5"}, raw=True)
"""
from typing import List, Optional, Tuple

#: The MIME type that tells nbgrader the score of a cell, as ``{"score": x}``.
SCORE_MIME_TYPE = "application/vnd.nbgrader.score+json"


class PartialCredit:
    """A score, displayed in a way nbgrader understands whatever the kernel."""

    def __init__(self, score: float) -> None:
        self.score = float(score)

    def _repr_mimebundle_(self, include=None, exclude=None):
        return {
            SCORE_MIME_TYPE: {"score": self.score},
            "text/plain": repr(self),
        }

    def __repr__(self) -> str:
        return "{:g}".format(self.score)


def partial_credit(score: float) -> PartialCredit:
    """Make the score of a cell explicit: as the last expression of a cell,
    ``partial_credit(1.5)`` gives 1.5 points (at most the points of the cell)."""
    return PartialCredit(score)


def _display(result: PartialCredit) -> None:
    try:
        from IPython.display import display
    except ImportError:  # no IPython: nothing can read the score anyway
        print("Score: {!r}".format(result))
    else:
        display(result)


class checks:
    """A group of checks that share the points of a cell.

    Every check is worth ``total_points / number of checks`` (or the ``weight``
    given to it, relative to the others). When the block ends, a report of the checks
    is printed and the fraction of the points of the checks that passed is given as
    the score of the cell. If an exception ends the block, there is no score: the
    cell fails, as usual.
    """

    def __init__(self, total_points: float, show_names: bool = True) -> None:
        self.total_points = float(total_points)
        self.show_names = show_names
        self._results = []  # type: List[Tuple[str, bool, float]]

    def check(self, name: str, condition: object, weight: float = 1.0) -> bool:
        """Record whether a condition holds. Returns it, so that it can also be used
        to skip the checks that depend on it."""
        passed = bool(condition)
        self._results.append((name, passed, float(weight)))
        return passed

    @property
    def score(self) -> float:
        total_weight = sum(weight for _, _, weight in self._results)
        if total_weight <= 0:
            return 0.0
        passed_weight = sum(weight for _, passed, weight in self._results if passed)
        return self.total_points * passed_weight / total_weight

    def report(self) -> str:
        """A text with the result of each check (hidden if ``show_names`` is False)."""
        if not self._results:
            return "No checks were run."
        lines = []
        for number, (name, passed, _) in enumerate(self._results, start=1):
            label = name if self.show_names else "check {}".format(number)
            lines.append("{} {}".format("PASSED" if passed else "FAILED", label))
        passed_count = sum(1 for _, passed, _ in self._results if passed)
        lines.append("{} of {} checks passed: {:g} of {:g} points".format(
            passed_count, len(self._results), self.score, self.total_points))
        return "\n".join(lines)

    def __enter__(self) -> "checks":
        return self

    def __exit__(self, exc_type: Optional[type], exc_value: Optional[BaseException], traceback: object) -> bool:
        if exc_type is None:
            print(self.report())
            _display(PartialCredit(self.score))
        return False  # never hide an exception
