"""Notebooks to start an assignment from."""
import os

import nbformat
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
        # the answer and its tests in one cell: nbgrader splits it in two for the students
        new_code_cell(
            "def double(x):\n"
            "    ### BEGIN SOLUTION\n"
            "    return 2 * x\n"
            "    ### END SOLUTION\n"
            "\n"
            "### AUTOGRADER TESTS\n"
            "assert double(2) == 4\n"
            "assert double(0) == 0\n"
            "### BEGIN HIDDEN TESTS\n"
            "assert double(-1) == -2\n"
            "### END HIDDEN TESTS",
            metadata=_meta("question-1", grade=True, solution=True, points=2)),
        new_markdown_cell("## Question 2 (written answer)\n\nExplain what `double` does."),
        new_markdown_cell(
            "YOUR ANSWER HERE",
            metadata=_meta("question-2-answer", grade=True, solution=True, points=1)),
        new_markdown_cell(
            "## Task 3\n\nA task made of several parts, graded by hand.",
            metadata=_meta("task-3", task=True, points=3)),
    ]
    return nb


#: The exam template, a complete exam written in the single-cell format (a translation of a
#: real exam, in SageMath), with model solutions and hidden tests. It is a notebook file so
#: that it can be read, and copied, as it is.
EXAM_TEMPLATE = os.path.join(os.path.dirname(__file__), "starter_notebooks", "exam.ipynb")


#: The same exam in Catalan, as the instructor wrote it (without the header: it comes from `source/header.ipynb`,
#: see `nbgrader moodle_init`).
EXAM_CA_TEMPLATE = os.path.join(os.path.dirname(__file__), "starter_notebooks", "exam_ca.ipynb")


def exam_ca_notebook() -> NotebookNode:
    """The exam of ``exam_notebook`` in Catalan (the original), without the header cells."""
    return nbformat.read(EXAM_CA_TEMPLATE, as_version=4)


def exam_notebook() -> NotebookNode:
    """An exam with five problems (10 points; SageMath kernel): a dictionary, a function that
    raises errors, a function on words, a class to extend (twice), and a plot that is graded by
    hand. Each autograded problem is a single cell (the answer, then the tests after the line
    ``### AUTOGRADER TESTS``), which ``nbgrader generate_assignment`` splits in two."""
    return nbformat.read(EXAM_TEMPLATE, as_version=4)


TEMPLATES = {
    "blank": blank_notebook,
    "starter": starter_notebook,
    "exam": exam_notebook,
    "exam_ca": exam_ca_notebook,
}
