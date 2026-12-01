"""Upgrade the nbgrader metadata of a notebook that is held in memory."""
import nbformat

from typing import Any, Dict, List, Optional

from .nbgraderformat import MetadataValidator


def upgraded_metadata(notebook: Dict[str, Any]) -> List[Optional[Dict[str, Any]]]:
    """Upgrade the nbgrader metadata of the cells of a notebook (given as JSON) to
    the current format, like ``nbgrader update`` does for a file.

    Returns, for each cell, its new ``nbgrader`` metadata, or None if the cell no
    longer has any. Raises a ``ValidationError`` if the result is not valid.
    """
    nb = nbformat.from_dict(notebook)
    validator = MetadataValidator()
    nb = validator.upgrade_notebook_metadata(nb)
    validator.validate_nb(nb)
    return [
        dict(cell.metadata["nbgrader"]) if "nbgrader" in cell.metadata else None
        for cell in nb.cells
    ]
