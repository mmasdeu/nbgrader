"""Giving the grades back to Moodle, with ``nbgrader moodle_export``."""
import csv
import os
import zipfile

from textwrap import dedent
from traitlets import default, Bool, Dict, Int, Type, Unicode
from typing import Optional

from .sheet import MoodleSheet, SheetError
from ..api import Gradebook, MissingEntry
from ..apps.exportapp import ExportApp, aliases as export_aliases, flags as export_flags
from ..plugins import ExportPlugin


def format_grade(value: float, decimal_separator: str = ".") -> str:
    """A grade as Moodle takes it: at most two decimals, no trailing zeros."""
    text = "{:.2f}".format(value).rstrip("0").rstrip(".")
    return text.replace(".", decimal_separator) if decimal_separator != "." else text


class MoodleExportPlugin(ExportPlugin):
    """Write the grades of an assignment in the offline grading worksheet that was downloaded from Moodle, and
    zip the feedback, so that both can be uploaded to Moodle.

    The grade of a student is the score of the submission **after the late penalty**, and never below 0 (Moodle
    does not take negative grades, which multiple choice questions with negative marks can give).
    """

    sheet = Unicode(
        "", help="The worksheet downloaded from Moodle. By default `imports/<assignment>.csv`."
    ).tag(config=True)

    to = Unicode("", help="The worksheet with the grades. By default `exports/<assignment>.csv`.").tag(config=True)

    feedback = Bool(True, help="Also zip the feedback (HTML files) in `exports/<assignment>_feedback.zip`.").tag(config=True)

    student_id_chars = Int(
        7, help="The student id is the first characters of the ID number of the worksheet."
    ).tag(config=True)

    column_names = Dict(
        {}, help="The names of the columns of the worksheet, if they are not those of a language Moodle is in."
    ).tag(config=True)

    decimal_separator = Unicode(
        ".", help="The decimal separator of the grades written in the worksheet (`.` or `,`)."
    ).tag(config=True)

    update_max_grade = Bool(
        True, help="Write the maximum score of the assignment in the column of the maximum grade."
    ).tag(config=True)

    def _paths(self, assignment: str):
        root = self.parent.coursedir.root
        join = lambda path, default: path if os.path.isabs(path) else os.path.join(root, path or default)
        return (
            join(self.sheet, os.path.join("imports", assignment + ".csv")),
            join(self.to, os.path.join("exports", assignment + ".csv")),
            os.path.join(root, "exports", assignment + "_feedback.zip"),
        )

    def export(self, gradebook: Gradebook) -> None:
        # imported here to avoid a circular import
        from ..latepenalty import get_late_penalty_plugin, update_late_penalty

        if len(self.assignment) != 1:
            self.parent.fail("Give the assignment to export: nbgrader moodle_export ASSIGNMENT")
        assignment = self.assignment[0]
        sheet_path, out_path, zip_path = self._paths(assignment)
        try:
            sheet = MoodleSheet(sheet_path, self.student_id_chars, dict(self.column_names))
        except (OSError, SheetError) as e:
            self.parent.fail(str(e))
        try:
            max_score = gradebook.find_assignment(assignment).max_score
        except MissingEntry:
            self.parent.fail("There is no assignment {!r} in the gradebook".format(assignment))
        late_plugin = get_late_penalty_plugin(self)

        coursedir = self.parent.coursedir
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        archive = zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) if self.feedback else None
        exported = without_feedback = 0
        grade_col, max_col = sheet.columns["grade"], sheet.columns["max_grade"]

        with open(out_path, "w", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, sheet.fieldnames)
            writer.writeheader()
            for row in sheet.rows:
                try:
                    submission = gradebook.find_submission(assignment, row.student_id)
                except MissingEntry:
                    if row.submitted:
                        self.log.warning("%s (%s) submitted in Moodle but is not in the gradebook: no grade",
                                         row.fullname, row.student_id)
                    else:
                        self.log.debug("%s (%s): no submission, as expected", row.fullname, row.student_id)
                    continue

                # manual grades may have been added since autograding
                for nb in submission.notebooks:
                    update_late_penalty(gradebook, late_plugin, nb.name, assignment, row.student_id, self.log)
                penalty = submission.late_submission_penalty or 0.0
                final = max(0.0, submission.score - penalty)
                if submission.score - penalty < 0:
                    self.log.warning("%s (%s) has %s points: exported as 0 (Moodle takes no negative grades)",
                                     row.fullname, row.student_id, format_grade(submission.score - penalty))
                if penalty:
                    self.log.info("%s (%s): %s - %s (late) = %s", row.fullname, row.student_id,
                                  format_grade(submission.score), format_grade(penalty), format_grade(final))

                line = dict(row.data)
                line[grade_col] = format_grade(final, self.decimal_separator)
                if self.update_max_grade:
                    line[max_col] = format_grade(max_score, self.decimal_separator)
                writer.writerow(line)
                exported += 1

                if archive is not None:
                    folder = coursedir.format_path(coursedir.feedback_directory, row.student_id, assignment)
                    files = [f for f in sorted(os.listdir(folder)) if f.endswith(".html")] if os.path.isdir(folder) else []
                    if not files:
                        without_feedback += 1
                        self.log.warning("%s (%s) has no feedback (run `nbgrader generate_feedback`)",
                                         row.fullname, row.student_id)
                    for name in files:
                        archive.write(os.path.join(folder, name), arcname=os.path.join(
                            "{}_{}_assignsubmission_file_".format(row.fullname, row.participant), name))
        if archive is not None:
            archive.close()
        self.log.info("Wrote %s (%d grades)", out_path, exported)
        if archive is not None:
            self.log.info("Wrote %s (%d without feedback)", zip_path, without_feedback)


aliases = dict(export_aliases)
aliases.update({"csv": "MoodleExportPlugin.sheet", "decimal": "MoodleExportPlugin.decimal_separator"})


class MoodleExportApp(ExportApp):
    """Write the grades of an assignment for Moodle."""

    name = u"nbgrader-moodle-export"
    description = u"Write the grades and the feedback of an assignment to upload them to Moodle."

    aliases = aliases
    flags = dict(export_flags)

    examples = """
        With the worksheet that was downloaded from Moodle as `imports/ASSIGNMENT.csv` (the one used to collect):

            nbgrader moodle_export ASSIGNMENT

        writes `exports/ASSIGNMENT.csv`, to upload as "Puja un full de qualificació", and
        `exports/ASSIGNMENT_feedback.zip`, to upload as "Penja múltiples fitxers de retroacció en un zip".
        The grades are those after the late penalty. Use `--decimal=,` if Moodle wants decimal commas.
        """

    plugin_class = Type(MoodleExportPlugin, klass=ExportPlugin, help="The plugin class for exporting the grades.").tag(config=True)

    @default("classes")
    def _classes_default(self):
        classes = super()._classes_default()
        classes.append(MoodleExportPlugin)
        return classes

    def initialize(self, argv=None):
        super().initialize(argv)
        if len(self.extra_args) == 1:
            self.config.ExportPlugin.assignment = [self.extra_args[0]]
        elif len(self.extra_args) > 1:
            self.fail("Too many arguments: nbgrader moodle_export ASSIGNMENT")
        elif not self.config.ExportPlugin.get("assignment"):
            self.fail("Must provide the assignment: nbgrader moodle_export ASSIGNMENT")
