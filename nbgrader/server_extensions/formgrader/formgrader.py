# coding: utf-8

import os
from textwrap import dedent

from nbconvert.exporters import HTMLExporter
from traitlets import Bool, Enum, Unicode, default
from tornado import web
from jinja2 import Environment, FileSystemLoader
from jupyter_server.utils import url_path_join as ujoin

from . import handlers, apihandlers
from ...apps.baseapp import NbGrader


class FormgradeExtension(NbGrader):

    name = u'formgrade'
    description = u'Grade a notebook using an HTML form'

    notebook_template = Unicode(
        "",
        help=(
            "Path of a notebook that the 'Add notebook' button can use as a template "
            "(the 'custom' template) when adding a notebook to an assignment."
        )
    ).tag(config=True)

    moodle = Bool(
        False,
        help=(
            "Whether the 'Manage Assignments' page has the buttons to work with Moodle (the Campus Virtual): "
            "download the generated assignment, import the submissions from the zip and the worksheet of "
            "Moodle, and export the grades and the feedback. See `nbgrader moodle_collect --help`."
        )
    ).tag(config=True)

    distribution = Enum(
        ["", "exchange", "moodle", "manual"],
        default_value="",
        help=(
            "How the students get the assignments: 'exchange' (the nbgrader exchange: release and collect), "
            "'moodle' (download for Moodle, import its submissions, export the grades), 'manual' (you hand out "
            "the files of release/ and put the submissions in submitted/), or '' to work it out from the "
            "configuration. The 'Manage Assignments' page asks when nothing is set up, and writes the choice."
        )
    ).tag(config=True)

    def distribution_config(self):
        """The configuration, read again from the files (so that a choice made in the page is seen at once)."""
        try:
            return self.load_config()
        except Exception:
            return self.config

    def moodle_enabled(self) -> bool:
        """The option ``moodle``, read again from the configuration files: a course that is set up while the
        server is running (from the Nbgrader menu) works without restarting it."""
        try:
            options = self.load_config().get("FormgradeExtension", {})
        except Exception:
            options = {}
        # a method chosen in the page (FormgradeExtension.distribution) wins over the option `moodle`
        chosen = options.get("distribution", "") or self.distribution
        if chosen:
            return chosen == "moodle"
        return bool(self.moodle or options.get("moodle", False))

    debug = Bool(
        True,
        help=dedent(
            """
            Whether to display the loaded configuration in the 'Formgrader ->
            Manage Assignments' panel. This can help debugging some misconfiguration
            when using several files.
            """
        )
    ).tag(config=True)

    @property
    def root_dir(self):
        return self._root_dir

    @root_dir.setter
    def root_dir(self, directory):
        self._root_dir = directory

    @property
    def url_prefix(self):
        self.coursedir._load_config(self.load_config())
        relpath = os.path.relpath(self.coursedir.root, self.root_dir)
        return relpath

    def load_config(self):
        return self.load_config_and_files()[0]

    def load_config_and_files(self):
        """The configuration read from the files, and the files it was read from."""
        app = NbGrader()
        app.load_cwd_config = self.load_cwd_config
        app.config_dir = self.config_dir
        app.load_config_file()

        return app.config, list(getattr(app, "loaded_config_files", []))

    @default("classes")
    def _classes_default(self):
        classes = super(FormgradeExtension, self)._classes_default()
        classes.append(HTMLExporter)
        return classes

    def build_extra_config(self):
        extra_config = super(FormgradeExtension, self).build_extra_config()
        extra_config.HTMLExporter.template_name = 'formgrade'
        extra_config.HTMLExporter.extra_template_basedirs = [handlers.template_path]
        return extra_config

    def init_tornado_settings(self, webapp):
        # Init jinja environment
        jinja_env = Environment(loader=FileSystemLoader([handlers.template_path]))

        relpath = self.url_prefix

        if relpath.startswith("../"):
            nbgrader_bad_setup = True
            self.log.error(
                "The course directory root is not a subdirectory of the notebook "
                "server root. This means that nbgrader will not work correctly. "
                "If you want to use nbgrader, please ensure the course directory "
                "root is in a subdirectory of the notebook root: %s", self.root_dir)
        else:
            nbgrader_bad_setup = False

        # Configure the formgrader settings
        tornado_settings = dict(
            nbgrader_formgrader=self,
            nbgrader_authenticator=self.authenticator,
            nbgrader_exporter=HTMLExporter(config=self.config),
            nbgrader_gradebook=None,
            nbgrader_db_url=self.coursedir.db_url,
            nbgrader_jinja2_env=jinja_env,
            nbgrader_bad_setup=nbgrader_bad_setup,
            initial_config=self.config
        )

        webapp.settings.update(tornado_settings)

    def init_handlers(self, webapp):
        h = []
        h.extend(handlers.default_handlers)
        h.extend(apihandlers.default_handlers)
        h.extend([
            (r"/formgrader/static/(.*)", web.StaticFileHandler, {'path': handlers.static_path}),
            (r"/formgrader/.*", handlers.Template404)
        ])

        def rewrite(x):
            pat = ujoin(webapp.settings['base_url'], x[0].lstrip('/'))
            return (pat,) + x[1:]

        webapp.add_handlers(".*$", [rewrite(x) for x in h])

    def start(self):
        raise NotImplementedError


def load_jupyter_server_extension(nbapp):
    """Load the formgrader extension"""
    nbapp.log.info("Loading the formgrader nbgrader serverextension")
    webapp = nbapp.web_app

    formgrader = FormgradeExtension(parent=nbapp)

    formgrader.root_dir = nbapp.root_dir

    formgrader.log = nbapp.log
    formgrader.initialize([])
    formgrader.init_tornado_settings(webapp)
    formgrader.init_handlers(webapp)

