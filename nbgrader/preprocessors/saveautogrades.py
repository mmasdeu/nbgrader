from textwrap import dedent
from traitlets import Bool, Enum

from .. import utils
from ..api import Gradebook, MissingEntry
from . import NbGraderPreprocessor
from nbconvert.exporters.exporter import ResourcesDict
from nbformat.notebooknode import NotebookNode
from typing import Optional, Tuple


class SaveAutoGrades(NbGraderPreprocessor):
    """Preprocessor for saving out the autograder grades into a database"""

    fail_on_stderr = Bool(
        True,
        help=dedent(
            """
            Whether output on stderr (e.g. a warning, a progress bar or logging
            output) gives a test cell no credit. If False, only errors do.
            """
        )
    ).tag(config=True)

    unparseable_output = Enum(
        ["full", "manual", "zero"],
        default_value="full",
        help=dedent(
            """
            What to do when a test cell outputs a value that cannot be used as a
            score (it is not a single number between 0 and the points of the
            cell, or True/False):
                'full': give the cell full credit (the current default, which will
                    change to 'manual' in a future release);
                'manual': give no automatic score and ask for a manual grade;
                'zero': give no credit.
            """
        )
    ).tag(config=True)

    def preprocess(self, nb: NotebookNode, resources: ResourcesDict) -> Tuple[NotebookNode, ResourcesDict]:
        # pull information from the resources
        self.notebook_id = resources['nbgrader']['notebook']
        self.assignment_id = resources['nbgrader']['assignment']
        self.student_id = resources['nbgrader']['student']
        self.db_url = resources['nbgrader']['db_url']

        # connect to the database
        self.gradebook = Gradebook(self.db_url)

        with self.gradebook:
            # process the cells
            nb, resources = super(SaveAutoGrades, self).preprocess(nb, resources)

        return nb, resources

    def _stub_source(self, cell: NotebookNode) -> Optional[str]:
        """The source of the cell as students received it (the gradebook keeps the
        student version, because SaveCells runs after ClearSolutions), if known."""
        try:
            return self.gradebook.find_source_cell(
                cell.metadata['nbgrader']['grade_id'], self.notebook_id, self.assignment_id).source
        except MissingEntry:
            return None

    def _add_score(self, cell: NotebookNode, resources: ResourcesDict) -> None:
        """Graders can override the autograder grades, and may need to
        manually grade written solutions anyway. This function adds
        score information to the database if it doesn't exist. It does
        NOT override the 'score' field, as this is the manual score
        that might have been provided by a grader.

        """
        # these are the fields by which we will identify the score
        # information
        grade = self.gradebook.find_grade(
            cell.metadata['nbgrader']['grade_id'],
            self.notebook_id,
            self.assignment_id,
            self.student_id)

        # determine what the grade is
        auto_score, _ = utils.determine_grade(
            cell, self.log, self.unparseable_output, self.fail_on_stderr,
            stub_source=self._stub_source(cell) if utils.is_solution(cell) else None)
        grade.auto_score = auto_score

        # if there was previously a manual grade, or if there is no autograder
        # score, then we should mark this as needing review
        if (grade.manual_score is not None) or (grade.auto_score is None):
            grade.needs_manual_grade = True
        else:
            grade.needs_manual_grade = False

        self.gradebook.db.commit()

    def _add_comment(self, cell: NotebookNode, resources: ResourcesDict) -> None:
        comment = self.gradebook.find_comment(
            cell.metadata['nbgrader']['grade_id'],
            self.notebook_id,
            self.assignment_id,
            self.student_id)
        if utils.is_unanswered(cell, self._stub_source(cell)) and not utils.is_task(cell):
            comment.auto_comment = "No response."
        else:
            comment.auto_comment = None

        self.gradebook.db.commit()

    def _flag_duplicates(self, cell: NotebookNode, duplicates: dict) -> None:
        """The student pasted copies of this answer cell. Only the original was
        graded, so ask a human to have a look at the submission."""
        grade_id = cell.metadata['nbgrader']['grade_id']
        copies = duplicates.get('copies', 1)
        message = (
            "This cell was copied {} time(s) in the submission. Only one cell was "
            "graded; please check the copies.".format(copies))
        if duplicates.get('ambiguous'):
            message += " Several copies had been edited, so the cell that was graded may be the wrong one."
        self.log.warning("Cell '%s': %s", grade_id, message)

        comment = self.gradebook.find_comment(
            grade_id, self.notebook_id, self.assignment_id, self.student_id)
        comment.auto_comment = message if not comment.auto_comment else comment.auto_comment + "\n" + message

        if utils.is_grade(cell):
            grade = self.gradebook.find_grade(
                grade_id, self.notebook_id, self.assignment_id, self.student_id)
            grade.needs_manual_grade = True

        notebook = self.gradebook.find_submission_notebook(
            self.notebook_id, self.assignment_id, self.student_id)
        notebook.flagged = True
        self.gradebook.db.commit()

    def preprocess_cell(self,
                        cell: NotebookNode,
                        resources: ResourcesDict,
                        cell_index: int
                        ) -> Tuple[NotebookNode, ResourcesDict]:
        # if it's a grade cell, the add a grade
        if utils.is_grade(cell):
            self._add_score(cell, resources)

        if utils.is_solution(cell):
            self._add_comment(cell, resources)

        if utils.is_task(cell):
            self._add_comment(cell, resources)

        # the marker is only meant for this preprocessor; never keep it
        duplicates = cell.metadata.pop('nbgrader_duplicates', None)
        if duplicates and utils.is_solution(cell):
            self._flag_duplicates(cell, duplicates)

        return cell, resources
