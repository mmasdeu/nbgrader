"""Mark the notebooks of an exam for submission on paper (see :mod:`nbgrader.exam_submit`)."""
from nbconvert.exporters.exporter import ResourcesDict
from nbformat.notebooknode import NotebookNode
from traitlets import Bool, Dict, Enum, Integer, List, Unicode
from typing import Tuple

from . import NbGraderPreprocessor
from ..exam_submit import ALGORITHMS, DEFAULT_DIGITS, LANGUAGES, METADATA_KEY, clean_digits, vanilla_cells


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
        help="The hash that the students copy on paper (md5 is the shortest: 32 characters), unless "
             "assignment_algorithms says otherwise for an exam.").tag(config=True)

    digits = Integer(
        DEFAULT_DIGITS,
        help="How many characters of the hash the students copy (the first ones; 0: all of it), unless "
             "assignment_digits says otherwise for an exam. Fewer are easier to copy but easier to forge: with 5, "
             "someone who can compute hashes can make a different file with the same code in seconds.").tag(config=True)

    assignment_algorithms = Dict(
        default_value={},
        help="The hash of each exam: {assignment: 'md5' | 'sha1' | 'sha256'} (the formgrader sets it).").tag(config=True)

    assignment_digits = Dict(
        default_value={},
        help="The number of characters of each exam: {assignment: n} (the formgrader sets it).").tag(config=True)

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
        assignment = resources.get("nbgrader", {}).get("assignment")
        algorithm = self.assignment_algorithms.get(assignment, self.algorithm)
        if algorithm not in ALGORITHMS:
            raise ValueError("Unknown hash function {!r} for {!r}: use one of {}".format(
                algorithm, assignment, ", ".join(ALGORITHMS)))
        digits = clean_digits(self.assignment_digits.get(assignment, self.digits), algorithm)
        nb.metadata[METADATA_KEY] = {"algorithm": algorithm, "language": self.language, "digits": digits}
        # the cells of an earlier run are not added twice
        nb.cells = [cell for cell in nb.cells if METADATA_KEY not in cell.get("metadata", {})]
        if self.add_cell:
            nb.cells.extend(NotebookNode(cell) for cell in vanilla_cells(self.language, algorithm, digits))
        return nb, resources

    def preprocess_cell(self, cell, resources, cell_index):
        return cell, resources
