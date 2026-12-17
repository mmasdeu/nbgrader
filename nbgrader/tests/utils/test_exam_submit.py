"""Exams handed in on paper: the Submit button locks the notebook and gives the hash of the file."""
import contextlib
import hashlib
import io
import os

import nbformat
import pytest
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook
from traitlets.config import Config

from ... import exam_submit
from ...coursedir import CourseDirectory
from ...preprocessors import ExamSubmit


def _notebook(path, meta=None):
    nb = new_notebook(cells=[new_markdown_cell("hello"), new_code_cell("x = 1")])
    if meta is not None:
        nb.metadata[exam_submit.METADATA_KEY] = meta
    nbformat.write(nb, str(path))
    return str(path)


def test_hash_lock_and_unlock(tmp_path):
    path = _notebook(tmp_path / "exam.ipynb", {"algorithm": "sha256", "language": "ca"})
    data = open(path, "rb").read()
    assert exam_submit.file_hash(path) == hashlib.md5(data).hexdigest()
    assert exam_submit.file_hash(path, "sha256") == hashlib.sha256(data).hexdigest()
    with pytest.raises(ValueError):
        exam_submit.file_hash(path, "crc32")
    assert exam_submit.settings(path) == {"algorithm": "sha256", "language": "ca", "digits": 0}

    assert not exam_submit.is_locked(path)
    status = exam_submit.status(path, "md5")
    assert status["locked"] is False and "hash" not in status

    status = exam_submit.submit(path, "sha256")
    assert exam_submit.is_locked(path)
    assert status["hash"] == hashlib.sha256(data).hexdigest()
    assert status["grouped"].replace(" ", "") == status["hash"] and len(status["grouped"].split()) == 16
    assert status["name"] == "exam.ipynb"
    if os.geteuid() != 0:   # root may write anything
        with pytest.raises(PermissionError):
            open(path, "w")
    assert open(path, "rb").read() == data    # locking does not change the file

    exam_submit.unlock(path)
    assert not exam_submit.is_locked(path)
    with open(path, "a"):
        pass


def test_settings_of_other_files(tmp_path):
    assert exam_submit.settings(_notebook(tmp_path / "plain.ipynb")) is None
    (tmp_path / "x.txt").write_text("not json")
    assert exam_submit.settings(str(tmp_path / "x.txt")) is None
    # unknown values fall back to the defaults
    path = _notebook(tmp_path / "odd.ipynb", {"algorithm": "crc", "language": "fr"})
    assert exam_submit.settings(path) == {"algorithm": "md5", "language": "en", "digits": 0}


def test_grouped_and_normalize():
    assert exam_submit.grouped("d41d8cd98f00b204") == "d41d 8cd9 8f00 b204"
    assert exam_submit.normalize(" D41D-8CD9 8f00\tb204 ") == "d41d8cd98f00b204"


def test_is_exam():
    config = Config()
    assert not exam_submit.is_exam(config, "ps1")
    config.ExamSubmit.assignments = ["exam1"]
    assert exam_submit.is_exam(config, "exam1") and not exam_submit.is_exam(config, "ps1")
    assert exam_submit.exam_assignments(config) == ["exam1"]
    config.ExamSubmit.all_assignments = True
    assert exam_submit.is_exam(config, "ps1")
    assert exam_submit.exam_algorithm(config) == "md5"
    config.ExamSubmit.algorithm = "sha1"
    assert exam_submit.exam_algorithm(config) == "sha1"


def test_submission_hashes(tmp_path):
    coursedir = CourseDirectory(root=str(tmp_path))
    for student in ("b", "a"):
        folder = tmp_path / "submitted" / student / "exam1"
        folder.mkdir(parents=True)
        _notebook(folder / "p1.ipynb")
        (folder / "p1.ipynb").write_text((folder / "p1.ipynb").read_text() + student)
    (tmp_path / "submitted" / "c" / "other").mkdir(parents=True)
    rows = exam_submit.submission_hashes(coursedir, "exam1")
    assert [row["student"] for row in rows] == ["a", "b"]
    for row in rows:
        path = tmp_path / "submitted" / row["student"] / "exam1" / "p1.ipynb"
        assert row["hash"] == hashlib.md5(path.read_bytes()).hexdigest() and row["notebook"] == "p1"
    assert exam_submit.submission_hashes(CourseDirectory(root=str(tmp_path / "none")), "exam1") == []


class TestPreprocessor:

    def _run(self, assignment, **options):
        nb = new_notebook(cells=[new_markdown_cell("question")])
        pp = ExamSubmit(**options)
        nb, _ = pp.preprocess(nb, {"nbgrader": {"assignment": assignment}})
        return nb

    def test_only_the_exams(self):
        nb = self._run("ps1", assignments=["exam1"])
        assert exam_submit.METADATA_KEY not in nb.metadata and len(nb.cells) == 1
        nb = self._run("exam1", assignments=["exam1"], language="ca", algorithm="sha1")
        assert nb.metadata[exam_submit.METADATA_KEY] == {"algorithm": "sha1", "language": "ca", "digits": 5}
        assert len(nb.cells) == 3
        text, code = nb.cells[1:]
        assert "Entrega de l'examen" in text.source and code.cell_type == "code"
        assert code.metadata.editable is False and code.metadata.deletable is False
        assert code.metadata.jupyter.source_hidden is True
        assert len(self._run("anything", all_assignments=True).cells) == 3

    def test_without_the_cell_and_not_twice(self):
        assert len(self._run("e", all_assignments=True, add_cell=False).cells) == 1
        pp = ExamSubmit(all_assignments=True)
        nb, _ = pp.preprocess(self._run("e", all_assignments=True), {"nbgrader": {"assignment": "e"}})
        assert len(nb.cells) == 3


@pytest.mark.parametrize("language", exam_submit.LANGUAGES)
def test_the_cell_for_students_without_nbgrader(tmp_path, monkeypatch, language):
    """The code cell, run as the kernel would (JPY_SESSION_NAME is the path of the notebook), locks the file and
    prints its hash; the function it defines unlocks it."""
    path = _notebook(tmp_path / "exam.ipynb", {"algorithm": "sha1", "language": language})
    code = exam_submit.vanilla_cells(language, "sha1")[1]["source"]
    monkeypatch.setenv("JPY_SESSION_NAME", path)
    yes = {"en": "yes", "ca": "Sí", "es": "si"}[language]

    # Run All asks first: anything but yes leaves the notebook as it is
    namespace = {"input": lambda prompt: ""}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(code, "cell", "exec"), namespace)
    assert not exam_submit.is_locked(path)

    namespace = {"input": lambda prompt: " " + yes + "\n"}
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, "cell", "exec"), namespace)
    digest = hashlib.sha1(open(path, "rb").read()).hexdigest()
    assert exam_submit.grouped(digest) in out.getvalue()
    assert "SHA-1" in out.getvalue() and "exam.ipynb" in out.getvalue()
    assert exam_submit.is_locked(path)
    unlock = {"en": "unlock", "ca": "desbloqueja", "es": "desbloquear"}[language]
    with contextlib.redirect_stdout(io.StringIO()):
        namespace[unlock]()
    assert not exam_submit.is_locked(path)

    monkeypatch.setenv("JPY_SESSION_NAME", str(tmp_path / "missing.ipynb"))
    with pytest.raises(RuntimeError):
        exec(compile(code, "cell", "exec"), {})


def test_the_code_is_the_start_of_the_hash(tmp_path):
    path = _notebook(tmp_path / "exam.ipynb", {"algorithm": "md5", "language": "en", "digits": 5})
    assert exam_submit.settings(path)["digits"] == 5
    digest = hashlib.md5(open(path, "rb").read()).hexdigest()
    status = exam_submit.submit(path, "md5", 5)
    assert status["code"] == digest[:5] == status["code_shown"] and status["hash"] == digest
    # a long code is shown in groups of four
    assert exam_submit.status(path, "md5", 12)["code_shown"] == exam_submit.grouped(digest[:12])
    assert exam_submit.status(path, "md5", 0)["code"] == digest


def test_clean_digits():
    assert exam_submit.clean_digits(5, "md5") == 5
    assert exam_submit.clean_digits(2, "md5") == exam_submit.MIN_DIGITS
    assert exam_submit.clean_digits(32, "md5") == 0 and exam_submit.clean_digits(40, "sha1") == 0
    assert exam_submit.clean_digits(33, "sha1") == 33
    assert exam_submit.clean_digits(0, "md5") == 0 and exam_submit.clean_digits("x", "md5") == 0
    assert exam_submit.clean_digits(None, "md5") == 0


def test_settings_of_each_exam():
    config = Config()
    assert exam_submit.exam_algorithm(config, "e1") == "md5" and exam_submit.exam_digits(config, "e1") == 5
    config.ExamSubmit.algorithm = "sha1"
    config.ExamSubmit.digits = 0
    config.ExamSubmit.assignment_algorithms = {"e1": "sha256"}
    config.ExamSubmit.assignment_digits = {"e1": 8}
    assert exam_submit.exam_algorithm(config, "e1") == "sha256" and exam_submit.exam_digits(config, "e1") == 8
    assert exam_submit.exam_algorithm(config, "e2") == "sha1" and exam_submit.exam_digits(config, "e2") == 0
    nb = new_notebook(cells=[])
    ExamSubmit(config=config, all_assignments=True).preprocess(nb, {"nbgrader": {"assignment": "e1"}})
    assert nb.metadata[exam_submit.METADATA_KEY] == {"algorithm": "sha256", "language": "en", "digits": 8}
    assert "hexdigest()[:8]" in nb.cells[-1].source
    nb = new_notebook(cells=[])
    ExamSubmit(config=config, all_assignments=True).preprocess(nb, {"nbgrader": {"assignment": "e2"}})
    assert nb.metadata[exam_submit.METADATA_KEY]["digits"] == 0 and "hexdigest()\n" in nb.cells[-1].source


def test_the_cell_prints_the_code(tmp_path, monkeypatch):
    path = _notebook(tmp_path / "exam.ipynb", {"algorithm": "md5", "language": "ca", "digits": 5})
    monkeypatch.setenv("JPY_SESSION_NAME", path)
    code = exam_submit.vanilla_cells("ca", "md5", 5)[1]["source"]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, "cell", "exec"), {"input": lambda prompt: "si"})
    digest = hashlib.md5(open(path, "rb").read()).hexdigest()
    assert "    " + digest[:5] + "\n" in out.getvalue() and digest[5:9] not in out.getvalue()
    assert "MD5, primers 5 caràcters" in out.getvalue()
