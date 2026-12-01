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
        groups = {}
        for idx, cell in enumerate(nb.cells):
            if utils.is_grade(cell) or utils.is_solution(cell) or utils.is_locked(cell):
                groups.setdefault(cell.metadata.nbgrader['grade_id'], []).append(idx)

        duplicated = {k: v for k, v in groups.items() if len(v) > 1}
        if duplicated:
            gradebook = self._open_gradebook(resources)
            try:
                for grade_id, indices in duplicated.items():
                    self.log.warning("Cell with id '%s' exists multiple times!", grade_id)
                    uid = self._source_cell_uid(gradebook, resources, grade_id)
                    keep = self._choose_cell(nb, indices, uid)
                    for idx in indices:
                        if idx != keep:
                            del nb.cells[idx].metadata['nbgrader']
            finally:
                if gradebook is not None:
                    gradebook.close()

        return nb, resources

    def _open_gradebook(self, resources: ResourcesDict) -> Optional[Gradebook]:
        db_url = resources.get('nbgrader', {}).get('db_url', None)
        if db_url is None:
            return None
        return Gradebook(db_url)

    def _source_cell_uid(self, gradebook: Optional[Gradebook], resources: ResourcesDict,
                         grade_id: str) -> Optional[str]:
        if gradebook is None:
            return None
        try:
            source_cell = gradebook.find_source_cell(
                grade_id, resources['nbgrader']['notebook'], resources['nbgrader']['assignment'])
        except MissingEntry:
            return None
        return source_cell.cell_uid

    def _choose_cell(self, nb: NotebookNode, indices: List[int], uid: Optional[str]) -> int:
        # 1. the cell that still has its original notebook cell id
        if uid is not None:
            for idx in indices:
                if nb.cells[idx].get('id', None) == uid:
                    return idx

        # 2. answer cells: the one that was changed
        if utils.is_solution(nb.cells[indices[0]]):
            changed = [
                idx for idx in indices
                if nb.cells[idx].metadata.nbgrader.get('checksum', None) != utils.compute_checksum(nb.cells[idx])
            ]
            if len(changed) == 1:
                return changed[0]
            return changed[0] if changed else indices[0]

        # 3. everything else: the last one
        return indices[-1]
