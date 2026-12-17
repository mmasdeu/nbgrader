"""How the students get the assignments (nbgrader.distribution), and the next step of an assignment for each way."""
import os

import pytest
from traitlets.config import Config

from ...apps.api import assignment_stage
from ...distribution import BLOCK_END, BLOCK_START, create_exchange_folder, detect, write_options


def config(**sections):
    c = Config()
    for name, options in sections.items():
        for key, value in options.items():
            c[name][key] = value
    return c


class TestDetect:

    def test_nothing_set_up(self):
        state = detect(config(), False, "/usr/local/share/nbgrader/exchange", "")
        assert state["method"] is None and state["source"] is None
        assert not state["exchange"]["usable"] and "course id" in state["exchange"]["problem"]

    def test_a_course_id_alone_is_not_a_choice(self):
        """Many courses set a course id without using the exchange: no warning, the page asks."""
        state = detect(config(CourseDirectory={"course_id": "c1"}), False, "/x", "c1")
        assert state["method"] is None
        assert "does not exist" in state["exchange"]["problem"]

    def test_a_working_exchange_is_detected(self):
        state = detect(config(), True, "/srv/exchange", "c1")
        assert (state["method"], state["source"]) == ("exchange", "detected")
        assert state["exchange"]["usable"] and state["exchange"]["problem"] is None

    def test_a_configured_exchange_that_does_not_work(self):
        """The exchange was configured: it is the method, and its problem is shown."""
        state = detect(config(Exchange={"root": "/missing"}), False, "/missing", "c1")
        assert state["method"] == "exchange" and state["exchange"]["configured"]
        assert "/missing" in state["exchange"]["problem"]

    def test_moodle_is_detected(self):
        state = detect(config(FormgradeExtension={"moodle": True}), True, "/srv/exchange", "c1")
        assert (state["method"], state["source"]) == ("moodle", "detected")

    @pytest.mark.parametrize("method", ["exchange", "moodle", "manual"])
    def test_a_choice_wins(self, method):
        c = config(FormgradeExtension={"distribution": method, "moodle": True})
        state = detect(c, True, "/srv/exchange", "c1")
        assert (state["method"], state["source"]) == (method, "chosen")

    def test_an_unknown_choice_is_ignored(self):
        assert detect(config(FormgradeExtension={"distribution": "fax"}), False, "", "")["method"] is None


class TestWriteOptions:

    def _load(self, path):
        namespace = {"get_config": Config}
        exec(open(path, encoding="utf-8").read(), namespace)
        return namespace["c"]

    def test_a_new_file(self, tmp_path):
        path = str(tmp_path / "nbgrader_config.py")
        write_options(path, {"FormgradeExtension.distribution": "manual"})
        assert self._load(path).FormgradeExtension.distribution == "manual"

    def test_the_rest_of_the_file_is_kept_and_the_block_wins(self, tmp_path):
        path = tmp_path / "nbgrader_config.py"
        original = 'c = get_config()\n# my comment\nc.CourseDirectory.course_id = "old"\nc.Exchange.root = "/a"\n'
        path.write_text(original, encoding="utf-8")
        write_options(str(path), {"CourseDirectory.course_id": "new", "FormgradeExtension.distribution": "exchange"})
        text = path.read_text(encoding="utf-8")
        assert text.startswith(original.rstrip("\n"))
        assert text.count(BLOCK_START) == 1 and text.count(BLOCK_END) == 1
        c = self._load(str(path))
        assert c.CourseDirectory.course_id == "new" and c.Exchange.root == "/a"

        # writing again updates the block in place; None removes an option
        write_options(str(path), {"FormgradeExtension.distribution": "moodle", "CourseDirectory.course_id": None})
        text = path.read_text(encoding="utf-8")
        assert text.count(BLOCK_START) == 1
        c = self._load(str(path))
        assert c.FormgradeExtension.distribution == "moodle" and c.CourseDirectory.course_id == "old"

    def test_values_cannot_inject_code(self, tmp_path):
        path = str(tmp_path / "nbgrader_config.py")
        write_options(path, {"Exchange.root": '/x"\nimport os; os.system("boom")  #'})
        assert self._load(path).Exchange.root.startswith('/x"\nimport os')
        with pytest.raises(ValueError):
            write_options(path, {"Exchange.root; import os": "x"})
        with pytest.raises(ValueError):
            write_options(path, {"Exchange.root": {"nested": ["not", "simple"]}})
        with pytest.raises(ValueError):
            write_options(path, {"Exchange.root": {1: "keys must be strings"}})
        with pytest.raises(ValueError):
            write_options(path, {"ExamSubmit.assignments": [object()]})
        # a list of simple values is written as a literal
        write_options(path, {"ExamSubmit.assignments": ["exam1", 'x"]; import os']})
        assert self._load(path).ExamSubmit.assignments == ["exam1", 'x"]; import os']
        write_options(path, {"ClearSolutions.code_stub": {"python": "# CODE", "sage": "x'); import os"}})
        assert self._load(path).ClearSolutions.code_stub == {"python": "# CODE", "sage": "x'); import os"}

    def test_create_the_exchange_folder(self, tmp_path):
        root = str(tmp_path / "exchange")
        assert create_exchange_folder(root) is None
        assert os.path.isdir(root) and oct(os.stat(root).st_mode & 0o777) == "0o777"
        assert "absolute" in create_exchange_folder("relative/path")


class TestNextStep:

    def stage(self, method, generated=True, released=False, releaseable=False,
              submissions=0, autograded=0, manual=0, feedback=0, handed_out=False, given_back=False):
        return assignment_stage(generated, released, releaseable, submissions, autograded, manual, feedback, method,
                                handed_out, given_back)

    def test_moodle(self):
        # downloading the student version hands it out, downloading the export gives the grades back
        assert self.stage("moodle") == ("generated", "moodle_download")
        assert self.stage("moodle", handed_out=True) == ("released", "moodle_import")
        assert self.stage("moodle", submissions=3) == ("collected", "autograde")
        assert self.stage("moodle", submissions=3, autograded=3, manual=1) == ("autograded", "grade")
        assert self.stage("moodle", submissions=3, autograded=3) == ("graded", "moodle_export")
        assert self.stage("moodle", submissions=3, autograded=3, feedback=3) == ("feedback", "moodle_export")
        assert self.stage("moodle", submissions=3, autograded=3, feedback=3, given_back=True) == ("feedback", None)
        # graded again after a new import: export again
        assert self.stage("moodle", submissions=4, autograded=4, feedback=3, given_back=True) == ("graded", "moodle_export")

    def test_exchange(self):
        assert self.stage("exchange", releaseable=True) == ("generated", "release")
        assert self.stage("exchange", releaseable=True, released=True) == ("released", "collect")
        assert self.stage("exchange", releaseable=True, submissions=2, autograded=2, feedback=2) == ("feedback", "release_feedback")
        # configured but not working: nothing to offer
        assert self.stage("exchange", releaseable=False) == ("generated", None)

    def test_manual(self):
        # even if an exchange works: the instructor says when it was handed out
        assert self.stage("manual", releaseable=True) == ("generated", "mark_handed_out")
        assert self.stage("manual", handed_out=True) == ("released", None)
        assert self.stage("manual", submissions=2, autograded=2) == ("graded", "generate_feedback")
        assert self.stage("manual", submissions=2, autograded=2, feedback=2) == ("feedback", None)

    def test_without_a_method_as_before(self):
        assert self.stage(None, releaseable=True) == ("generated", "release")
        assert self.stage(None, releaseable=False) == ("generated", None)
        assert self.stage(None, generated=False) == ("draft", "generate")


def test_progress_is_recorded(tmp_path):
    from ... import progress
    root = str(tmp_path)
    assert progress.read(root) == {} and progress.events(root, "ps1") == {}
    progress.mark(root, "ps1", "handed_out")
    progress.mark(root, "ps1", "given_back")
    progress.mark(root, "ps2", "handed_out")
    assert set(progress.events(root, "ps1")) == {"handed_out", "given_back"}
    progress.mark(root, "ps1", "given_back", done=False)
    progress.mark(root, "ps2", "handed_out", done=False)
    assert progress.read(root) == {"ps1": {"handed_out": progress.events(root, "ps1")["handed_out"]}}
    with pytest.raises(ValueError):
        progress.mark(root, "ps1", "graded")
    (tmp_path / progress.FILE_NAME).write_text("not json")
    assert progress.read(root) == {}


def test_course_settings_are_explained(tmp_path):
    from traitlets.config import Config
    from ...distribution import write_options
    from ...server_extensions.formgrader.course_settings import describe
    write_options(str(tmp_path / "nbgrader_config.py"), {"FormgradeExtension.distribution": "moodle"})
    c = Config()
    c.CourseDirectory.course_id = "alg"
    c.FormgradeExtension.distribution = "moodle"
    c.ExamSubmit.assignment_digits = {"e1": 5}
    c.ServerApp.jpserver_extensions = {"nbgrader": True}     # a setting of Jupyter: not shown
    c.Exchange.rooot = "/srv"                                # a typo: shown, flagged
    info = describe(c, [str(tmp_path / "nbgrader_config.py"), "/etc/jupyter/jupyter_config.json"], str(tmp_path))
    assert info["files"] == [str(tmp_path / "nbgrader_config.py")]
    sections = {s["name"]: s for s in info["sections"]}
    assert list(sections) == ["CourseDirectory", "FormgradeExtension", "Exchange", "ExamSubmit"]
    course_id = sections["CourseDirectory"]["options"][0]
    assert course_id["value"] == "'alg'" and course_id["default"] == "''" and "unique" in course_id["help"]
    assert course_id["known"] and not course_id["set_here"]
    assert sections["FormgradeExtension"]["options"][0]["set_here"] is True
    typo = sections["Exchange"]["options"][0]
    assert typo["name"] == "rooot" and not typo["known"]
    assert sections["ExamSubmit"]["title"] == "Exams handed in on paper"
