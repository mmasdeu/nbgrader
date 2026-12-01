import copy
import pytest

from nbformat.v4 import new_notebook

from ...api import Gradebook
from ...utils import compute_checksum
from ...preprocessors import DeduplicateIds
from .base import BaseTestPreprocessor
from .. import (
    create_grade_cell, create_solution_cell, create_locked_cell)


@pytest.fixture
def preprocessor():
    pp = DeduplicateIds()
    return pp


class TestDeduplicateIds(BaseTestPreprocessor):

    def test_duplicate_grade_cell(self, preprocessor):
        cell1 = create_grade_cell("hello", "code", "foo", 2)
        cell2 = create_grade_cell("goodbye", "code", "foo", 2)
        nb = new_notebook()
        nb.cells.append(cell1)
        nb.cells.append(cell2)

        nb, resources = preprocessor.preprocess(nb, {})

        assert 'nbgrader' not in nb.cells[0].metadata
        assert nb.cells[1].metadata.nbgrader != {}

    def test_duplicate_solution_cell(self, preprocessor):
        # neither copy is marked as unchanged: the first one is kept
        cell1 = create_solution_cell("hello", "code", "foo")
        cell2 = create_solution_cell("goodbye", "code", "foo")
        nb = new_notebook()
        nb.cells.append(cell1)
        nb.cells.append(cell2)

        nb, resources = preprocessor.preprocess(nb, {})

        assert nb.cells[0].metadata.nbgrader != {}
        assert 'nbgrader' not in nb.cells[1].metadata

    def test_duplicate_solution_cell_keeps_changed(self, preprocessor):
        # an unchanged copy of an answer cell is discarded, whichever comes first
        unchanged = create_solution_cell("# YOUR CODE HERE", "code", "foo")
        unchanged.metadata.nbgrader["checksum"] = compute_checksum(unchanged)
        answered = create_solution_cell("# YOUR CODE HERE", "code", "foo")
        answered.metadata.nbgrader["checksum"] = compute_checksum(answered)
        answered.source = "x = 1"
        for cells in ([unchanged, answered], [answered, unchanged]):
            nb = new_notebook()
            nb.cells.extend(copy.deepcopy(cells))
            nb, resources = preprocessor.preprocess(nb, {})
            kept = [c for c in nb.cells if 'nbgrader' in c.metadata]
            assert len(kept) == 1
            assert kept[0].source == "x = 1"

    def test_duplicate_keeps_original_cell_id(self, tmpdir):
        db_url = "sqlite:///" + str(tmpdir.join("gb.db"))
        with Gradebook(db_url) as gb:
            gb.add_assignment("ps1")
            gb.add_notebook("p1", "ps1")
            gb.add_source_cell("foo", "p1", "ps1", cell_type="code", cell_uid="orig")
        resources = {"nbgrader": {"db_url": db_url, "notebook": "p1", "assignment": "ps1"}}

        for ids in (["orig", "copy"], ["copy", "orig"]):
            nb = new_notebook()
            for uid in ids:
                cell = create_grade_cell("assert True", "code", "foo", 1)
                cell["id"] = uid
                nb.cells.append(cell)
            nb, _ = DeduplicateIds().preprocess(nb, resources)
            kept = [c["id"] for c in nb.cells if "nbgrader" in c.metadata]
            assert kept == ["orig"]

    def test_duplicate_locked_cell(self, preprocessor):
        cell1 = create_locked_cell("hello", "code", "foo")
        cell2 = create_locked_cell("goodbye", "code", "foo")
        nb = new_notebook()
        nb.cells.append(cell1)
        nb.cells.append(cell2)

        nb, resources = preprocessor.preprocess(nb, {})

        assert 'nbgrader' not in nb.cells[0].metadata
        assert nb.cells[1].metadata.nbgrader != {}
