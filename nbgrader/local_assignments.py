"""The assignments that a student has in their folder, without the nbgrader exchange: notebooks that came from Moodle
(or were handed out by hand). The Assignment List of JupyterLab shows them when there is no exchange.

A notebook is an assignment if nbgrader generated it: some of its cells have nbgrader metadata with a checksum (the
source notebooks of an instructor have none).
"""
import datetime
import json
import os
from typing import Any, Dict, List

from . import exam_submit

#: Folders never looked into.
SKIP = {".ipynb_checkpoints", "node_modules", "__pycache__", "site-packages", "miniforge3", "miniconda3", "anaconda3"}

#: The folders of an instructor's course (when the folder is a course), which hold copies, not the student's work.
COURSE_FOLDERS = {"source", "release", "submitted", "autograded", "feedback", "imports", "exports"}

#: Notebooks larger than this are not opened to check them.
MAX_SIZE = 20 * 1024 * 1024


def is_assignment(nb: Any) -> bool:
    """Did nbgrader generate this notebook (as a JSON dict)?"""
    if not isinstance(nb, dict):
        return False
    for cell in nb.get("cells", []):
        data = cell.get("metadata", {}).get("nbgrader") if isinstance(cell, dict) else None
        if isinstance(data, dict) and data.get("checksum"):
            return True
    return False


def describe(path: str, relative: str) -> Dict[str, Any]:
    """What the list shows of one notebook."""
    modified = datetime.datetime.fromtimestamp(os.stat(path).st_mtime)
    folder = os.path.dirname(relative)
    item: Dict[str, Any] = {
        "path": relative,
        "name": os.path.basename(relative),
        "folder": folder,
        "modified": modified.strftime("%Y-%m-%d %H:%M"),
        "exam": False,
        "locked": exam_submit.is_locked(path),
    }
    settings = exam_submit.settings(path)
    if settings is not None:
        item["exam"] = True
        if item["locked"]:
            status = exam_submit.status(path, settings["algorithm"], settings["digits"])
            item["code"] = status["code_shown"]
            item["algorithm"] = settings["algorithm"]
    return item


def find(root: str, max_depth: int = 4, max_folders: int = 2000) -> Dict[str, Any]:
    """The assignment notebooks under ``root`` (relative paths with ``/``), sorted by folder and name, and whether the
    search stopped early (too many folders)."""
    root = os.path.abspath(root)
    is_course = os.path.isfile(os.path.join(root, "nbgrader_config.py")) or \
        os.path.isfile(os.path.join(root, "gradebook.db"))
    found: List[Dict[str, Any]] = []
    folders = 0
    truncated = False
    for current, dirs, files in os.walk(root):
        folders += 1
        if folders > max_folders:
            truncated = True
            break
        relative_dir = os.path.relpath(current, root)
        depth = 0 if relative_dir == "." else relative_dir.count(os.sep) + 1
        dirs[:] = sorted(
            d for d in dirs
            if not d.startswith(".") and d not in SKIP and depth < max_depth
            and not (depth == 0 and is_course and d in COURSE_FOLDERS))
        for name in sorted(files):
            if not name.endswith(".ipynb") or name.startswith("."):
                continue
            path = os.path.join(current, name)
            try:
                if os.path.getsize(path) > MAX_SIZE:
                    continue
                with open(path, encoding="utf-8") as f:
                    nb = json.load(f)
            except (OSError, ValueError):
                continue
            if is_assignment(nb):
                relative = os.path.relpath(path, root).replace(os.sep, "/")
                found.append(describe(path, relative))
    found.sort(key=lambda item: (item["folder"].lower(), item["name"].lower()))
    return {"root": root, "is_course": is_course, "assignments": found, "truncated": truncated}
