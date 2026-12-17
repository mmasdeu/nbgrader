import io
import json
import math
import os
import zipfile

import nbformat

from typing import Any, Optional, Tuple

from tornado import web

from .base import BaseApiHandler, check_xsrf, check_notebook_dir
from ... import utils
from ...api import MissingEntry
from ...metadata_update import upgraded_metadata
from ...preview import preview_html
from ...starter import KNOWN_KERNELS, TEMPLATE_CHOICES, TEMPLATES, new_notebook_from_template
from ...latepenalty import get_late_penalty_plugin, update_late_penalty
from ...moodle.profile import ProfileError, complete_course, create_course, has_header, valid_course_id
from ...moodle.profile import PROFILES, LANGUAGE_NAMES
from ...distribution import METHODS, create_exchange_folder, write_options
from ... import courses, exam_submit, progress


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
        if isinstance(data.get("exam_submit"), bool):
            self._set_exam(assignment_id, data["exam_submit"], data.get("exam_algorithm"), data.get("exam_digits"))
        self.write(json.dumps(self.api.get_assignment(assignment_id)))

    def _set_exam(self, assignment_id, exam, algorithm=None, digits=None):
        """Add the assignment to ``ExamSubmit.assignments`` (its notebooks get the Submit button), with its hash
        function and the number of characters that the students copy (``ExamSubmit.assignment_algorithms`` and
        ``assignment_digits``), or remove it, in the block of options that the formgrader writes in
        nbgrader_config.py."""
        if exam:
            algorithm = algorithm or "md5"
            if algorithm not in exam_submit.ALGORITHMS:
                raise web.HTTPError(400, reason="Unknown hash function '{}'".format(algorithm))
            if digits is None:
                digits = exam_submit.DEFAULT_DIGITS
            if isinstance(digits, bool) or not isinstance(digits, int) or digits < 0:
                raise web.HTTPError(400, reason="The number of characters must be a whole number")
            digits = exam_submit.clean_digits(digits, algorithm)
        config = self.settings['nbgrader_formgrader'].distribution_config()
        section = config["ExamSubmit"] if "ExamSubmit" in config else {}
        names = exam_submit.exam_assignments(config)
        algorithms = dict(section.get("assignment_algorithms", {}) or {})
        lengths = dict(section.get("assignment_digits", {}) or {})
        if exam:
            names = sorted(set(names) | {assignment_id})
            algorithms[assignment_id] = algorithm
            lengths[assignment_id] = digits
        else:
            names = [name for name in names if name != assignment_id]
            algorithms.pop(assignment_id, None)
            lengths.pop(assignment_id, None)
        write_options(os.path.join(self.coursedir.root, "nbgrader_config.py"), {
            "ExamSubmit.assignments": names or None,
            "ExamSubmit.assignment_algorithms": algorithms or None,
            "ExamSubmit.assignment_digits": lengths or None,
        })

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


def _kernel_specs(handler):
    """The kernels of the server where the formgrader runs (its own kernel spec manager: with nb_conda_kernels, for
    example, the kernels are called ``conda-env-...``), or ``{}`` if they cannot be read."""
    try:
        manager = handler.kernel_spec_manager
        specs = manager.get_all_specs()
        if hasattr(specs, "__await__"):   # an asynchronous manager: read them directly
            specs.close()
            raise TypeError
        return specs
    except Exception:
        try:
            from jupyter_client.kernelspec import KernelSpecManager
            return KernelSpecManager().get_all_specs()
        except Exception:
            return {}


def _template_kernels(specs):
    """The kernels offered for the templates (their code is Python; SageMath is Python too), SageMath first, and the
    one to preselect: ``[{name, display_name, installed}], default``."""
    found = []
    for name, info in specs.items():
        spec = info.get("spec", {})
        language = str(spec.get("language", "")).lower()
        if language in ("python", "sage"):
            found.append({"name": name, "display_name": spec.get("display_name", name), "installed": True,
                          "language": language})
    if not found:
        found = [dict(spec, installed=False) for spec in KNOWN_KERNELS.values()]
    found.sort(key=lambda k: (k["language"] != "sage", k["name"] not in KNOWN_KERNELS, k["display_name"].lower()))
    default = found[0]["name"]
    for name in ("sagemath", "python3"):
        if any(k["name"] == name and k["installed"] for k in found):
            default = name
            break
    return [{key: k[key] for key in ("name", "display_name", "installed")} for k in found], default


class NotebookTemplatesHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    def get(self):
        """The templates of the "+ notebook" dialog, and the kernels it offers (the Python and SageMath kernels of the
        server, SageMath first), with the one to preselect."""
        specs = _kernel_specs(self)
        templates = [
            {"name": name, "label": label, "group": group, "kernel": kernel}
            for name, label, group, kernel in TEMPLATE_CHOICES]
        custom = self.settings['nbgrader_formgrader'].notebook_template
        if custom and os.path.isfile(custom):
            templates.insert(0, {"name": "custom", "label": os.path.basename(custom), "group": "Configured",
                                 "kernel": ""})
        kernels, default = _template_kernels(specs)
        self.write(json.dumps({"templates": templates, "kernels": kernels, "default_kernel": default}))


class ProgressHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        """Record a step done outside nbgrader (``{"event": "handed_out" | "given_back", "done": true | false}``),
        see :mod:`nbgrader.progress`; answers with the assignment."""
        data = self.get_json_body()
        if not isinstance(data, dict) or data.get("event") not in progress.EVENTS:
            raise web.HTTPError(400, reason="Expected an event: " + ", ".join(progress.EVENTS))
        if self.api.get_assignment(assignment_id) is None:
            raise web.HTTPError(404, reason="No such assignment")
        progress.mark(self.coursedir.root, assignment_id, data["event"], data.get("done", True) is not False)
        self.write(json.dumps(self.api.get_assignment(assignment_id)))


class CoursesHandler(BaseApiHandler):
    """The courses that the formgrader can open (the course switcher of its pages, see :mod:`nbgrader.courses`): the
    current one, the courses found in the folder of Jupyter, and the ones opened recently."""

    def server_root(self):
        return os.path.abspath(self.settings.get("server_root_dir") or os.getcwd())

    @web.authenticated
    @check_xsrf
    def get(self):
        root = self.server_root()
        current = courses.describe(self.coursedir.root, root)
        found = courses.discover(root)
        known = {c["path"] for c in found} | {current["path"]}
        recent = [courses.describe(p, root) for p in courses.recent()
                  if p not in known and os.path.isdir(p) and courses.inside(p, root) and courses.is_course(p)]
        self.write(json.dumps({"root": root, "current": current, "found": found, "recent": recent}))

    @web.authenticated
    @check_xsrf
    def post(self):
        """Check a folder typed by the instructor (relative to the folder of Jupyter): where it is, and whether it
        is a course already (if not, the formgrader can set it up)."""
        data = self.get_json_body() or {}
        relative = str(data.get("path", "")).strip().strip("/")
        root = self.server_root()
        path = os.path.abspath(os.path.join(root, relative))
        if not courses.inside(path, root):
            raise web.HTTPError(400, reason="The folder must be inside the folder of Jupyter")
        if not os.path.isdir(path):
            raise web.HTTPError(404, reason="No such folder: {}".format(relative or "."))
        self.write(json.dumps(courses.describe(path, root)))


class CourseSettingsHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self):
        """The settings of the course, explained (the "Course settings" dialog of the formgrader)."""
        from .course_settings import describe
        config, files = self.settings['nbgrader_formgrader'].load_config_and_files()
        self.write(json.dumps(describe(config, files, self.coursedir.root)))


class SubmissionHashesHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def get(self, assignment_id):
        """The hashes of the submitted notebooks of an assignment, to compare with what the students copied on
        paper (see :mod:`nbgrader.exam_submit`), with the names of the students. ``?format=csv`` gives a CSV file."""
        config = self.settings['nbgrader_formgrader'].distribution_config()
        algorithm = self.get_argument("algorithm", exam_submit.exam_algorithm(config, assignment_id))
        if algorithm not in exam_submit.ALGORITHMS:
            raise web.HTTPError(400, reason="Unknown hash function '{}'".format(algorithm))
        digits = exam_submit.clean_digits(exam_submit.exam_digits(config, assignment_id), algorithm)
        rows = exam_submit.submission_hashes(self.coursedir, assignment_id, algorithm, digits)
        names = {}
        try:
            for student in self.gradebook.students:
                names[student.id] = (student.last_name or "", student.first_name or "")
        except Exception:
            pass
        for row in rows:
            last, first = names.get(row["student"], ("", ""))
            row["last_name"], row["first_name"] = last, first
        rows.sort(key=lambda row: (row["last_name"].lower(), row["first_name"].lower(), row["student"], row["notebook"]))
        if self.get_argument("format", "json") == "csv":
            import csv
            import io
            out = io.StringIO()
            writer = csv.writer(out)
            writer.writerow(["student", "last_name", "first_name", "notebook", "algorithm", "code", "hash"])
            for row in rows:
                writer.writerow([row["student"], row["last_name"], row["first_name"], row["notebook"],
                                 row["algorithm"], row["code"], row["hash"]])
            self.set_header("Content-Type", "text/csv; charset=utf-8")
            self.set_header("Content-Disposition", 'attachment; filename="{}_hashes.csv"'.format(assignment_id))
            self.write(out.getvalue())
            return
        self.write(json.dumps({"algorithm": algorithm, "digits": digits, "hashes": rows}))


class AddNotebookHandler(BaseApiHandler):
    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        """Create a new notebook in the source directory of an assignment, from
        a template: a key of ``nbgrader.starter.TEMPLATES`` (``blank``, ``starter``, ``exam``, the Catalan ``ca_*``,
        ...) or ``custom`` (the file set in ``FormgradeExtension.notebook_template``). ``kernel`` (optional) is the
        kernel of the notebook (``python3``, ``sagemath``, or any installed kernel), for the templates that are not
        written for a kernel of their own."""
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
        kernel = data.get("kernel") or None
        specs = _kernel_specs(self) if kernel else {}
        if kernel is not None and kernel not in specs and kernel not in KNOWN_KERNELS:
            raise web.HTTPError(400, reason="Unknown kernel '{}'".format(kernel))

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
            nb = new_notebook_from_template(template, kernel, specs)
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


class DistributionHandler(BaseApiHandler):
    """How the students get the assignments (see :mod:`nbgrader.distribution`): what is set up, and the choice of
    the instructor, which is written in the configuration file of the course."""

    def state(self):
        api = self.api
        state = dict(api.distribution_state)
        config_path = os.path.join(self.coursedir.root, "nbgrader_config.py")
        state["config_file"] = config_path
        state["config_exists"] = os.path.isfile(config_path)
        state["languages"] = LANGUAGE_NAMES
        state["course_folder"] = os.path.basename(os.path.normpath(self.coursedir.root))
        # does the course have the header of the notebooks (name, last name, NIU) that a Moodle course needs?
        config = self.settings['nbgrader_formgrader'].distribution_config()
        state["moodle_header"] = has_header(self.coursedir.root, config)
        return state

    @web.authenticated
    @check_notebook_dir
    def get(self):
        self.write(json.dumps(self.state()))

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self):
        data = self.get_json_body()
        if not isinstance(data, dict) or data.get("method") not in METHODS:
            raise web.HTTPError(400, reason="Choose one of: " + ", ".join(METHODS))
        method = data["method"]
        root = self.coursedir.root
        config_path = os.path.join(root, "nbgrader_config.py")
        # the Moodle option of an earlier choice goes (the method written here decides)
        options = {"FormgradeExtension.distribution": method, "FormgradeExtension.moodle": None}
        messages = []

        if method == "moodle":
            options["FormgradeExtension.moodle"] = True
            language = str(data.get("language", "ca"))
            if language not in PROFILES:
                raise web.HTTPError(400, reason="Unknown language")
            course_id = str(data.get("course_id", "")).strip()
            if course_id and not valid_course_id(course_id):
                raise web.HTTPError(400, reason="Invalid course name: use letters, digits, spaces, dots, hyphens "
                                                "and underscores (at most 64)")
            if not os.path.isfile(config_path):
                # a new course: the whole profile (header of the notebooks, stubs, guide)
                try:
                    create_course(root, language, course_id)
                except ProfileError as e:
                    raise web.HTTPError(400, reason=str(e).replace("\n", " "))
                messages.append("The course was set up for Moodle (configuration, header of the notebooks, guide).")
            else:
                if course_id:
                    options["CourseDirectory.course_id"] = course_id
                    self.coursedir.course_id = course_id
                if data.get("header") is True:
                    # a course with a configuration already: add what is missing, replace nothing
                    config = self.settings['nbgrader_formgrader'].distribution_config()
                    try:
                        written, added = complete_course(root, language, config)
                    except ProfileError as e:
                        raise web.HTTPError(400, reason=str(e).replace("\n", " "))
                    options.update(added)
                    if written:
                        messages.append("Written: {}.".format(", ".join(os.path.relpath(p, root) for p in written)))
                    if "IncludeHeaderFooter.header" in added:
                        messages.append("The notebooks of the students will start with the header "
                                        "(source/header.ipynb): generate the assignments again.")

        elif method == "exchange":
            course_id = str(data.get("course_id", "")).strip()
            if course_id:
                if not valid_course_id(course_id):
                    raise web.HTTPError(400, reason="Invalid course id: use letters, digits, spaces, dots, "
                                                    "hyphens and underscores")
                options["CourseDirectory.course_id"] = course_id
                self.coursedir.course_id = course_id
            exchange_root = str(data.get("exchange_root", "")).strip()
            if exchange_root:
                if not os.path.isabs(exchange_root) or "\n" in exchange_root:
                    raise web.HTTPError(400, reason="The exchange folder must be an absolute path")
                options["Exchange.root"] = exchange_root
                if data.get("create_folder") is True and not os.path.isdir(exchange_root):
                    problem = create_exchange_folder(exchange_root)
                    if problem:
                        messages.append(problem)
                    else:
                        messages.append("Created the exchange folder {}.".format(exchange_root))

        write_options(config_path, options)
        state = self.state()
        state["messages"] = messages
        self.write(json.dumps(state))


class MoodleHandler(BaseApiHandler):
    """Base of the handlers of the buttons that work with Moodle (see ``nbgrader.moodle``)."""

    def check_moodle(self, assignment_id):
        """Moodle must be enabled, and the assignment must be a name, not a path."""
        if not self.settings['nbgrader_formgrader'].moodle_enabled():
            raise web.HTTPError(404, reason="Moodle is not enabled (FormgradeExtension.moodle)")
        if (not assignment_id or assignment_id != os.path.basename(assignment_id)
                or assignment_id.startswith(".") or "\\" in assignment_id):
            raise web.HTTPError(400, reason="Invalid assignment name")
        return assignment_id

    def send_file(self, path, name=None, content_type="application/octet-stream"):
        """Send a file of the course as a download."""
        if not os.path.isfile(path):
            raise web.HTTPError(404, reason="File not found: {}".format(os.path.relpath(path, self.coursedir.root)))
        name = name or os.path.basename(path)
        self.set_header("Content-Type", content_type)
        self.set_header("Content-Disposition", "attachment; filename*=UTF-8''{}".format(
            web.escape.url_escape(name, plus=False)))
        with open(path, "rb") as f:
            self.write(f.read())


class MoodleReleaseHandler(MoodleHandler):
    """The generated assignment (``release/<assignment>``), to upload to Moodle: the notebook itself if it
    is a single one, a zip file otherwise."""

    @web.authenticated
    @check_notebook_dir
    def get(self, assignment_id):
        self.check_moodle(assignment_id)
        folder = self.coursedir.format_path(self.coursedir.release_directory, ".", assignment_id)
        files = sorted(
            f for f in os.listdir(folder) if not f.startswith(".") and os.path.isfile(os.path.join(folder, f))
        ) if os.path.isdir(folder) else []
        if not files:
            raise web.HTTPError(404, reason="Generate the assignment first: there is nothing in the release folder")
        # the next step of the assignment is to import the submissions (see nbgrader.progress)
        progress.mark(self.coursedir.root, assignment_id, "handed_out")
        if len(files) == 1:
            self.send_file(os.path.join(folder, files[0]))
            return
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
            for root, _, names in os.walk(folder):
                for name in sorted(names):
                    if not name.startswith("."):
                        full = os.path.join(root, name)
                        z.write(full, os.path.relpath(full, folder))
        self.set_header("Content-Type", "application/zip")
        self.set_header("Content-Disposition", "attachment; filename*=UTF-8''{}.zip".format(
            web.escape.url_escape(assignment_id, plus=False)))
        self.write(buffer.getvalue())


class MoodleImportHandler(MoodleHandler):
    """Collect the submissions from the zip and the worksheet that were downloaded from Moodle and are sent
    here (as ``zip`` and ``csv``), as ``nbgrader moodle_collect`` does for the files of ``imports/``."""

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        self.check_moodle(assignment_id)
        files = self.request.files
        try:
            zip_body = files["zip"][0]["body"]
            csv_body = files["csv"][0]["body"]
        except (KeyError, IndexError):
            raise web.HTTPError(400, reason="Send the zip of the submissions and the worksheet (CSV) of Moodle")
        if not zipfile.is_zipfile(io.BytesIO(zip_body)):
            raise web.HTTPError(400, reason="The first file is not a zip file")
        try:
            csv_body.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise web.HTTPError(400, reason="The worksheet is not a text file in UTF-8")
        imports = os.path.join(self.coursedir.root, "imports")
        os.makedirs(imports, exist_ok=True)
        with open(os.path.join(imports, assignment_id + ".zip"), "wb") as f:
            f.write(zip_body)
        with open(os.path.join(imports, assignment_id + ".csv"), "wb") as f:
            f.write(csv_body)
        timestamps = self.get_argument("timestamps", "") or None
        if timestamps not in (None, "none", "sheet"):
            raise web.HTTPError(400, reason="timestamps must be 'none' or 'sheet'")
        result = self.api.moodle_collect(
            assignment_id, timestamps=timestamps, timezone=self.get_argument("timezone", "") or None)
        self.write(json.dumps(result))


class MoodleExportHandler(MoodleHandler):
    """Write the grades and the feedback for Moodle, and tell what can be downloaded."""

    @web.authenticated
    @check_xsrf
    @check_notebook_dir
    def post(self, assignment_id):
        self.check_moodle(assignment_id)
        # the feedback is generated again, so that it is that of the final grades
        result = self.api.moodle_export(assignment_id, generate_feedback=True)
        exports = os.path.join(self.coursedir.root, "exports")
        result["files"] = [
            {"kind": kind, "name": name, "size": os.path.getsize(os.path.join(exports, name))}
            for kind, name in (("grades", assignment_id + ".csv"), ("feedback", assignment_id + "_feedback.zip"))
            if result.get("success") and os.path.isfile(os.path.join(exports, name))
        ]
        self.write(json.dumps(result))


class MoodleDownloadHandler(MoodleHandler):
    @web.authenticated
    @check_notebook_dir
    def get(self, assignment_id, kind):
        self.check_moodle(assignment_id)
        exports = os.path.join(self.coursedir.root, "exports")
        if os.path.isfile(os.path.join(exports, assignment_id + (".csv" if kind == "grades" else "_feedback.zip"))):
            # the grades go back to Moodle: the assignment is done (see nbgrader.progress)
            progress.mark(self.coursedir.root, assignment_id, "given_back")
        if kind == "grades":
            self.send_file(os.path.join(exports, assignment_id + ".csv"), content_type="text/csv; charset=utf-8")
        else:
            self.send_file(os.path.join(exports, assignment_id + "_feedback.zip"), content_type="application/zip")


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
    (r"/formgrader/api/distribution", DistributionHandler),
    (r"/formgrader/api/notebook_templates", NotebookTemplatesHandler),
    (r"/formgrader/api/moodle/([^/]+)/release", MoodleReleaseHandler),
    (r"/formgrader/api/moodle/([^/]+)/import", MoodleImportHandler),
    (r"/formgrader/api/moodle/([^/]+)/export", MoodleExportHandler),
    (r"/formgrader/api/moodle/([^/]+)/download/(grades|feedback)", MoodleDownloadHandler),
    (r"/formgrader/api/assignment/([^/]+)/notebook", AddNotebookHandler),
    (r"/formgrader/api/assignment/([^/]+)/hashes", SubmissionHashesHandler),
    (r"/formgrader/api/assignment/([^/]+)/progress", ProgressHandler),
    (r"/formgrader/api/course_settings", CourseSettingsHandler),
    (r"/formgrader/api/courses", CoursesHandler),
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
