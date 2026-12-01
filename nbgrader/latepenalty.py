"""Helpers for (re)computing late submission penalties.

The penalty of a notebook depends on its score, and the score changes after
autograding (when a human grader assigns manual grades), so the penalty must be
recomputed from the *current* score wherever it is used, not only while
autograding.
"""
import inspect
import logging

from traitlets.config import Configurable
from typing import Optional

from .api import Gradebook, SubmittedNotebook
from .plugins import BasePlugin


def get_late_penalty_plugin(parent: Configurable) -> BasePlugin:
    """Create the late penalty plugin selected in the configuration
    (``AssignLatePenalties.plugin_class``), using ``parent`` as the source of
    the configuration."""
    # imported here to avoid a circular import
    from .preprocessors.latesubmissions import AssignLatePenalties
    preprocessor = AssignLatePenalties(parent=parent)
    preprocessor.init_plugin()
    return preprocessor.plugin_inst


def check_late_penalty(notebook: SubmittedNotebook, penalty: float, log: logging.Logger) -> float:
    """Keep the penalty between zero and the score of the notebook."""
    msg = "(Penalty {}) Adjusting late submission penalty from {} to {}."
    if penalty < 0:
        log.warning(msg.format("< 0", penalty, 0))
        return 0

    if penalty > notebook.score:
        log.warning(msg.format("> score", penalty, notebook.score))
        return notebook.score

    return penalty


def _accepts_max_score(plugin: BasePlugin) -> bool:
    """Whether the plugin can be given ``max_score``: plugins written for earlier
    versions of nbgrader only have ``(student_id, score, total_seconds_late)``."""
    try:
        parameters = inspect.signature(plugin.late_submission_penalty).parameters
    except (TypeError, ValueError):
        return False
    return "max_score" in parameters or any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values())


def update_late_penalty(
    gradebook: Gradebook,
    plugin: BasePlugin,
    notebook_id: str,
    assignment_id: str,
    student_id: str,
    log: logging.Logger
) -> Optional[float]:
    """Compute the late penalty of a submitted notebook from its current score
    and store it in the gradebook. Returns the penalty (None if there is none)."""
    submission = gradebook.find_submission(assignment_id, student_id)
    notebook = gradebook.find_submission_notebook(notebook_id, assignment_id, student_id)

    # reset to None (zero)
    notebook.late_submission_penalty = None

    if submission.total_seconds_late > 0:
        log.warning("{} is {} seconds late".format(submission, submission.total_seconds_late))

        extra = {"max_score": notebook.max_score} if _accepts_max_score(plugin) else {}
        late_penalty = plugin.late_submission_penalty(
            student_id, notebook.score, submission.total_seconds_late, **extra)
        log.warning("Late submission penalty: {}".format(late_penalty))

        if late_penalty is not None:
            notebook.late_submission_penalty = check_late_penalty(notebook, late_penalty, log)

    gradebook.db.commit()
    return notebook.late_submission_penalty
