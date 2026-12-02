"""Preview of the student version of a notebook, without touching the gradebook."""
import os
import re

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


#: MathJax 3 (the self-contained SVG build: no extra font files to load), shipped
#: with the formgrader like its other JavaScript dependencies.
MATHJAX_PATH = os.path.join(
    os.path.dirname(__file__), "server_extensions", "formgrader", "static",
    "node_modules", "mathjax", "es5", "tex-svg.js")

_MATHJAX_CONFIG = """<script>
window.MathJax = {
  tex: {
    inlineMath: [['$', '$'], ['\\\\(', '\\\\)']],
    displayMath: [['$$', '$$'], ['\\\\[', '\\\\]']],
    processEscapes: true,
    processEnvironments: true,
    tags: 'ams'
  },
  svg: {fontCache: 'global'}
};
</script>
"""


def _mathjax_scripts() -> str:
    """The MathJax configuration and library as inline ``<script>`` elements, so
    that the page renders maths without network access."""
    with open(MATHJAX_PATH, encoding="utf-8") as f:
        library = f.read()
    return _MATHJAX_CONFIG + "<script>" + library.replace("</script", "<\\/script") + "</script>\n"


def preview_html(notebook: dict, parent: Configurable = None) -> str:
    """The student version of a notebook (given as JSON) as an HTML page."""
    nb = nbformat.from_dict(notebook)
    nb = student_version(nb, parent)
    # nbconvert would load MathJax 2 from a CDN: use the bundled MathJax 3 instead
    exporter = HTMLExporter(mathjax_url="")
    body, _ = exporter.from_notebook_node(nb)
    # require.js (also loaded from a CDN) is only needed by widgets
    body = re.sub(r'<script src="https?://[^"]*require[^"]*"></script>', "", body)
    return body.replace("</head>", _mathjax_scripts() + "</head>", 1)
