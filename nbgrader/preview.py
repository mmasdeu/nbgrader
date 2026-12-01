"""Preview of the student version of a notebook, without touching the gradebook."""
import nbformat

from nbconvert import HTMLExporter
from nbformat.notebooknode import NotebookNode
from traitlets.config import Configurable
from typing import Any, Dict

from .preprocessors import (
    LockCells,
    ClearSolutions,
    ClearOutput,
    ClearHiddenTests,
    ClearMarkScheme,
)

#: The preprocessors of ``generate_assignment`` that do not need the gradebook,
#: in the same order.
PREVIEW_PREPROCESSORS = [
    LockCells,
    ClearSolutions,
    ClearOutput,
    ClearHiddenTests,
    ClearMarkScheme,
]


def student_version(nb: NotebookNode, parent: Configurable = None) -> NotebookNode:
    """Return the notebook as ``nbgrader generate_assignment`` would release it
    (solutions replaced, hidden tests and marking schemes removed, cells locked),
    without the steps that need the gradebook.

    The notebook is modified in place. Raises the errors the preprocessors raise,
    e.g. a ``RuntimeError`` for a solution region that is never closed.
    """
    resources = {}  # type: Dict[str, Any]
    for preprocessor in PREVIEW_PREPROCESSORS:
        # configuration (e.g. the code stubs) is handled by traitlets
        nb, resources = preprocessor(parent=parent)(nb, resources)
    return nb


def preview_html(notebook: dict, parent: Configurable = None) -> str:
    """The student version of a notebook (given as JSON) as an HTML page."""
    nb = nbformat.from_dict(notebook)
    nb = student_version(nb, parent)
    body, _ = HTMLExporter().from_notebook_node(nb)
    return body
