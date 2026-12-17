"""Steps of an assignment that nbgrader cannot see in its folders: when it was handed out and when the grades were
given back, outside nbgrader (uploading to Moodle, or handing out files by hand).

The formgrader records them when the instructor does them from it (downloading the student version or the export for
Moodle, or the button "Mark as handed out"), in ``.nbgrader_progress.json`` in the folder of the course::

    {"ps1": {"handed_out": "2026-12-17T19:30:00", "given_back": "2026-12-20T10:00:00"}}

They decide the stage and the next step of the assignment (see :func:`nbgrader.apps.api.assignment_stage`).
"""
import datetime
import json
import os
from typing import Dict

FILE_NAME = ".nbgrader_progress.json"

#: The steps that can be recorded.
EVENTS = ("handed_out", "given_back")


def _path(root: str) -> str:
    return os.path.join(root, FILE_NAME)


def read(root: str) -> Dict[str, Dict[str, str]]:
    """What has been recorded for every assignment (an empty dict if nothing, or if the file cannot be read)."""
    try:
        with open(_path(root), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {name: {k: v for k, v in events.items() if k in EVENTS}
            for name, events in data.items() if isinstance(events, dict)}


def events(root: str, assignment_id: str) -> Dict[str, str]:
    """What has been recorded for one assignment: ``{"handed_out": <time>, ...}``."""
    return read(root).get(assignment_id, {})


def mark(root: str, assignment_id: str, event: str, done: bool = True) -> None:
    """Record that a step was done now (or, with ``done=False``, forget it)."""
    if event not in EVENTS:
        raise ValueError("Unknown step {!r}: one of {}".format(event, ", ".join(EVENTS)))
    data = read(root)
    record = data.setdefault(assignment_id, {})
    if done:
        record[event] = datetime.datetime.now().replace(microsecond=0).isoformat()
    else:
        record.pop(event, None)
    if not record:
        data.pop(assignment_id, None)
    tmp = _path(root) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, _path(root))
