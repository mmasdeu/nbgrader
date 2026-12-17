"""How the students get their assignments: the *distribution method* of a course.

nbgrader can hand out assignments and take the submissions back in three ways:

``exchange``
    the nbgrader exchange: a folder shared by everybody on a server (JupyterHub); students fetch and submit from the
    Assignment List of JupyterLab, and the instructor releases and collects from the formgrader.
``moodle``
    Moodle (the Campus Virtual of the UAB): the instructor uploads the generated notebook to Moodle, and imports the zip of
    submissions and the grading worksheet that Moodle gives (see :mod:`nbgrader.moodle`).
``manual``
    by hand: the instructor hands out the files of ``release/<assignment>/`` and puts the submissions in
    ``submitted/<student id>/<assignment>/``.

The method is the option ``FormgradeExtension.distribution``. When it is not set it is worked out from the
configuration (:func:`detect`): Moodle if ``FormgradeExtension.moodle`` is on, the exchange if it works or if its folder
was configured, and otherwise none, in which case the formgrader asks. Choosing in the formgrader writes the option in
the configuration file of the course (:func:`write_options`).
"""
import os
import re
import sys

from typing import Any, Dict, Optional

METHODS = ("exchange", "moodle", "manual")

#: The lines that delimit the options written by the formgrader in ``nbgrader_config.py``.
BLOCK_START = "# --- set by the formgrader (Manage Assignments): edit here or remove the block ---"
BLOCK_END = "# --- end of the options set by the formgrader ---"


def _get(config: Any, section: str, name: str) -> Any:
    """An option of a (traitlets) configuration, or None if it is not set."""
    try:
        part = config.get(section, {}) if hasattr(config, "get") else {}
        return part.get(name) if hasattr(part, "get") and name in part else None
    except Exception:
        return None


def detect(config: Any, exchange_usable: bool, exchange_root: str, course_id: str) -> Dict[str, Any]:
    """The distribution method of a course and what is known about each method.

    Arguments
    ---------
    config:
        The configuration, as read from the files (so that a choice made while the server runs is seen).
    exchange_usable:
        Whether the exchange works: a course id, an exchange folder that exists, not Windows.
    exchange_root:
        The exchange folder.
    course_id:
        The course id ('' if there is none).

    Returns a dictionary with ``method`` (one of :data:`METHODS`, or None when no method is set up), ``source``
    (``chosen`` if it comes from ``FormgradeExtension.distribution``, ``detected`` otherwise), and the state of the
    ``exchange`` (``usable``, ``configured``, ``root``, ``course_id``, ``problem``) and of ``moodle``
    (``configured``).
    """
    windows = sys.platform == "win32"
    configured_root = _get(config, "Exchange", "root")
    moodle_on = bool(_get(config, "FormgradeExtension", "moodle"))

    problem = None
    if windows:
        problem = "The nbgrader exchange is not available on Windows."
    elif not course_id:
        problem = "The course has no course id (the option CourseDirectory.course_id)."
    elif not exchange_usable:
        problem = "The exchange folder {} does not exist or cannot be used.".format(exchange_root or "(not set)")

    chosen = _get(config, "FormgradeExtension", "distribution")
    if chosen in METHODS:
        method, source = chosen, "chosen"
    elif moodle_on:
        method, source = "moodle", "detected"
    elif exchange_usable or configured_root:
        method, source = "exchange", "detected"
    else:
        method, source = None, None

    return {
        "method": method,
        "source": source,
        "exchange": {
            "usable": bool(exchange_usable) and not windows,
            "configured": configured_root is not None,
            "root": exchange_root or "",
            "course_id": course_id or "",
            "problem": None if exchange_usable and not windows else problem,
            "windows": windows,
        },
        "moodle": {"configured": moodle_on},
    }


def _option_line(name: str, value: Any) -> str:
    section, option = name.split(".")
    if not (re.match(r"^[A-Za-z_]\w*$", section) and re.match(r"^[A-Za-z_]\w*$", option)):
        raise ValueError("Invalid option name: {!r}".format(name))
    simple = (str, bool, int, float)
    if not (isinstance(value, simple) or
            isinstance(value, list) and all(isinstance(item, simple) for item in value) or
            isinstance(value, dict) and all(isinstance(k, str) and isinstance(v, simple) for k, v in value.items())):
        raise ValueError("Invalid value for {}: {!r}".format(name, value))
    return "c.{}.{} = {!r}".format(section, option, value)


def write_options(config_path: str, options: Dict[str, Any]) -> None:
    """Set options in a configuration file, in a block of its own at the end of the file (it is created if missing).

    The rest of the file is not changed: the options in the block are set after it, so they win. Options already in the
    block are kept unless they are given again; a value of None removes an option from the block. Values are written as
    Python literals (``repr``), so they cannot inject code."""
    text = ""
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            text = f.read()
    before, block, after = text, [], ""
    if BLOCK_START in text and BLOCK_END in text.split(BLOCK_START, 1)[1]:
        before, rest = text.split(BLOCK_START, 1)
        inside, after = rest.split(BLOCK_END, 1)
        block = [line for line in inside.strip("\n").split("\n") if line.strip()]

    current: Dict[str, str] = {}
    for line in block:
        match = re.match(r"^c\.(\w+\.\w+)\s*=", line)
        if match:
            current[match.group(1)] = line
    for name, value in options.items():
        if value is None:
            current.pop(name, None)
        else:
            current[name] = _option_line(name, value)

    if not before.strip():
        before = "c = get_config()\n"
    lines = [before.rstrip("\n"), "", BLOCK_START] + [current[name] for name in sorted(current)] + [BLOCK_END]
    new_text = "\n".join(lines) + "\n" + after.lstrip("\n")
    tmp = config_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(new_text)
    os.replace(tmp, config_path)


def create_exchange_folder(root: str) -> Optional[str]:
    """Create the exchange folder, writable by everybody (as the nbgrader documentation asks). Returns None, or why it
    could not be done."""
    if not os.path.isabs(root):
        return "The exchange folder must be an absolute path."
    try:
        os.makedirs(root, exist_ok=True)
        os.chmod(root, 0o777)
    except OSError as e:
        return "The exchange folder {} could not be created ({}). Create it as an administrator, for example: " \
               "sudo mkdir -p {} && sudo chmod ugo+rwx {}".format(root, e.strerror or e, root, root)
    return None
