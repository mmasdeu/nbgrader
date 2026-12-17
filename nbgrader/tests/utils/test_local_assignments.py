"""The Assignment List without the exchange: the assignments in the student's folder (nbgrader.local_assignments)."""
import nbformat
from nbformat.v4 import new_code_cell, new_notebook

from ... import exam_submit
from ...local_assignments import find, is_assignment


def _write(path, released=True, exam=None):
    meta = {"nbgrader": {"grade_id": "q1", "grade": True, "solution": False, "locked": True, "points": 1,
                         "schema_version": 3}}
    if released:
        meta["nbgrader"]["checksum"] = "abc"
    nb = new_notebook(cells=[new_code_cell("assert True", metadata=meta)])
    if exam:
        nb.metadata[exam_submit.METADATA_KEY] = exam
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, str(path))


def test_finds_the_notebooks_of_nbgrader(tmp_path):
    _write(tmp_path / "Moodle" / "tasca.ipynb")
    _write(tmp_path / "examen.ipynb", exam={"algorithm": "md5", "language": "ca", "digits": 5})
    _write(tmp_path / "source.ipynb", released=False)                 # an instructor's source: not an assignment
    _write(tmp_path / ".hidden" / "copy.ipynb")                       # hidden folders are skipped
    _write(tmp_path / "a" / "b" / "c" / "d" / "e" / "deep.ipynb")     # too deep
    (tmp_path / "broken.ipynb").write_text("not json")
    found = find(str(tmp_path))
    assert [item["path"] for item in found["assignments"]] == ["examen.ipynb", "Moodle/tasca.ipynb"]
    exam = found["assignments"][0]
    assert exam["exam"] and not exam["locked"] and "code" not in exam and exam["folder"] == ""
    assert not found["is_course"] and not found["truncated"]

    # a submitted exam shows its code
    status = exam_submit.submit(str(tmp_path / "examen.ipynb"), "md5", 5)
    exam = find(str(tmp_path))["assignments"][0]
    assert exam["locked"] and exam["code"] == status["code"] and len(exam["code"]) == 5


def test_the_folders_of_a_course_are_skipped(tmp_path):
    (tmp_path / "nbgrader_config.py").write_text("c = get_config()\n")
    _write(tmp_path / "release" / "ps1" / "p1.ipynb")
    _write(tmp_path / "submitted" / "s1" / "ps1" / "p1.ipynb")
    _write(tmp_path / "work" / "p1.ipynb")
    found = find(str(tmp_path))
    assert found["is_course"] and [item["path"] for item in found["assignments"]] == ["work/p1.ipynb"]


def test_is_assignment():
    assert not is_assignment([]) and not is_assignment({"cells": []})
    assert is_assignment({"cells": [{"metadata": {"nbgrader": {"checksum": "x"}}}]})
