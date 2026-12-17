"""Tornado handlers for nbgrader assignment list web service."""

import os
import json
import traceback

from tornado import web
from textwrap import dedent
from pathlib import Path

from jupyter_server.utils import url_path_join as ujoin
from jupyter_server.base.handlers import JupyterHandler
from traitlets.config import Config
from jupyter_core.paths import jupyter_config_path

from ...apps import NbGrader
from ...validator import Validator
from ...nbgraderformat import SchemaTooOldError, SchemaTooNewError
from ... import __version__ as nbgrader_version
from ... import exam_submit


static = os.path.join(os.path.dirname(__file__), 'static')


class ValidateAssignmentHandler(JupyterHandler):

    @property
    def root_dir(self):
        return self.settings['root_dir']

    def load_config(self):
        paths = jupyter_config_path()
        paths.insert(0, os.getcwd())

        app = NbGrader()
        app.config_file_paths.append(paths)
        app.load_config_file()

        return app.config

    def validate_notebook(self, path):
        root = Path(self.root_dir).resolve()
        target = (root / path).resolve()
        if not target.is_relative_to(root):
            raise web.HTTPError(403, "Access denied: path outside allowed directory")
        fullpath = str(target)
        try:
            config = self.load_config()
            validator = Validator(config=config)
            result = validator.validate(fullpath)

        except SchemaTooOldError:
            self.log.error(traceback.format_exc())
            msg = (
                "The notebook '{}' uses an old version "
                "of the nbgrader metadata format. Please **back up this "
                "notebook** and then update the metadata using:\n\nnbgrader update {}\n"
            ).format(fullpath, fullpath)
            self.log.error(msg)
            retvalue = {
                "success": False,
                "value": msg
            }

        except SchemaTooNewError:
            self.log.error(traceback.format_exc())
            msg = (
                "The notebook '{}' uses a newer version "
                "of the nbgrader metadata format. Please update your version of "
                "nbgrader to the latest version to be able to use this notebook."
            ).format(fullpath)
            self.log.error(msg)
            retvalue = {
                "success": False,
                "value": msg
            }

        except:
            self.log.error(traceback.format_exc())
            retvalue = {
                "success": False,
                "value": traceback.format_exc()
            }

        else:
            retvalue = {
                "success": True,
                "value": result
            }

        return retvalue

    @web.authenticated
    def post(self):
        try:
            data = {
                'path' : self.get_argument('path')
            }
        except web.MissingArgumentError:
            data = self.get_json_body()
        output = self.validate_notebook(data['path'])
        self.finish(json.dumps(output))


class NbGraderVersionHandler(JupyterHandler):

    @web.authenticated
    def get(self):
        ui_version = self.get_argument('version')
        if ui_version != nbgrader_version:
            msg = dedent(
                """
                The version of the Validate labextension does not match
                the server extension; the labextension version is {} while the
                server version is {}. This can happen if you have recently
                upgraded nbgrader, and may cause this extension to not work
                correctly. To fix the problem, please see the nbgrader
                installation instructions:
                http://nbgrader.readthedocs.io/en/main/user_guide/installation.html
                """.format(ui_version, nbgrader_version)
            ).strip().replace("\n", " ")
            self.log.error(msg)
            result = {"success": False, "message": msg}
        else:
            result = {"success": True}

        self.finish(json.dumps(result))


class ExamSubmitHandler(JupyterHandler):
    """The Submit button of an exam (see :mod:`nbgrader.exam_submit`): lock the notebook and give its hash.

    POST ``{"path": <notebook>, "action": "status" | "submit" | "unlock"}``. The hash function is the one written in
    the notebook by ``generate_assignment``; a notebook without it is refused."""

    def _os_path(self, path: str) -> str:
        manager = self.contents_manager
        if not hasattr(manager, "_get_os_path"):
            raise web.HTTPError(400, reason="The notebooks are not files on this server")
        os_path = manager._get_os_path(path.strip("/"))   # refuses paths outside the root folder
        if not os.path.isfile(os_path):
            raise web.HTTPError(404, reason="No such notebook: {}".format(path))
        return os_path

    @web.authenticated
    def post(self):
        data = self.get_json_body() or {}
        path = data.get("path")
        action = data.get("action", "status")
        if not isinstance(path, str) or action not in ("status", "submit", "unlock"):
            raise web.HTTPError(400, reason="Expected a path and an action (status, submit or unlock)")
        os_path = self._os_path(path)
        settings = exam_submit.settings(os_path)
        if settings is None:
            raise web.HTTPError(400, reason="This notebook is not an exam to submit")
        algorithm, digits = settings["algorithm"], settings["digits"]
        try:
            if action == "submit":
                result = exam_submit.submit(os_path, algorithm, digits)
                self.log.info("Exam submitted: %s (%s %s)", path, algorithm, result["hash"])
            elif action == "unlock":
                exam_submit.unlock(os_path)
                self.log.info("Exam unlocked: %s", path)
                result = exam_submit.status(os_path, algorithm, digits)
            else:
                result = exam_submit.status(os_path, algorithm, digits)
        except OSError as e:
            raise web.HTTPError(500, reason="The notebook could not be locked or read: {}".format(e))
        result.update(settings)
        self.finish(json.dumps(result))


class RoleHandler(JupyterHandler):
    """Is the folder of Jupyter a course (the Nbgrader menu then offers the formgrader first) or a student's folder
    (the menu offers the assignments)? See :mod:`nbgrader.courses`."""

    @web.authenticated
    def get(self):
        from ... import courses
        root = getattr(self.contents_manager, "root_dir", None) or self.settings.get("server_root_dir") or os.getcwd()
        self.finish(json.dumps({"course": courses.is_course(root)}))


#-----------------------------------------------------------------------------
# URL to handler mappings
#-----------------------------------------------------------------------------

default_handlers = [
    (r"/assignments/validate", ValidateAssignmentHandler),
    (r"/nbgrader_version", NbGraderVersionHandler),
    (r"/nbgrader/exam_submit", ExamSubmitHandler),
    (r"/nbgrader/role", RoleHandler),
]


def load_jupyter_server_extension(nbapp):
    """Load the nbserver"""
    nbapp.log.info("Loading the validate_assignment nbgrader serverextension")
    webapp = nbapp.web_app
    base_url = webapp.settings['base_url']

    webapp.settings['root_dir'] = nbapp.root_dir

    webapp.add_handlers(".*$", [
        (ujoin(base_url, pat), handler)
        for pat, handler in default_handlers
    ])