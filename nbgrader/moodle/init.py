"""``nbgrader moodle_init``: set up a course for Moodle."""
import os

from textwrap import dedent
from traitlets import Bool, Enum, Unicode, default

from .profile import PROFILES, ProfileError, create_course
from ..apps.baseapp import NbGrader

aliases = {
    "language": "MoodleInitApp.language",
    "course-id": "MoodleInitApp.course_id",
}
flags = {
    "force": (
        {"MoodleInitApp": {"force": True}},
        "Replace the configuration and the header if they exist (nothing else is touched)."
    ),
}


class MoodleInitApp(NbGrader):

    name = u"nbgrader-moodle-init"
    description = u"Set up a course folder for working with Moodle (the Campus Virtual): configuration, header, guide"

    aliases = aliases
    flags = flags

    examples = """
        Create the folder of a course, with the configuration and the header of the UAB:

            nbgrader moodle_init AlgebraLineal

        and then `cd AlgebraLineal` and `jupyter lab`. The language of the header, the stubs and the guide can
        be changed (`--language=es`, `--language=en`; Catalan is the default), and so can the name of the
        course (`--course-id=...`, by default the name of the folder).

        Run it in an existing course, to add the Moodle configuration, with `nbgrader moodle_init .`: if
        there is already a nbgrader_config.py nothing is changed, unless you use --force.
        """

    language = Enum(sorted(PROFILES), default_value="ca", help="Language of the header, the stubs and the guide.").tag(config=True)
    course_id = Unicode("", help="Name of the course (by default the name of the folder).").tag(config=True)
    force = Bool(False, help="Replace the configuration and the header if they exist.").tag(config=True)

    @default("classes")
    def _classes_default(self):
        classes = super()._classes_default()
        classes.append(MoodleInitApp)
        return classes

    def start(self):
        super().start()
        if len(self.extra_args) != 1:
            self.fail("Give the folder of the course. Usage: nbgrader moodle_init FOLDER")
        try:
            written = create_course(self.extra_args[0], self.language, self.course_id, self.force)
        except ProfileError as e:
            self.fail(str(e))
        for path in written:
            self.log.info("Wrote %s", path)
        folder = os.path.abspath(self.extra_args[0])
        self.log.info(dedent(
            """
            Done. Now:

                cd %s
                jupyter lab

            and open Nbgrader -> Formgrader (README.md explains the steps with Moodle).
            """).rstrip(), folder)
