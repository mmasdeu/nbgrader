import json
import math
import os

import nbformat

from typing import Any, Optional, Tuple

from tornado import web

from .base import BaseApiHandler, check_xsrf, check_notebook_dir
from ... import utils
from ...api import MissingEntry
from ...metadata_update import upgraded_metadata
from ...preview import preview_html
from ...starter import TEMPLATES
from ...latepenalty import get_late_penalty_plugin, update_late_penalty


def _parse_number(data: dict, key: str) -> Optional[float]:
    value = data.get(key, None)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("'{}' must be a number".format(key))
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("'{}' must be a number".format(key))
    if not math.isfinite(number):
        raise ValueError("'{}' must be a finite number".format(key))
    return number


def validate_manual_grade(data: Any, max_score: float) -> Tuple[Optional[float], Optional[float]]:
    """Check the manual score and extra credit sent to the grade API.

    Returns ``(manual_score, extra_credit)`` as floats (or None) and raises a
    ``ValueError`` if they are not numbers, if the score is not between 0 and
    ``max_score``, or if the extra credit is negative."""
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object with 'manual_score' and 'extra_credit'")
    manual_score = _parse_number(data, "manual_score")
    extra_credit = _parse_number(data, "extra_credit")
    if manual_score is not None and not (0 <= manual_score <= max_score):
        raise ValueError("'manual_score' must be between 0 and {}".format(max_score))
    if extra_credit is not None and extra_credit < 0:
        raise ValueError("'extra_credit' must not be negative")
    return manual_score, extra_credit


class StatusHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    def get(self):
        self.write({"status": True})


class GradeCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self):
        submission_id = self.get_argument("submission_id")
        try:
            notebook = self.gradebook.find_submission_notebook_by_id(submission_id)
        except MissingEntry:
            raise web.HTTPError(404)
        self.write(json.dumps([g.to_dict() for g in notebook.grades]))


class CommentCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self):
        submission_id = self.get_argument("submission_id")
        try:
            notebook = self.gradebook.find_submission_notebook_by_id(submission_id)
        except MissingEntry:
            raise web.HTTPError(404)
        self.write(json.dumps([c.to_dict() for c in notebook.comments]))


class GradeHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, grade_id):
        try:
            grade = self.gradebook.find_grade_by_id(grade_id)
        except MissingEntry:
            raise web.HTTPError(404)
        self.write(json.dumps(grade.to_dict()))

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def put(self, grade_id):
        try:
            grade = self.gradebook.find_grade_by_id(grade_id)
        except MissingEntry:
            raise web.HTTPError(404)

        try:
            manual_score, extra_credit = validate_manual_grade(self.get_json_body(), grade.max_score)
        except ValueError as e:
            raise web.HTTPError(400, reason="Invalid grade: {}".format(e))

        grade.manual_score = manual_score
        grade.extra_credit = extra_credit
        if grade.manual_score is None and grade.auto_score is None:
            grade.needs_manual_grade = True
        else:
            grade.needs_manual_grade = False
        self.gradebook.db.commit()

        # the late penalty depends on the score, which has just changed
        notebook = grade.notebook
        update_late_penalty(
            self.gradebook, get_late_penalty_plugin(self.api), notebook.name,
            notebook.assignment.assignment.name, notebook.student.id, self.log)
        self.write(json.dumps(grade.to_dict()))


class CommentHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, grade_id):
        try:
            comment = self.gradebook.find_comment_by_id(grade_id)
        except MissingEntry:
            raise web.HTTPError(404)
        self.write(json.dumps(comment.to_dict()))

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def put(self, grade_id):
        try:
            comment = self.gradebook.find_comment_by_id(grade_id)
        except MissingEntry:
            raise web.HTTPError(404)

        data = self.get_json_body()
        comment.manual_comment = data.get("manual_comment", None)
        self.gradebook.db.commit()
        self.write(json.dumps(comment.to_dict()))


class FlagSubmissionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, submission_id):
        try:
            submission = self.gradebook.find_submission_notebook_by_id(submission_id)
        except MissingEntry:
            raise web.HTTPError(404)

        submission.flagged = not submission.flagged
        self.gradebook.db.commit()
        self.write(json.dumps(submission.to_dict()))


class AssignmentCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self):
        assignments = self.api.get_assignments()
        self.write(json.dumps(assignments))


class AssignmentHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, assignment_id):
        assignment = self.api.get_assignment(assignment_id)
        if assignment is None:
            raise web.HTTPError(404)
        self.write(json.dumps(assignment))

    def _save_assignment(self, assignment_id):
        data = self.get_json_body()
        if not isinstance(data, dict):
            raise web.HTTPError(400, reason="Expected a JSON object")
        try:
            duedate = utils.build_duedate(
                data.get("duedate_notimezone", None), data.get("duedate_timezone", None))
        except ValueError as e:
            raise web.HTTPError(400, reason="Invalid due date: {}".format(e))
        assignment = {"duedate": duedate}
        self.gradebook.update_or_create_assignment(assignment_id, **assignment)
        sourcedir = os.path.abspath(self.coursedir.format_path(self.coursedir.source_directory, '.', assignment_id))
        if not os.path.isdir(sourcedir):
            os.makedirs(sourcedir)
        self.write(json.dumps(self.api.get_assignment(assignment_id)))

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        """Create a new assignment. Unlike PUT, this refuses to touch an
        assignment that already exists."""
        assignment_id = assignment_id.strip()
        if not utils.is_valid_assignment_name(assignment_id):
            raise web.HTTPError(
                400, reason="Invalid assignment name: use only letters, numbers, hyphens and underscores")
        try:
            self.gradebook.find_assignment(assignment_id)
        except MissingEntry:
            pass
        else:
            raise web.HTTPError(409, reason="An assignment named '{}' already exists".format(assignment_id))
        self._save_assignment(assignment_id)

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def put(self, assignment_id):
        self._save_assignment(assignment_id.strip())


class PreviewStudentVersionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self):
        """Render the student version of a notebook (sent as JSON) as HTML."""
        data = self.get_json_body()
        if not isinstance(data, dict) or not isinstance(data.get("notebook"), dict):
            raise web.HTTPError(400, reason="Expected a JSON object with a 'notebook'")
        try:
            html = preview_html(data["notebook"], parent=self.api)
        except Exception as e:  # the preprocessors raise plain exceptions
            self.log.warning("Could not preview the student version: %s", e)
            self.write(json.dumps({"success": False, "error": str(e) or type(e).__name__}))
        else:
            self.write(json.dumps({"success": True, "html": html}))


class UpdateNotebookMetadataHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self):
        """Upgrade the nbgrader metadata of a notebook (sent as JSON), as
        ``nbgrader update`` does for a file. Nothing is written to disk."""
        data = self.get_json_body()
        if not isinstance(data, dict) or not isinstance(data.get("notebook"), dict):
            raise web.HTTPError(400, reason="Expected a JSON object with a 'notebook'")
        try:
            metadata = upgraded_metadata(data["notebook"])
        except Exception as e:
            self.log.warning("Could not update the nbgrader metadata: %s", e)
            self.write(json.dumps({"success": False, "error": str(e) or type(e).__name__}))
        else:
            self.write(json.dumps({"success": True, "metadata": metadata}))


class AddNotebookHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        """Create a new notebook in the source directory of an assignment, from
        a template: ``blank``, ``starter`` (an example of each kind of cell), ``exam`` (a complete exam), or
        ``custom`` (the file set in ``FormgradeExtension.notebook_template``)."""
        data = self.get_json_body()
        if not isinstance(data, dict):
            raise web.HTTPError(400, reason="Expected a JSON object with a 'name'")
        name = str(data.get("name", "")).strip()
        if name.endswith(".ipynb"):
            name = name[:-len(".ipynb")]
        if not utils.is_valid_assignment_name(name):
            raise web.HTTPError(
                400, reason="Invalid notebook name: use only letters, numbers, hyphens and underscores")
        template = data.get("template", "starter")

        sourcedir = os.path.abspath(
            self.coursedir.format_path(self.coursedir.source_directory, '.', assignment_id))
        if not os.path.isdir(sourcedir):
            raise web.HTTPError(404, reason="No such assignment")
        path = os.path.join(sourcedir, name + ".ipynb")
        if os.path.exists(path):
            raise web.HTTPError(409, reason="The notebook '{}.ipynb' already exists".format(name))

        if template == "custom":
            custom = self.settings['nbgrader_formgrader'].notebook_template
            if not custom or not os.path.isfile(custom):
                raise web.HTTPError(400, reason="No notebook template is configured")
            nb = nbformat.read(custom, as_version=4)
        elif template in TEMPLATES:
            nb = TEMPLATES[template]()
        else:
            raise web.HTTPError(400, reason="Unknown template '{}'".format(template))
        nbformat.write(nb, path)
        self.write(json.dumps({"success": True, "path": os.path.relpath(path, self.coursedir.root)}))


class NotebookCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, assignment_id):
        notebooks = self.api.get_notebooks(assignment_id)
        self.write(json.dumps(notebooks))


class SubmissionCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, assignment_id):
        submissions = self.api.get_submissions(assignment_id)
        self.write(json.dumps(submissions))


class SubmissionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, assignment_id, student_id):
        submission = self.api.get_submission(assignment_id, student_id)
        if submission is None:
            raise web.HTTPError(404)
        self.write(json.dumps(submission))


class SubmittedNotebookCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, assignment_id, notebook_id):
        submissions = self.api.get_notebook_submissions(assignment_id, notebook_id)
        self.write(json.dumps(submissions))


class StudentCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self):
        students = self.api.get_students()
        self.write(json.dumps(students))


class StudentHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, student_id):
        student = self.api.get_student(student_id)
        if student is None:
            raise web.HTTPError(404)
        self.write(json.dumps(student))

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def put(self, student_id):
        data = self.get_json_body()
        student = {
            "last_name": data.get("last_name", None),
            "first_name": data.get("first_name", None),
            "email": data.get("email", None),
        }
        student_id = student_id.strip()
        self.gradebook.update_or_create_student(student_id, **student)
        self.write(json.dumps(self.api.get_student(student_id)))


class StudentSubmissionCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, student_id):
        submissions = self.api.get_student_submissions(student_id)
        self.write(json.dumps(submissions))


class StudentNotebookSubmissionCollectionHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, student_id, assignment_id):
        submissions = self.api.get_student_notebook_submissions(student_id, assignment_id)
        self.write(json.dumps(submissions))


class AssignHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        result = self.api.generate_assignment(assignment_id)
        if result.get("success"):
            try:
                result["summary"] = self.api.get_assignment_summary(assignment_id)
            except Exception:
                # the summary is only a convenience
                self.log.warning("Could not summarise the assignment", exc_info=True)
        self.write(json.dumps(result))


class UnReleaseHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        self.write(json.dumps(self.api.unrelease(assignment_id)))


class ReleaseHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        self.write(json.dumps(self.api.release_assignment(assignment_id)))


class CollectHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        self.write(json.dumps(self.api.collect(assignment_id)))


class AutogradeHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id, student_id):
        self.write(json.dumps(self.api.autograde(assignment_id, student_id)))


class GenerateAllFeedbackHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        self.write(json.dumps(self.api.generate_feedback(assignment_id)))


class ReleaseAllFeedbackHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        self.write(json.dumps(self.api.release_feedback(assignment_id)))


class GenerateFeedbackHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id, student_id):
        self.write(json.dumps(self.api.generate_feedback(assignment_id, student_id)))


class ReleaseFeedbackHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id, student_id):
        self.write(json.dumps(self.api.release_feedback(assignment_id, student_id)))


default_handlers = [
    (r"/formgrader/api/status", StatusHandler),

    (r"/formgrader/api/assignments", AssignmentCollectionHandler),
    (r"/formgrader/api/preview_student_version", PreviewStudentVersionHandler),
    (r"/formgrader/api/update_notebook_metadata", UpdateNotebookMetadataHandler),
    (r"/formgrader/api/assignment/([^/]+)/notebook", AddNotebookHandler),
    (r"/formgrader/api/assignment/([^/]+)", AssignmentHandler),
    (r"/formgrader/api/assignment/([^/]+)/assign", AssignHandler),
    (r"/formgrader/api/assignment/([^/]+)/unrelease", UnReleaseHandler),
    (r"/formgrader/api/assignment/([^/]+)/release", ReleaseHandler),
    (r"/formgrader/api/assignment/([^/]+)/collect", CollectHandler),
    (r"/formgrader/api/assignment/([^/]+)/generate_feedback", GenerateAllFeedbackHandler),
    (r"/formgrader/api/assignment/([^/]+)/release_feedback", ReleaseAllFeedbackHandler),
    (r"/formgrader/api/assignment/([^/]+)/([^/]+)/generate_feedback", GenerateFeedbackHandler),
    (r"/formgrader/api/assignment/([^/]+)/([^/]+)/release_feedback", ReleaseFeedbackHandler),

    (r"/formgrader/api/notebooks/([^/]+)", NotebookCollectionHandler),

    (r"/formgrader/api/submissions/([^/]+)", SubmissionCollectionHandler),
    (r"/formgrader/api/submission/([^/]+)/([^/]+)", SubmissionHandler),
    (r"/formgrader/api/submission/([^/]+)/([^/]+)/autograde", AutogradeHandler),

    (r"/formgrader/api/submitted_notebooks/([^/]+)/([^/]+)", SubmittedNotebookCollectionHandler),
    (r"/formgrader/api/submitted_notebook/([^/]+)/flag", FlagSubmissionHandler),

    (r"/formgrader/api/grades", GradeCollectionHandler),
    (r"/formgrader/api/grade/([^/]+)", GradeHandler),

    (r"/formgrader/api/comments", CommentCollectionHandler),
    (r"/formgrader/api/comment/([^/]+)", CommentHandler),

    (r"/formgrader/api/students", StudentCollectionHandler),
    (r"/formgrader/api/student/([^/]+)", StudentHandler),

    (r"/formgrader/api/student_submissions/([^/]+)", StudentSubmissionCollectionHandler),
    (r"/formgrader/api/student_notebook_submissions/([^/]+)/([^/]+)", StudentNotebookSubmissionCollectionHandler),
]
