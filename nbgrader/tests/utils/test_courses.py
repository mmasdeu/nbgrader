"""Course folders: telling a course from a student's folder, finding courses, the recent ones (nbgrader.courses)."""
import os

from ... import courses


def _course(path, course_id=None, gradebook=False):
    os.makedirs(os.path.join(path, "source"), exist_ok=True)
    with open(os.path.join(path, "nbgrader_config.py"), "w") as f:
        f.write("c = get_config()\n")
        if course_id:
            f.write("c.CourseDirectory.course_id = {!r}\n".format(course_id))
    if gradebook:
        open(os.path.join(path, "gradebook.db"), "w").close()


def test_is_course(tmp_path):
    assert not courses.is_course(str(tmp_path))
    (tmp_path / "nbgrader_config.py").write_text("c = get_config()\n")
    assert not courses.is_course(str(tmp_path))      # a configuration alone: a student's may have one
    (tmp_path / "source").mkdir()
    assert courses.is_course(str(tmp_path))
    other = tmp_path / "other"
    other.mkdir()
    (other / "gradebook.db").write_text("")
    assert courses.is_course(str(other))


def test_discover_and_names(tmp_path):
    _course(str(tmp_path / "Algebra"), "alg")
    _course(str(tmp_path / "Cursos" / "Calcul"))
    _course(str(tmp_path / "Algebra" / "inner"), "inner")     # inside a course: not looked for
    _course(str(tmp_path / ".hidden" / "x"))
    _course(str(tmp_path / "a" / "b" / "c" / "deep"))         # too deep
    found = courses.discover(str(tmp_path))
    assert [(c["relative"], c["name"]) for c in found] == [("Algebra", "alg"), ("Cursos/Calcul", "Calcul")]
    assert courses.describe(str(tmp_path), str(tmp_path))["relative"] == ""


def test_recent(tmp_path, monkeypatch):
    monkeypatch.setenv("JUPYTER_DATA_DIR", str(tmp_path / "data"))
    assert courses.recent() == []
    for name in ("a", "b", "a"):
        courses.remember(str(tmp_path / name))
    assert courses.recent() == [str(tmp_path / "a"), str(tmp_path / "b")]
    for i in range(courses.MAX_RECENT + 3):
        courses.remember(str(tmp_path / str(i)))
    assert len(courses.recent()) == courses.MAX_RECENT


def test_inside(tmp_path):
    assert courses.inside(str(tmp_path), str(tmp_path))
    assert courses.inside(str(tmp_path / "x" / "y"), str(tmp_path))
    assert not courses.inside(str(tmp_path) + "-other", str(tmp_path))
    assert not courses.inside(os.path.join(str(tmp_path), ".."), str(tmp_path))
