"""The settings of the course, explained: what the "Course settings" dialog of the formgrader shows.

Every option set in the configuration files is listed with its value, its default and the help that nbgrader itself
gives for it (the ``help`` of the traitlet), grouped by the part of nbgrader it belongs to.
"""
import os
import re
from textwrap import dedent
from typing import Any, Dict, List, Optional

from ...distribution import BLOCK_END, BLOCK_START

#: The parts of nbgrader, in the order they are shown, with a title and what they are about.
SECTIONS = [
    ("CourseDirectory", "The course", "Its name and the folders of the course."),
    ("FormgradeExtension", "Formgrader", "This page: how students get the assignments, the Moodle buttons."),
    ("Exchange", "nbgrader exchange", "The shared folder through which students fetch and submit (JupyterHub)."),
    ("IncludeHeaderFooter", "Header and footer", "Notebooks added at the start and at the end of every notebook of the students."),
    ("ClearSolutions", "Student version", "What students get in place of the solutions."),
    ("SplitCells", "Questions in one cell", "How a question cell is split for the students."),
    ("ExamSubmit", "Exams handed in on paper", "The Submit button and the code that students copy on paper."),
    ("LateSubmissionPlugin", "Late submissions", "The penalty for submitting after the due date."),
    ("MoodleCollector", "Moodle: import", "Reading the submissions and the worksheet of Moodle."),
    ("MoodleExportPlugin", "Moodle: export", "Writing the grades and the feedback for Moodle."),
    ("Execute", "Running the notebooks", "How notebooks are run when they are autograded."),
    ("SaveAutoGrades", "Autograding", "How the output of a test cell becomes a score."),
    ("LimitOutput", "Output of the cells", "How much output of each cell is kept."),
    ("Validator", "Validate button", "What the students' Validate button checks."),
    ("GenerateFeedback", "Feedback", "The feedback that students get."),
]


#: Settings of Jupyter that the configuration files of nbgrader also read (jupyter_config.json): not shown.
JUPYTER_SECTIONS = {"KernelManager", "KernelSpecManager", "MultiKernelManager", "MappingKernelManager",
                    "ContentsManager", "FileContentsManager", "IdentityProvider", "SessionManager"}


def _classes() -> Dict[str, Any]:
    """The configurable classes of nbgrader, by name."""
    from ...apps.baseapp import NbGrader
    from ...apps.nbgraderapp import NbGraderApp
    from ...moodle import MoodleCollector, MoodleExportPlugin
    from .formgrader import FormgradeExtension
    classes: Dict[str, Any] = {}
    try:
        found = NbGraderApp().all_configurable_classes()
    except Exception:
        found = NbGrader()._classes_default()
    for cls in list(found) + [FormgradeExtension, MoodleCollector, MoodleExportPlugin]:
        for klass in cls.__mro__:
            if hasattr(klass, "class_traits") and klass.__name__ not in classes:
                classes[klass.__name__] = klass
    return classes


def _help(text: Optional[str]) -> str:
    """The help of an option as one paragraph (the first one, if there are several)."""
    text = dedent(text or "").strip()
    first = re.split(r"\n\s*\n", text)[0] if text else ""
    return re.sub(r"\s+", " ", first)


def _literal(value: Any) -> str:
    try:
        return repr(value)
    except Exception:
        return str(value)


def managed_options(config_path: str) -> List[str]:
    """The options that the formgrader wrote (its block at the end of nbgrader_config.py)."""
    try:
        with open(config_path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return []
    if BLOCK_START not in text:
        return []
    block = text.split(BLOCK_START, 1)[1].split(BLOCK_END, 1)[0]
    return re.findall(r"^c\.(\w+\.\w+)\s*=", block, re.M)


def describe(config, config_files: List[str], course_root: str) -> Dict[str, Any]:
    """The settings of the course, explained: ``{"files": [...], "sections": [{name, title, about, options: [{name,
    value, default, help, set_here}]}]}``. Only the options that are set in the configuration are listed."""
    classes = _classes()
    managed = set(managed_options(os.path.join(course_root, "nbgrader_config.py")))
    order = {name: i for i, (name, _, _) in enumerate(SECTIONS)}
    titles = {name: (title, about) for name, title, about in SECTIONS}
    sections = []
    for section in sorted(config.keys(), key=lambda name: (order.get(name, len(order)), name)):
        values = config[section]
        if not hasattr(values, "items"):
            continue
        cls = classes.get(section)
        if cls is None and (section.endswith("App") or section in JUPYTER_SECTIONS):
            continue   # a setting of Jupyter (jupyter_config.json, ...), not of the course
        traits = cls.class_traits(config=True) if cls is not None else {}
        title, about = titles.get(section, (section, _help(cls.__doc__) if cls is not None else ""))
        options = []
        for name, value in sorted(values.items()):
            if hasattr(value, "items") and name[:1].isupper():
                continue   # a nested section (Class.Other.option): not an option
            trait = traits.get(name)
            options.append({
                "name": name,
                "value": _literal(value),
                "default": _literal(trait.default()) if trait is not None and hasattr(trait, "default") else None,
                "help": _help(trait.help) if trait is not None else "Not an option of nbgrader (check the spelling).",
                "known": trait is not None,
                "set_here": "{}.{}".format(section, name) in managed,
            })
        if options:
            sections.append({"name": section, "title": title, "about": about, "options": options})
    # the files of nbgrader (Jupyter's own, such as jupyter_config.json, only hold settings of Jupyter)
    files = [f for f in config_files if os.path.basename(f).startswith("nbgrader_config")]
    return {"files": files, "sections": sections}
