from typing import Any, Dict, Tuple

from nbformat.notebooknode import NotebookNode

from . import NbGraderPreprocessor
from ..nbgraderformat import MetadataValidator
from ..nbgraderformat.common import BaseMetadataValidator


def needs_upgrade(cell: NotebookNode, schema_version: int = MetadataValidator.schema_version) -> bool:
    """Does the cell have nbgrader metadata of an older version of the format?"""
    meta = cell.metadata.get("nbgrader")
    return bool(meta) and meta.get("schema_version", 0) < schema_version


def upgrade_notebook(nb: NotebookNode) -> int:
    """Bring the nbgrader metadata of the cells of a notebook to the current version, in memory. Cells that are up to
    date are not touched. Returns the number of cells that were upgraded."""
    validator: BaseMetadataValidator = MetadataValidator()
    count = 0
    for cell in nb.cells:
        if needs_upgrade(cell, validator.schema_version):
            validator.upgrade_cell_metadata(cell)
            count += 1
    return count


class UpgradeMetadata(NbGraderPreprocessor):
    """A preprocessor that upgrades the metadata of notebooks written for an older version of nbgrader.

    It works on the notebook in memory: the file that was read is not changed (``nbgrader update`` changes files), and
    what nbgrader writes has the current format. It is the first step of the converters, so that notebooks and
    assignments of earlier versions are used as they are, instead of stopping with a request to run ``nbgrader update``.
    """

    def preprocess(self, nb: NotebookNode, resources: Dict[str, Any]) -> Tuple[NotebookNode, Dict[str, Any]]:
        count = upgrade_notebook(nb)
        if count:
            self.log.warning(
                "%d cell(s) of the notebook have nbgrader metadata of an older version: upgraded (the original file is "
                "not changed; `nbgrader update` would change it)", count)
        return nb, resources
