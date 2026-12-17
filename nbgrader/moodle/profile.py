"""Course profiles for ``nbgrader moodle_init``: the configuration, the header of the notebooks and a short guide, in
Catalan (as used at the UAB), Spanish and English."""
import os
import re

from textwrap import dedent
from typing import Any, Dict, List, Tuple

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

#: What changes with the language. The Catalan is that of the UAB (``mmasdeu/moodle_nbgrader``); the Spanish and the
#: English are translations of it.
PROFILES: Dict[str, Dict[str, str]] = {
    "ca": dict(
        header=(
            "Abans d'entregar, assegureu-vos que tot el bloc funciona correctament. Primer, **reinicieu el kernel** "
            "(al menú, trieu Kernel$\\rightarrow$Restart) i després **executeu totes les cel·les** (al menú, trieu "
            "Cell$\\rightarrow$Run All).\n\n"
            "Assegureu-vos d'emplenar a tot arreu on digui `EL CODI AQUÍ` o \"LA RESPOSTA AQUÍ\", i també el vostre "
            "**NOM**, **COGNOMS** i **NIU** a sota:"),
        identification='NOM = ""\nCOGNOMS = ""\nNIU = "" # (7 dígits)',
        code_stub="# ESCRIVIU EL CODI AQUÍ",
        text_stub="ESCRIVIU LA RESPOSTA AQUÍ",
        comment_course="Nom del curs",
        comment_header="Capçalera de totes les tasques (nom, cognoms i NIU de l'estudiant)",
        comment_stubs="El que reben els estudiants en lloc de la solució",
        comment_moodle="Campus Virtual (Moodle): botons per baixar la tasca, importar les trameses i exportar les notes",
        comment_late="Penalització per entrega tardana: l'hora de la tramesa es llegeix del full de qualificació",
        comment_exam=("Exàmens amb el codi copiat al full (botó Entrega): marqueu la casella Exam de la tasca al "
                      "formgrader; idioma del botó i funció de hash (md5, sha1 o sha256)"),
        guide_title="Com treballar amb el Campus Virtual",
        guide=dedent(
            """\
            1. `jupyter lab` en aquesta carpeta, i *Nbgrader → Formgrader*.
            2. *Add new assignment...* (**sense espais al nom**) i el botó *+ notebook* per afegir-hi un quadern.
               Es poden marcar les cel·les directament al quadern (botó *Create assignment* de la barra d'eines).
            3. *Generate* i *Preview*, i *Moodle: download* per baixar la tasca i penjar-la al Campus Virtual.
            4. Quan hi hagi entregues: al Campus Virtual, *Visualitza totes les trameses* →
               *Descarrega totes les trameses* (sense carpetes) i *Descarrega el full de càlcul per qualificar*.
            5. Al formgrader, *Moodle: import* i triar el zip i el CSV. (O bé, copiats a `imports/` com
               `TASCA.zip` i `TASCA.csv`: `nbgrader moodle_collect TASCA`.)
            6. El botó *Autograde submissions* du a la llista de trameses: *Autograde all* les corregeix totes, i
               des d'allà es fa la correcció manual si cal.
            7. *Moodle: export* (genera també la retroacció; o `nbgrader moodle_export TASCA`), i pujar al Campus Virtual `exports/TASCA.csv`
               (*Puja un full de qualificació*) i `exports/TASCA_feedback.zip` (*Penja múltiples fitxers de
               retroacció en un zip*).

            Al Moodle, als *Paràmetres de la tasca* → *Tipus de retroacció*, cal activar *Full de qualificació fora
            de línia* i *Fitxers de retroalimentació*.
            """),
    ),
    "es": dict(
        header=(
            "Antes de entregar, asegúrese de que todo el bloque funciona correctamente. Primero, **reinicie el "
            "kernel** (en el menú, elija Kernel$\\rightarrow$Restart) y después **ejecute todas las celdas** (en el "
            "menú, elija Cell$\\rightarrow$Run All).\n\n"
            "Asegúrese de rellenar en todos los sitios donde diga `EL CÓDIGO AQUÍ` o \"LA RESPUESTA AQUÍ\", y también "
            "su **NOMBRE**, **APELLIDOS** y **NIU** debajo:"),
        identification='NOMBRE = ""\nAPELLIDOS = ""\nNIU = "" # (7 dígitos)',
        code_stub="# ESCRIBA EL CÓDIGO AQUÍ",
        text_stub="ESCRIBA LA RESPUESTA AQUÍ",
        comment_course="Nombre del curso",
        comment_header="Cabecera de todas las tareas (nombre, apellidos y NIU del estudiante)",
        comment_stubs="Lo que reciben los estudiantes en lugar de la solución",
        comment_moodle="Campus Virtual (Moodle): botones para bajar la tarea, importar las entregas y exportar las notas",
        comment_late="Penalización por entrega tardía: la hora de la entrega se lee de la hoja de calificaciones",
        comment_exam=("Exámenes con el código copiado en la hoja (botón Entregar): marque la casilla Exam de la tarea "
                      "en el formgrader; idioma del botón y función de hash (md5, sha1 o sha256)"),
        guide_title="Cómo trabajar con el Campus Virtual",
        guide=dedent(
            """\
            1. `jupyter lab` en esta carpeta, y *Nbgrader → Formgrader*.
            2. *Add new assignment...* (**sin espacios en el nombre**) y el botón *+ notebook* para añadir un
               cuaderno. Las celdas se marcan en el propio cuaderno (botón *Create assignment* de la barra).
            3. *Generate* y *Preview*, y *Moodle: download* para bajar la tarea y subirla al Campus Virtual.
            4. Cuando haya entregas: en el Campus Virtual, *Ver todas las entregas* → *Descargar todas las
               entregas* (sin carpetas) y *Descargar la hoja de cálculo para calificar*.
            5. En el formgrader, *Moodle: import* y elegir el zip y el CSV. (O copiados en `imports/` como
               `TAREA.zip` y `TAREA.csv`: `nbgrader moodle_collect TAREA`.)
            6. El botón *Autograde submissions* lleva a la lista de entregas: *Autograde all* las corrige todas, y
               desde ahí se hace la corrección manual si hace falta.
            7. *Moodle: export* (genera también la retroalimentación; o `nbgrader moodle_export TAREA`), y subir `exports/TAREA.csv` (hoja de
               calificaciones) y `exports/TAREA_feedback.zip` (archivos de retroalimentación en un zip).

            En Moodle, en los *Ajustes de la tarea* → *Tipos de retroalimentación*, hay que activar *Hoja de
            calificación sin conexión* y *Archivos de retroalimentación*.
            """),
    ),
    "en": dict(
        header=(
            "Before submitting, make sure that everything works correctly. First, **restart the kernel** "
            "(in the menu, choose Kernel$\\rightarrow$Restart) and then **run all the cells** (in the menu, "
            "choose Cell$\\rightarrow$Run All).\n\n"
            "Make sure that you fill in everywhere it says `YOUR CODE HERE` or \"YOUR ANSWER HERE\", and also "
            "your **FIRST NAME**, **LAST NAME** and **STUDENT ID** below:"),
        identification='FIRST_NAME = ""\nLAST_NAME = ""\nSTUDENT_ID = "" # (7 digits)',
        code_stub="# YOUR CODE HERE",
        text_stub="YOUR ANSWER HERE",
        comment_course="Name of the course",
        comment_header="Header of every assignment (name, last name and student id)",
        comment_stubs="What the students get instead of the solution",
        comment_moodle="Moodle: buttons to download the assignment, import the submissions and export the grades",
        comment_late="Late penalties: the time of each submission is read from the grading worksheet",
        comment_exam=("Exams with the code copied on paper (Submit button): tick the Exam box of the assignment in "
                      "the formgrader; language of the button and hash function (md5, sha1 or sha256)"),
        guide_title="How to work with Moodle",
        guide=dedent(
            """\
            1. `jupyter lab` in this folder, and *Nbgrader → Formgrader*.
            2. *Add new assignment...* (**no spaces in the name**) and the *+ notebook* button to add a notebook.
               Cells are marked in the notebook itself (the *Create assignment* button of the toolbar).
            3. *Generate* and *Preview*, and *Moodle: download* to get the assignment and upload it to Moodle.
            4. When the submissions are in: in Moodle, *View all submissions* → *Download all submissions*
               (not in folders) and *Download grading worksheet*.
            5. In the formgrader, *Moodle: import* and choose the zip and the CSV. (Or copy them to `imports/`
               as `TASK.zip` and `TASK.csv`: `nbgrader moodle_collect TASK`.)
            6. The *Autograde submissions* button leads to the list of submissions: *Autograde all* grades all of
               them, and the manual grading is done from there if needed.
            7. *Moodle: export* (it generates the feedback too; or `nbgrader moodle_export TASK`), and upload `exports/TASK.csv` (grading
               worksheet) and `exports/TASK_feedback.zip` (feedback files in a zip).

            In the settings of the Moodle assignment, under *Feedback types*, switch on *Offline grading
            worksheet* and *Feedback files*.
            """),
    ),
}

#: How the languages are called, in their own language.
LANGUAGE_NAMES = {"ca": "Català", "es": "Castellano", "en": "English"}

CONFIG = '''c = get_config()

# {comment_course}
c.CourseDirectory.course_id = {course_id!r}

# {comment_header}
c.IncludeHeaderFooter.header = "source/header.ipynb"

# {comment_stubs}
c.ClearSolutions.begin_solution_delimeter = 'BEGIN SOLUTION'
c.ClearSolutions.end_solution_delimeter = 'END SOLUTION'
c.ClearSolutions.code_stub = {{'sage': '{code_stub}', 'python': '{code_stub}'}}
c.ClearSolutions.text_stub = '{text_stub}'

# {comment_moodle}
c.FormgradeExtension.moodle = True

# {comment_late}
# c.MoodleCollector.timestamp_source = 'sheet'
# c.MoodleCollector.timezone = 'Europe/Madrid'
# c.LateSubmissionPlugin.penalty_method = 'percent_per_day'
# c.LateSubmissionPlugin.penalty_percent = 10

# {comment_exam}
c.ExamSubmit.language = {language!r}
# c.ExamSubmit.algorithm = 'md5'
'''


class ProfileError(Exception):
    """The course cannot be set up."""


class ExistsError(ProfileError):
    """There is a configuration or a header already (and nothing was changed)."""

    files: List[str] = []


#: The names a course can have: they end up in the configuration file and in the gradebook.
_COURSE_ID = re.compile(r"^[\w\-. ]{1,64}$")


def valid_course_id(course_id: str) -> bool:
    """A course name is made of letters, digits, spaces, dots, hyphens and underscores (at most 64)."""
    return bool(_COURSE_ID.match(course_id or ""))


def describe_course(path: str) -> Dict[str, object]:
    """What is in the folder of a course, to tell the instructor before setting it up."""
    path = os.path.abspath(path)
    config = os.path.join(path, "nbgrader_config.py")
    header = os.path.join(path, "source", "header.ipynb")
    return {
        "root": path,
        "course_id": os.path.basename(path.rstrip(os.sep)),
        "config_exists": os.path.isfile(config),
        "header_exists": os.path.isfile(header),
        "moodle_configured": os.path.isfile(config) and "FormgradeExtension.moodle" in open(
            config, encoding="utf-8", errors="replace").read(),
        "languages": {code: name for code, name in LANGUAGE_NAMES.items()},
    }


def create_course(path: str, language: str = "ca", course_id: str = "", force: bool = False) -> List[str]:
    """Set up a course for Moodle in the directory `path`: the configuration, the header of the notebooks, the folder
    for the files of Moodle and a guide. Nothing is ever deleted: if the configuration or the header exist already,
    they are only replaced with ``force``.

    Returns the files that were written."""
    if language not in PROFILES:
        raise ProfileError("Unknown language {!r}: choose one of {}".format(language, ", ".join(sorted(PROFILES))))
    texts = PROFILES[language]
    path = os.path.abspath(path)
    course_id = course_id or os.path.basename(path.rstrip(os.sep))
    if not valid_course_id(course_id):
        raise ProfileError(
            "{!r} is not a name for a course: use letters, digits, spaces, dots, hyphens and underscores "
            "(at most 64)".format(course_id))
    config_path = os.path.join(path, "nbgrader_config.py")
    header_path = os.path.join(path, "source", "header.ipynb")
    guide_path = os.path.join(path, "README.md")
    existing = [p for p in (config_path, header_path) if os.path.exists(p)]
    if existing and not force:
        names = [os.path.relpath(p, path) for p in existing]
        error = ExistsError(
            "{} {} already (nothing was changed). Use --force to replace the configuration and the header "
            "(nothing else is touched).".format(", ".join(names), "exists" if len(names) == 1 else "exist"))
        error.files = names
        raise error

    os.makedirs(os.path.join(path, "source"), exist_ok=True)
    os.makedirs(os.path.join(path, "imports"), exist_ok=True)

    with open(config_path, "w", encoding="utf-8") as f:
        f.write(CONFIG.format(course_id=course_id, language=language, **texts))

    _write_header(header_path, texts)
    written = [config_path, header_path]
    if _write_guide(guide_path, texts):
        written.append(guide_path)
    return written


#: Where the header of the notebooks is, relative to the course (``IncludeHeaderFooter.header``).
HEADER = "source/header.ipynb"


def _write_header(header_path: str, texts: Dict[str, str]) -> None:
    header = new_notebook(cells=[
        new_markdown_cell(texts["header"]),
        new_code_cell(texts["identification"]),
        new_markdown_cell("---"),
    ])
    header.metadata["kernelspec"] = {"display_name": "SageMath", "language": "sage", "name": "sagemath"}
    nbformat.write(header, header_path)


def _write_guide(guide_path: str, texts: Dict[str, str]) -> bool:
    """Write the guide (README.md) unless there is one already."""
    if os.path.exists(guide_path):
        return False
    with open(guide_path, "w", encoding="utf-8") as f:
        f.write("# {}\n\n{}".format(texts["guide_title"], texts["guide"]))
    return True


def _configured(config: Any, section: str, option: str) -> bool:
    try:
        return section in config and option in config[section]
    except TypeError:
        return False


def complete_course(path: str, language: str, config: Any) -> Tuple[List[str], Dict[str, Any]]:
    """Add what a Moodle course needs to a course that has a configuration already, without replacing anything: the
    header of the notebooks (``source/header.ipynb``, unless there is one), the folder for the files of Moodle and the
    guide (unless there is one). ``config`` is the configuration of the course as it is: the options it does not set
    yet (the header, the stubs and the language of the exams, in ``language``) are returned, to be written in the block
    of options of the formgrader.

    Returns the files written and the options."""
    if language not in PROFILES:
        raise ProfileError("Unknown language {!r}: choose one of {}".format(language, ", ".join(sorted(PROFILES))))
    texts = PROFILES[language]
    path = os.path.abspath(path)
    os.makedirs(os.path.join(path, "source"), exist_ok=True)
    os.makedirs(os.path.join(path, "imports"), exist_ok=True)
    written = []
    options: Dict[str, Any] = {}

    configured_header = config["IncludeHeaderFooter"]["header"] if _configured(config, "IncludeHeaderFooter", "header") \
        else ""
    if not configured_header:
        header_path = os.path.join(path, HEADER)
        if not os.path.exists(header_path):
            _write_header(header_path, texts)
            written.append(header_path)
        options["IncludeHeaderFooter.header"] = HEADER
    if not _configured(config, "ClearSolutions", "code_stub"):
        options["ClearSolutions.code_stub"] = {"sage": texts["code_stub"], "python": texts["code_stub"]}
    if not _configured(config, "ClearSolutions", "text_stub"):
        options["ClearSolutions.text_stub"] = texts["text_stub"]
    if not _configured(config, "ExamSubmit", "language"):
        options["ExamSubmit.language"] = language
    guide_path = os.path.join(path, "README.md")
    if _write_guide(guide_path, texts):
        written.append(guide_path)
    return written, options


def has_header(path: str, config: Any) -> bool:
    """Do the notebooks of the course get a header (``IncludeHeaderFooter.header``, a file that exists)?"""
    if not _configured(config, "IncludeHeaderFooter", "header"):
        return False
    header = config["IncludeHeaderFooter"]["header"]
    return bool(header) and os.path.isfile(os.path.join(os.path.abspath(path), header))
