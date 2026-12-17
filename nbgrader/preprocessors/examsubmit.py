"""Mark the notebooks of an exam for submission on paper (see :mod:`nbgrader.exam_submit`)."""
from nbconvert.exporters.exporter import ResourcesDict
from nbformat.notebooknode import NotebookNode
from traitlets import Bool, Enum, List, Unicode
from typing import Tuple

from . import NbGraderPreprocessor
from ..exam_submit import ALGORITHMS, LANGUAGES, METADATA_KEY, vanilla_cells


class ExamSubmit(NbGraderPreprocessor):
    """For exams handed in on paper: the students' notebooks get a **Submit** button (in JupyterLab with nbgrader)
    that locks the notebook and shows the hash of the file, to copy on paper, and, for students without nbgrader, a
    cell at the end that does the same. Used by ``generate_assignment``, for the assignments in ``assignments`` (the
    formgrader sets it: the "Exam" box of an assignment) or for all of them."""

    assignments = List(
        Unicode(), default_value=[],
        help="The assignments that are exams: their notebooks get the Submit button.").tag(config=True)

    all_assignments = Bool(
        False, help="Give the Submit button to the notebooks of every assignment.").tag(config=True)

    algorithm = Enum(
        list(ALGORITHMS), default_value="md5",
        help="The hash that the students copy on paper (md5 is the shortest: 32 characters).").tag(config=True)

    language = Enum(
        list(LANGUAGES), default_value="en",
        help="The language of the button and of the cell for students without nbgrader.").tag(config=True)

    add_cell = Bool(
        True,
        help="Add at the end of the notebooks a cell that locks the notebook and shows its hash without nbgrader "
             "(for students who do not have the Submit button).").tag(config=True)

    def applies(self, resources: ResourcesDict) -> bool:
        assignment = resources.get("nbgrader", {}).get("assignment")
        return self.all_assignments or assignment in self.assignments

    def preprocess(self, nb: NotebookNode, resources: ResourcesDict) -> Tuple[NotebookNode, ResourcesDict]:
        if not self.applies(resources):
            return nb, resources
        nb.metadata[METADATA_KEY] = {"algorithm": self.algorithm, "language": self.language}
        # the cells of an earlier run are not added twice
        nb.cells = [cell for cell in nb.cells if METADATA_KEY not in cell.get("metadata", {})]
        if self.add_cell:
            nb.cells.extend(NotebookNode(cell) for cell in vanilla_cells(self.language, self.algorithm))
        return nb, resources

    def preprocess_cell(self, cell, resources, cell_index):
        return cell, resources
