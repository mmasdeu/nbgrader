"""Course folders: telling a course from a student's folder, finding the courses under a folder, and remembering the
ones the formgrader opened.

A folder is a course if it has a gradebook (``gradebook.db``), or a configuration (``nbgrader_config.py``) and a
``source/`` folder. A student's folder has neither (its configuration, if any, is in Jupyter's folders).
"""
import json
import os
import re
from typing import Any, Dict, List

#: Folders never looked into when searching for courses.
SKIP = {".ipynb_checkpoints", "node_modules", "__pycache__", "site-packages", "miniforge3", "miniconda3", "anaconda3",
        "source", "release", "submitted", "autograded", "feedback", "imports", "exports"}

#: How many recent courses are remembered.
MAX_RECENT = 10


def is_course(path: str) -> bool:
    """Is this folder the folder of a course?"""
    return os.path.isfile(os.path.join(path, "gradebook.db")) or (
        os.path.isfile(os.path.join(path, "nbgrader_config.py")) and os.path.isdir(os.path.join(path, "source")))


def course_name(path: str) -> str:
    """The name of a course: its ``CourseDirectory.course_id`` if the configuration sets it plainly, else the name of
    the folder."""
    try:
        with open(os.path.join(path, "nbgrader_config.py"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        text = ""
    found = re.findall(r"""^\s*c\.CourseDirectory\.course_id\s*=\s*['"]([^'"\n]+)['"]""", text, re.M)
    return found[-1] if found else os.path.basename(os.path.normpath(path))


def describe(path: str, root: str) -> Dict[str, Any]:
    path = os.path.abspath(path)
    relative = os.path.relpath(path, root)
    return {"path": path, "relative": "" if relative == "." else relative.replace(os.sep, "/"),
            "name": course_name(path), "is_course": is_course(path)}


def discover(root: str, max_depth: int = 3, max_folders: int = 2000) -> List[Dict[str, Any]]:
    """The courses in ``root`` and its folders (not inside a course), sorted by path."""
    root = os.path.abspath(root)
    found = []
    folders = 0
    for current, dirs, _ in os.walk(root):
        folders += 1
        if folders > max_folders:
            break
        relative = os.path.relpath(current, root)
        depth = 0 if relative == "." else relative.count(os.sep) + 1
        if is_course(current):
            found.append(describe(current, root))
            dirs[:] = []          # a course inside a course is not looked for
            continue
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP and depth < max_depth)
    return sorted(found, key=lambda c: c["relative"].lower())


def _recent_file() -> str:
    from jupyter_core.paths import jupyter_data_dir
    return os.path.join(jupyter_data_dir(), "nbgrader_recent_courses.json")


def recent() -> List[str]:
    """The folders of the courses opened recently, the last one first."""
    try:
        with open(_recent_file(), encoding="utf-8") as f:
            paths = json.load(f)
    except (OSError, ValueError):
        return []
    return [p for p in paths if isinstance(p, str)] if isinstance(paths, list) else []


def remember(path: str) -> None:
    """Put a course first in the list of recent courses (nothing happens if the list cannot be written)."""
    path = os.path.abspath(path)
    paths = [path] + [p for p in recent() if p != path]
    try:
        os.makedirs(os.path.dirname(_recent_file()), exist_ok=True)
        with open(_recent_file(), "w", encoding="utf-8") as f:
            json.dump(paths[:MAX_RECENT], f, indent=1)
    except OSError:
        pass


def inside(path: str, root: str) -> bool:
    """Is ``path`` the folder ``root`` or one of its folders?"""
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)
