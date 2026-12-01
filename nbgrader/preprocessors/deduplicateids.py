from .. import utils
from ..api import Gradebook, MissingEntry
from . import NbGraderPreprocessor
from nbconvert.exporters.exporter import ResourcesDict
from nbformat.notebooknode import NotebookNode
from typing import List, Optional, Tuple


class DeduplicateIds(NbGraderPreprocessor):
    """A preprocessor that keeps one cell for every nbgrader id.

    Students sometimes copy and paste nbgrader cells, which leaves several
    cells with the same id. Only one of them is kept as the nbgrader cell; the
    others lose their nbgrader metadata and become ordinary cells.

    The cell kept is, in order of preference:

    1. the one whose notebook cell id equals the id the cell had in the source
       notebook (JupyterLab gives pasted copies a new id);
    2. for answer cells: the one the student changed, or the first one if no
       or several were changed;
    3. for other cells (tests, read-only cells, whose content is restored from
       the gradebook anyway): the last one, so tests still run after the
       answers they check.
    """

    def preprocess(self, nb: NotebookNode, resources: ResourcesDict) -> Tuple[NotebookNode, ResourcesDict]:
        duplicated = utils.find_duplicate_cells(nb)
        if duplicated:
            gradebook = self._open_gradebook(resources)
            try:
                for grade_id, indices in duplicated.items():
                    self.log.warning("Cell with id '%s' exists multiple times!", grade_id)
                    uid, stub = self._source_cell_info(gradebook, resources, grade_id)
                    keep, ambiguous = self._choose_cell(nb, indices, uid, stub)
                    for idx in indices:
                        if idx != keep:
                            self._demote_copy(nb.cells[idx], grade_id)
                    # let the autograder know, so that it can ask for a manual review
                    nb.cells[keep].metadata['nbgrader_duplicates'] = {
                        'copies': len(indices) - 1,
                        'ambiguous': ambiguous
                    }
            finally:
                if gradebook is not None:
                    gradebook.close()

        return nb, resources

    def _demote_copy(self, cell: NotebookNode, grade_id: str) -> None:
        """Turn a copy into an ordinary cell, with a note saying so."""
        del cell.metadata['nbgrader']
        note = "nbgrader: copy of cell '{}' (this copy is not graded)".format(grade_id)
        if cell.cell_type == 'code':
            cell.source = "# {}\n{}".format(note, cell.source)
        elif cell.cell_type == 'markdown':
            cell.source = "*{}*\n\n{}".format(note, cell.source)

    def _open_gradebook(self, resources: ResourcesDict) -> Optional[Gradebook]:
        db_url = resources.get('nbgrader', {}).get('db_url', None)
        if db_url is None:
            return None
        return Gradebook(db_url)

    def _source_cell_info(self, gradebook: Optional[Gradebook], resources: ResourcesDict,
                          grade_id: str) -> Tuple[Optional[str], Optional[str]]:
        """The notebook cell id and the source the cell had when it was released."""
        if gradebook is None:
            return None, None
        try:
            source_cell = gradebook.find_source_cell(
                grade_id, resources['nbgrader']['notebook'], resources['nbgrader']['assignment'])
        except MissingEntry:
            return None, None
        return source_cell.cell_uid, source_cell.source

    def _choose_cell(self, nb: NotebookNode, indices: List[int], uid: Optional[str],
                     stub: Optional[str] = None) -> Tuple[int, bool]:
        """Returns the index of the cell to keep, and whether the choice was
        ambiguous (several copies of an answer cell had been changed)."""
        # 1. the cell that still has its original notebook cell id
        if uid is not None:
            for idx in indices:
                if nb.cells[idx].get('id', None) == uid:
                    return idx, False

        # 2. answer cells: the one that was changed
        if utils.is_solution(nb.cells[indices[0]]):
            changed = [idx for idx in indices if not utils.is_unanswered(nb.cells[idx], stub)]
            if len(changed) == 1:
                return changed[0], False
            if len(changed) > 1:
                return changed[0], True
            return indices[0], False

        # 3. everything else: the last one
        return indices[-1], False
