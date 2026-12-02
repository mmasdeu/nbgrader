"""Collecting the submissions that Moodle gives in a zip file, with ``nbgrader moodle_collect``."""
import os
import re
import shutil
import zipfile

from textwrap import dedent
from traitlets import Bool, default, Dict, Enum, Int, Type, Unicode
from typing import Optional

from .dates import parse_moodle_datetime
from .sheet import MoodleSheet, SheetError
from ..apps.zipcollectapp import ZipCollectApp, aliases as zip_aliases, flags as zip_flags
from ..api import Gradebook
from ..plugins import FileNameCollectorPlugin
from ..utils import find_all_notebooks

#: How Moodle names the files of a zip of submissions: ``<full name>_<participant>_assignsubmission_file_<name>``
#: (as the name of the file, or as the name of the folder that holds it).
_FILE = re.compile(r"^(?P<fullname>.+)_(?P<participant>\d+)_assignsubmission_file_(?P<name>.*)$")
_FOLDER = re.compile(r"^(?P<fullname>.+)_(?P<participant>\d+)_assignsubmission_file_?$")


def parse_submission_name(path: str):
    """``(fullname, participant, filename)`` of a file of Moodle's zip, or None if it is not one."""
    base = os.path.basename(path)
    match = _FILE.match(base)
    if match:
        return match.group("fullname"), match.group("participant"), match.group("name") or base
    # "Download submissions in folders": a folder for each participant
    folder = os.path.basename(os.path.dirname(path))
    match = _FOLDER.match(folder)
    if match:
        return match.group("fullname"), match.group("participant"), base
    return None


class MoodleCollector(FileNameCollectorPlugin):
    """Tells ``nbgrader zip_collect`` who submitted each file of the zip that Moodle gives, using the
    offline grading worksheet to find the student id (and, if asked, when the file was submitted)."""

    sheet_path = Unicode(
        "", help="The offline grading worksheet (CSV). By default `imports/<assignment>.csv`."
    ).tag(config=True)

    student_id_chars = Int(
        7, help="The student id is the first characters of the ID number of the worksheet (7: the UAB's NIU)."
    ).tag(config=True)

    column_names = Dict(
        {}, help=dedent(
            """
            The names of the columns of the worksheet, if they are not those of the Catalan, Spanish or English
            Moodle: a dictionary with the keys identifier, fullname, idnumber, email, status, grade, max_grade
            and modified, for example `{"idnumber": "Número ID"}`.
            """)
    ).tag(config=True)

    timestamp_source = Enum(
        ["none", "sheet"], default_value="none",
        help=dedent(
            """
            Where the time of the submission comes from, which is what makes late penalties possible:
            `none` (no time, nothing is late: the default) or `sheet`, the column "Last modified (submission)" of
            the worksheet. Check with `--debug` that the times are read right before relying on them.
            """)
    ).tag(config=True)

    timezone = Unicode(
        "Europe/Madrid",
        help="The time zone of the person who downloaded the worksheet (Moodle shows the times in it)."
    ).tag(config=True)

    def _coursedir(self):
        return self.parent.coursedir

    def _csv(self) -> str:
        if self.sheet_path:
            return self.sheet_path
        if hasattr(self.parent, "csv_path"):
            return self.parent.csv_path()
        coursedir = self._coursedir()
        return os.path.join(coursedir.root, "imports", coursedir.assignment_id + ".csv")

    @property
    def sheet(self) -> MoodleSheet:
        if getattr(self, "_sheet", None) is None:
            try:
                self._sheet = MoodleSheet(self._csv(), self.student_id_chars, dict(self.column_names))
            except (OSError, SheetError) as e:
                self.parent.fail(str(e))
            self.log.info("Worksheet %s: %d participants (columns in %s)",
                          self._csv(), len(self._sheet.rows), self._sheet.language)
        return self._sheet

    def _newest(self) -> dict:
        """When a student has uploaded several notebooks for an assignment that has a single one, the most
        recent is the submission: ``{participant: name of the file}`` for the students who did. The date of a
        file is the one stored in the zip (the order of the zip breaks ties)."""
        if getattr(self, "_newest_cache", None) is None:
            self._newest_cache = {}
            zip_path = self.parent.zip_path() if hasattr(self.parent, "zip_path") else ""
            if zip_path and os.path.isfile(zip_path) and self._single_notebook():
                found = {}
                with zipfile.ZipFile(zip_path) as archive:
                    for order, info in enumerate(archive.infolist()):
                        parsed = parse_submission_name(info.filename)
                        if parsed and info.filename.endswith(".ipynb"):
                            found.setdefault(parsed[1], []).append((info.date_time, order, parsed[0], parsed[2]))
                for participant, files in found.items():
                    if len(files) > 1:
                        files.sort()
                        self._newest_cache[participant] = files[-1][3]
                        self.log.warning(
                            "%s (participant %s) uploaded %d notebooks (%s): using the most recent, %r",
                            files[-1][2], participant, len(files), ", ".join(repr(f[3]) for f in files),
                            files[-1][3])
        return self._newest_cache

    def _single_notebook(self) -> bool:
        coursedir = self._coursedir()
        return len(find_all_notebooks(
            coursedir.format_path(coursedir.release_directory, ".", coursedir.assignment_id))) == 1

    def _notebook_name(self, filename: str) -> str:
        """Students may upload the notebook with any name: when the assignment has a single notebook, that is
        the notebook that the file is."""
        coursedir = self._coursedir()
        released = find_all_notebooks(
            coursedir.format_path(coursedir.release_directory, ".", coursedir.assignment_id))
        if len(released) == 1 and filename.endswith(".ipynb"):
            return released[0] + ".ipynb" if not released[0].endswith(".ipynb") else released[0]
        return filename

    def collect(self, submitted_file: str) -> Optional[dict]:
        _, ext = os.path.splitext(submitted_file)
        if ext not in self.valid_ext:
            self.log.debug("Not a notebook: %s", submitted_file)
            return None
        parsed = parse_submission_name(submitted_file)
        if parsed is None:
            self.log.warning("The name of %s is not that of a Moodle submission", os.path.basename(submitted_file))
            return None
        fullname, participant, filename = parsed
        chosen = self._newest().get(participant)
        if chosen is not None and chosen != filename:
            self.log.debug("Skipped %s: an older upload of participant %s", filename, participant)
            return None
        row = self.sheet.by_participant().get(participant)
        if row is None:
            self.log.warning("Participant %s (%s) is not in the worksheet: skipped", participant, fullname)
            return None
        if not row.student_id:
            self.log.warning("%s (participant %s) has no ID number in the worksheet: skipped", row.fullname, participant)
            return None

        info = {
            "student_id": row.student_id,
            "file_id": self._notebook_name(filename),
            "first_name": row.fullname,
            "last_name": "",
            "email": "",
        }
        if self.timestamp_source == "sheet":
            when = parse_moodle_datetime(row.modified, self.timezone)
            if when is None:
                self.log.warning("%s: cannot read the submission time %r", row.student_id, row.modified)
            else:
                self.log.debug("%s submitted at %s (%r)", row.student_id, when, row.modified)
                info["timestamp"] = when.isoformat(" ")
        return info


aliases = dict(zip_aliases)
aliases.update({
    "db": "CourseDirectory.db_url",
    "course": "CourseDirectory.course_id",
    "zip": "MoodleCollectApp.zip_file",
    "csv": "MoodleCollectApp.csv_file",
    "timestamps": "MoodleCollector.timestamp_source",
    "timezone": "MoodleCollector.timezone",
})
flags = dict(zip_flags)


class MoodleCollectApp(ZipCollectApp):
    """Collect the submissions of an assignment from the files that Moodle gives."""

    name = u"nbgrader-moodle-collect"
    description = u"Collect assignment submissions from the zip and the worksheet downloaded from Moodle."

    aliases = aliases
    flags = flags

    examples = """
        Download from the assignment of Moodle the zip of the submissions ("Descarrega totes les trameses",
        without folders) and the worksheet ("Descarrega el full de càlcul per qualificar"), and put them in
        the folder `imports` of the course as `imports/ASSIGNMENT.zip` and `imports/ASSIGNMENT.csv`:

            nbgrader moodle_collect ASSIGNMENT

        The files can be somewhere else, and the times of the submissions can be read from the worksheet
        (late penalties then work):

            nbgrader moodle_collect ASSIGNMENT --zip=/tmp/tasca.zip --csv=/tmp/full.csv --timestamps=sheet

        The student ids are the first 7 characters of the ID number of Moodle (the NIU).
        """

    zip_file = Unicode(
        "", help="The zip of submissions of Moodle. By default `imports/<assignment>.zip`."
    ).tag(config=True)

    csv_file = Unicode(
        "", help="The offline grading worksheet of Moodle. By default `imports/<assignment>.csv`."
    ).tag(config=True)

    collector_plugin = Type(
        MoodleCollector,
        klass=FileNameCollectorPlugin,
        help="The plugin class for processing the names of the submitted files."
    ).tag(config=True)

    force = Bool(
        True, help="Overwrite the files of an earlier collection (importing again gives the new submissions)."
    ).tag(config=True)

    def _default(self, given: str, extension: str) -> str:
        if given:
            return given if os.path.isabs(given) else os.path.join(self.coursedir.root, given)
        return os.path.join(self.coursedir.root, "imports", self.coursedir.assignment_id + extension)

    def zip_path(self) -> str:
        return self._default(self.zip_file, ".zip")

    def csv_path(self) -> str:
        return self._default(self.csv_file, ".csv")

    @default("classes")
    def _classes_default(self):
        classes = super()._classes_default()
        classes.append(MoodleCollector)
        return classes

    def _stage(self) -> None:
        """Put the zip where `zip_collect` looks for the archives."""
        for path in (self.zip_path(), self.csv_path()):
            if not os.path.isfile(path):
                self.fail(
                    "File not found: {}\nDownload the zip of the submissions and the grading worksheet from "
                    "Moodle and put them in imports/ as {}.zip and {}.csv (or use --zip and --csv).".format(
                        path, self.coursedir.assignment_id, self.coursedir.assignment_id))
        archive = self._format_collect_path(self.archive_directory)
        self._mkdirs_if_missing(archive)
        # the archives of an earlier collection must not be collected again
        for name in os.listdir(archive):
            full = os.path.join(archive, name)
            if os.path.isfile(full):
                os.remove(full)
        shutil.copy(self.zip_path(), os.path.join(archive, os.path.basename(self.zip_path())))

    def _students(self, sheet: MoodleSheet) -> None:
        """Every participant of the worksheet is a student of the gradebook."""
        with Gradebook(self.coursedir.db_url, self.coursedir.course_id) as gb:
            for row in sheet.rows:
                if row.student_id:
                    gb.update_or_create_student(row.student_id, first_name=row.fullname, last_name="")

    def _report(self, sheet: MoodleSheet) -> None:
        collected = missing = 0
        for row in sheet.rows:
            target = self.coursedir.format_path(
                self.coursedir.submitted_directory, row.student_id, self.coursedir.assignment_id)
            if row.student_id and os.path.isdir(target) and find_all_notebooks(target):
                collected += 1
            elif row.submitted:
                missing += 1
                self.log.warning("%s (%s) has submitted according to Moodle, but there is no notebook",
                                 row.fullname, row.student_id)
        self.log.info("%d participants, %d submissions collected, %d submitted but without a notebook",
                      len(sheet.rows), collected, missing)

    def start(self):
        # the course and the assignment are known once the arguments are read
        self._stage()
        # the archives of an earlier collection are extracted again
        self.config.ExtractorPlugin.force = self.force
        super().start()
        sheet = self.collector_plugin_inst.sheet
        self._students(sheet)
        self._report(sheet)
