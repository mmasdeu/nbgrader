"""Notebooks to start an assignment from."""
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook
from nbformat.notebooknode import NotebookNode
from typing import Any, Dict, Optional

SCHEMA_VERSION = 3


def _meta(grade_id: str, grade: bool = False, solution: bool = False, locked: bool = False,
          task: bool = False, points: Optional[float] = None) -> Dict[str, Any]:
    nbgrader = {
        "schema_version": SCHEMA_VERSION,
        "grade_id": grade_id,
        "grade": grade,
        "solution": solution,
        "locked": locked or (grade and not solution) or task,
    }
    if task:
        nbgrader["task"] = True
    if points is not None:
        nbgrader["points"] = points
    return {"nbgrader": nbgrader}


def blank_notebook() -> NotebookNode:
    """An empty Python notebook."""
    nb = new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
    return nb


def starter_notebook() -> NotebookNode:
    """A Python notebook with one example of each kind of cell nbgrader knows about,
    to be edited into an assignment."""
    nb = blank_notebook()
    nb.cells = [
        new_markdown_cell(
            "# Title of the assignment\n\n"
            "Replace this text. This cell is an ordinary cell: students can edit it, and it is not graded."),
        new_markdown_cell("## Question 1 (autograded)\n\nWrite a function `double(x)` that returns twice `x`."),
        new_code_cell(
            "def double(x):\n"
            "    ### BEGIN SOLUTION\n"
            "    return 2 * x\n"
            "    ### END SOLUTION",
            metadata=_meta("question-1-answer", solution=True)),
        new_code_cell(
            "assert double(2) == 4\n"
            "assert double(0) == 0\n"
            "### BEGIN HIDDEN TESTS\n"
            "assert double(-1) == -2\n"
            "### END HIDDEN TESTS",
            metadata=_meta("question-1-tests", grade=True, points=2)),
        new_markdown_cell("## Question 2 (written answer)\n\nExplain what `double` does."),
        new_markdown_cell(
            "YOUR ANSWER HERE",
            metadata=_meta("question-2-answer", grade=True, solution=True, points=1)),
        new_markdown_cell(
            "## Task 3\n\nA task made of several parts, graded by hand.",
            metadata=_meta("task-3", task=True, points=3)),
    ]
    return nb


TEMPLATES = {
    "blank": blank_notebook,
    "starter": starter_notebook,
}
