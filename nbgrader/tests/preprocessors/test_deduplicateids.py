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

    def test_marks_kept_cell_and_labels_copies(self, preprocessor):
        unchanged = create_solution_cell("# YOUR CODE HERE", "code", "foo")
        unchanged.metadata.nbgrader["checksum"] = compute_checksum(unchanged)
        answered = copy.deepcopy(unchanged)
        answered.source = "x = 1"
        md = create_solution_cell("answer", "markdown", "bar")
        md.metadata.nbgrader["checksum"] = compute_checksum(md)
        nb = new_notebook()
        nb.cells.extend([unchanged, answered, md, copy.deepcopy(md)])

        nb, _ = preprocessor.preprocess(nb, {})

        assert nb.cells[1].metadata.nbgrader_duplicates == {'copies': 1, 'ambiguous': False}
        assert nb.cells[0].source.startswith("# nbgrader: copy of cell 'foo'")
        assert 'nbgrader_duplicates' not in nb.cells[0].metadata
        assert nb.cells[2].metadata.nbgrader_duplicates['copies'] == 1
        assert nb.cells[3].source.startswith("*nbgrader: copy of cell 'bar'")
        assert nb.cells[3].source.endswith("answer")

    def test_ambiguous_when_several_copies_changed(self, preprocessor):
        a = create_solution_cell("# YOUR CODE HERE", "code", "foo")
        a.metadata.nbgrader["checksum"] = compute_checksum(a)
        b = copy.deepcopy(a)
        a.source, b.source = "x = 1", "x = 2"
        nb = new_notebook()
        nb.cells.extend([a, b])
        nb, _ = preprocessor.preprocess(nb, {})
        assert nb.cells[0].metadata.nbgrader_duplicates['ambiguous']

    def test_no_marker_without_duplicates(self, preprocessor):
        nb = new_notebook()
        nb.cells.append(create_solution_cell("hello", "code", "foo"))
        nb, _ = preprocessor.preprocess(nb, {})
        assert 'nbgrader_duplicates' not in nb.cells[0].metadata

    def test_whitespace_only_copy_is_unanswered(self, tmpdir):
        """A copy that only differs from the stub in whitespace is not the answered one."""
        db_url = "sqlite:///" + str(tmpdir.join("gb2.db"))
        with Gradebook(db_url) as gb:
            gb.add_assignment("ps1")
            gb.add_notebook("p1", "ps1")
            gb.add_source_cell("foo", "p1", "ps1", cell_type="code", source="# YOUR CODE HERE")
        resources = {"nbgrader": {"db_url": db_url, "notebook": "p1", "assignment": "ps1"}}

        blank = create_solution_cell("# YOUR CODE HERE", "code", "foo")
        blank.metadata.nbgrader["checksum"] = compute_checksum(blank)
        blank.source = "# YOUR CODE HERE   \n\n"        # a space was added: the checksum differs
        answered = create_solution_cell("x = 1", "code", "foo")
        answered.metadata.nbgrader["checksum"] = compute_checksum(create_solution_cell("# YOUR CODE HERE", "code", "foo"))
        for cells in ([blank, answered], [answered, blank]):
            nb = new_notebook()
            nb.cells.extend(copy.deepcopy(cells))
            nb, _ = DeduplicateIds().preprocess(nb, resources)
            kept = [c for c in nb.cells if "nbgrader" in c.metadata]
            assert [c.source for c in kept] == ["x = 1"]
            assert not kept[0].metadata.nbgrader_duplicates["ambiguous"]
