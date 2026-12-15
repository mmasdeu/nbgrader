from copy import deepcopy
from typing import Any, Dict, List, Tuple

from nbformat.notebooknode import NotebookNode
from nbformat.v4 import new_code_cell, new_markdown_cell
from traitlets import Bool, Unicode

from . import NbGraderPreprocessor
from .. import utils
from ..choice import choice_question, without_question


def tests_cell_id(grade_id: str) -> str:
    """The ID of the tests cell that is split off the cell with the given ID."""
    return "{}-tests".format(grade_id)


def question_cell_id(grade_id: str) -> str:
    """The ID of the cell with the question of a multiple choice question, given the ID of the question."""
    return "{}-question".format(grade_id)


class SplitCells(NbGraderPreprocessor):
    """A preprocessor that splits the cells that hold both an answer and its tests.

    To write a question in a single cell, the instructor marks a code cell as both a solution
    and a grade cell, with the answer first, then a line with the delimiter (by default
    ``### AUTOGRADER TESTS``), then the tests::

        def double(x):
            ### BEGIN SOLUTION
            return 2 * x
            ### END SOLUTION

        ### AUTOGRADER TESTS
        assert double(2) == 4
        ### BEGIN HIDDEN TESTS
        assert double(-1) == -2
        ### END HIDDEN TESTS

    The students get two cells: an autograded answer (a solution cell, with the same ID and
    cell ID as the original) and, after it, the autograded tests (a locked grade cell, worth the
    points of the original, with the ID ``<id>-tests``). Without the delimiter such a cell is
    an ordinary manually graded cell, left alone.

    A **multiple choice question** (see :mod:`nbgrader.choice`) has its question, in Markdown, in comments at the
    top of the answer. For the students it also gets a **cell of its own with the question**, above the answer: a
    locked Markdown cell (grade id ``<id>-question``), so that the question is read rendered in any Jupyter, with or
    without the extension of nbgrader. The lines of the question are then removed from the comments of the answer
    (the options stay there).

    This must come before the other preprocessors of ``generate_assignment``.
    """

    tests_delimiter = Unicode(
        "AUTOGRADER TESTS",
        help="The delimiter between the answer and the tests, in a cell that is both"
    ).tag(config=True)

    choice_question_cell = Bool(
        True,
        help="Give the students the question of a multiple choice question as a Markdown cell of its own"
    ).tag(config=True)

    def is_combined(self, cell: NotebookNode) -> bool:
        """Is this a cell that holds an answer and its tests?"""
        return (
            cell.cell_type == "code"
            and utils.is_solution(cell)
            and utils.is_grade(cell)
            and any(self.tests_delimiter in line for line in cell.source.split("\n"))
        )

    def _split(self, cell: NotebookNode, taken: set) -> List[NotebookNode]:
        lines = cell.source.split("\n")
        at = next(i for i, line in enumerate(lines) if self.tests_delimiter in line)
        answer_source = "\n".join(lines[:at]).rstrip("\n")
        tests_source = "\n".join(lines[at + 1:]).strip("\n")
        grade_id = cell.metadata.nbgrader["grade_id"]
        if not tests_source.strip():
            raise RuntimeError(
                "There are no tests after '{}' in cell '{}'".format(self.tests_delimiter, grade_id))
        if tests_cell_id(grade_id) in taken:
            raise RuntimeError(
                "Cell '{}' is split into an answer and its tests, and the grade id of the tests, "
                "'{}', is already used by another cell".format(grade_id, tests_cell_id(grade_id)))
        taken.add(tests_cell_id(grade_id))

        # a multiple choice question: its question is a cell of its own
        question = choice_question(answer_source) if self.choice_question_cell else None
        question_text = question[0] if question else ""
        if question_text.strip():
            if question_cell_id(grade_id) in taken:
                raise RuntimeError(
                    "Cell '{}' is a multiple choice question, and the grade id of its question, '{}', is already "
                    "used by another cell".format(grade_id, question_cell_id(grade_id)))
            taken.add(question_cell_id(grade_id))
            answer_source = without_question(answer_source)

        points = cell.metadata.nbgrader.get("points", 0)
        schema_version = cell.metadata.nbgrader.get("schema_version", 3)

        answer = deepcopy(cell)
        answer.source = answer_source
        answer.metadata.nbgrader = NotebookNode(
            schema_version=schema_version, grade_id=grade_id, solution=True, grade=False, locked=False)

        tests = new_code_cell(tests_source)
        # whatever else is in the metadata (tags, ...) applies to the tests too, except what
        # nbgrader sets itself
        other = {k: deepcopy(v) for k, v in cell.metadata.items() if k not in ("nbgrader", "deletable", "editable")}
        tests.metadata.update(other)
        tests.metadata.nbgrader = NotebookNode(
            schema_version=schema_version, grade_id=tests_cell_id(grade_id), solution=False, grade=True,
            locked=True, points=points)
        if "id" in cell:
            tests["id"] = tests_cell_id(cell["id"])[:64]
        elif "id" in tests:
            del tests["id"]

        cells = [answer, tests]
        if question_text.strip():
            shown = new_markdown_cell(question_text)
            shown.metadata.nbgrader = NotebookNode(
                schema_version=schema_version, grade_id=question_cell_id(grade_id), solution=False, grade=False,
                locked=True)
            if "id" in cell:
                shown["id"] = question_cell_id(cell["id"])[:64]
            elif "id" in shown:
                del shown["id"]
            cells.insert(0, shown)
        return cells

    def preprocess(self, nb: NotebookNode, resources: Dict[str, Any]) -> Tuple[NotebookNode, Dict[str, Any]]:
        taken = {
            cell.metadata.nbgrader["grade_id"] for cell in nb.cells
            if "nbgrader" in cell.metadata and "grade_id" in cell.metadata.nbgrader}
        cells = []
        for cell in nb.cells:
            if self.is_combined(cell):
                split = self._split(cell, taken)
                self.log.debug("Split cell '%s' into %d cells", cell.metadata.nbgrader.grade_id, len(split))
                cells.extend(split)
            else:
                cells.append(cell)
        nb.cells = cells
        return nb, resources
