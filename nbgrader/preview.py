"""Preview of the student version of a notebook, without touching the gradebook."""
import html
import os
import re

import nbformat

from nbconvert import HTMLExporter
from nbformat.notebooknode import NotebookNode
from nbformat.v4 import new_markdown_cell
from traitlets.config import Configurable
from typing import Any, Dict

from .preprocessors import (
    SplitCells,
    LockCells,
    ClearSolutions,
    ClearOutput,
    ClearHiddenTests,
    ClearMarkScheme,
)

#: The preprocessors of ``generate_assignment`` that do not need the gradebook,
#: in the same order.
PREVIEW_PREPROCESSORS = [
    SplitCells,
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


#: The first line of the answer cell of a multiple choice question, as written by the
#: Create assignment tool (src/create_assignment/choice.ts, HEADER).
CHOICE_HEADER = '# Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".'

_CHOICE_OPTION = re.compile(r"^#   ([A-J])\) ?(.*)$")

_CHOICE_CSS = """<style>
.nbgrader-ChoiceBox { margin: 8px 0; padding: 10px 12px; border: 1px solid #ccc; border-radius: 6px;
  font-family: sans-serif; font-size: 14px; }
.nbgrader-ChoiceBox-title { margin-bottom: 8px; font-weight: bold; color: #666; font-size: 11px;
  text-transform: uppercase; letter-spacing: 0.04em; }
.nbgrader-ChoiceBox-option { display: flex; align-items: center; gap: 10px; margin: 4px 0; padding: 8px 10px;
  border: 1px solid #ddd; border-radius: 6px; cursor: pointer; }
.nbgrader-ChoiceBox-option:hover { background: #f3f3f3; }
.nbgrader-ChoiceBox-option:has(input:checked) { border-color: #1976d2; background: #e8f1fb; }
.nbgrader-ChoiceBox-option input { margin: 0; }
.nbgrader-ChoiceBox-letter { flex: 0 0 auto; width: 24px; height: 24px; line-height: 24px; text-align: center;
  border-radius: 50%; font-weight: bold; background: #ddd; }
.nbgrader-ChoiceBox-option:has(input:checked) .nbgrader-ChoiceBox-letter { color: #fff; background: #1976d2; }
</style>
"""


def choice_question(source: str):
    """The question (Markdown) and the options of a multiple choice question, read
    from the source of its answer cell, or None if the cell is not one.

    The question is in the comments after the header, and the options are the last
    lines of the comments (A), B), ... in order), as in choice.ts."""
    lines = source.split("\n")
    if lines[0] != CHOICE_HEADER:
        return None
    end = 1
    while end < len(lines) and lines[end].startswith("#"):
        end += 1
    comments = lines[1:end]
    for start in range(len(comments) - 1, -1, -1):
        first = _CHOICE_OPTION.match(comments[start])
        if not first or first.group(1) != "A":
            continue
        options = []
        for line in comments[start:]:
            match = _CHOICE_OPTION.match(line)
            if not match or match.group(1) != "ABCDEFGHIJ"[len(options)]:
                break
            options.append(match.group(2))
        else:
            if len(options) >= 2:
                question = "\n".join(
                    line[2:] if line.startswith("# ") else line[1:] for line in comments[:start]).rstrip()
                return question, options
    return None


def choice_options(source: str):
    """The options of a multiple choice question (see ``choice_question``), or None."""
    parsed = choice_question(source)
    return parsed[1] if parsed else None


def _choice_box(options, name: str) -> str:
    rows = "".join(
        '<label class="nbgrader-ChoiceBox-option"><input type="radio" name="{name}">'
        '<span class="nbgrader-ChoiceBox-letter">{letter}</span><span>{text}</span></label>'.format(
            name=name, letter="ABCDEFGHIJ"[i], text=html.escape(text))
        for i, text in enumerate(options))
    return ('<div class="nbgrader-ChoiceBox"><div class="nbgrader-ChoiceBox-title">Choose one option</div>'
            + rows + "</div>")


def show_choice_questions(nb: NotebookNode) -> bool:
    """Replace the answer cells of multiple choice questions by the list of options
    that the students see in JupyterLab (the preview cannot be interacted with: it
    only shows how the question looks). Returns True if there was one."""
    found = False
    for i, cell in enumerate(nb.cells):
        parsed = choice_question(cell.source) if cell.cell_type == "code" else None
        if parsed is not None:
            question, options = parsed
            # the question is Markdown, followed by the options as a block of HTML
            text = (question + "\n\n" if question.strip() else "") + _choice_box(options, "choice-{}".format(i))
            nb.cells[i] = new_markdown_cell(text)
            found = True
    return found


def preview_html(notebook: dict, parent: Configurable = None) -> str:
    """The student version of a notebook (given as JSON) as an HTML page."""
    nb = nbformat.from_dict(notebook)
    nb = student_version(nb, parent)
    choices = show_choice_questions(nb)
    # nbconvert would load MathJax 2 from a CDN: use the bundled MathJax 3 instead
    exporter = HTMLExporter(mathjax_url="")
    body, _ = exporter.from_notebook_node(nb)
    # require.js (also loaded from a CDN) is only needed by widgets
    body = re.sub(r'<script src="https?://[^"]*require[^"]*"></script>', "", body)
    head = _mathjax_scripts() + (_CHOICE_CSS if choices else "")
    return body.replace("</head>", head + "</head>", 1)
