"""Submitting an exam on paper: the student locks the notebook and writes its hash down.

During an exam without network the student, when done, locks the notebook (the file becomes read-only, so that nothing
can change it any more) and copies on paper a hash of the file (MD5 by default). Later, with the network back, the file
is uploaded to Moodle; the hash on paper proves that it is the one that was there at the end of the exam.

Two ways of doing it, with the same result (the file read-only, the hash of its bytes):

- the **Submit** button of the notebook toolbar (the JupyterLab extension of nbgrader, with its server extension):
  it saves the notebook, locks it, and shows the hash;
- without nbgrader, a **code cell** at the end of the notebook (:func:`vanilla_cells`) that does the same from the
  kernel, in plain Python (it works in SageMath too).

The instructor enables it with the preprocessor :class:`nbgrader.preprocessors.ExamSubmit` (or the "Exam" box of an
assignment in the formgrader), which marks the notebooks of the students (metadata ``nbgrader_submit``) and adds the
cell; :func:`submission_hashes` gives the hashes of the submissions, to compare with the papers.
"""
import datetime
import glob
import hashlib
import json
import os
import stat
from typing import Any, Dict, List, Optional

#: The metadata of a notebook that has the Submit button: ``{"algorithm": "md5", "language": "ca"}``.
METADATA_KEY = "nbgrader_submit"

#: The hash functions that can be chosen (the shorter, the easier to copy on paper).
ALGORITHMS = ("md5", "sha1", "sha256")

LANGUAGES = ("en", "ca", "es")

#: The write permissions that locking removes.
_WRITE = stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH


def file_hash(path: str, algorithm: str = "md5") -> str:
    """The hash (hexadecimal) of the bytes of a file."""
    if algorithm not in ALGORITHMS:
        raise ValueError("Unknown hash algorithm {!r}: use one of {}".format(algorithm, ", ".join(ALGORITHMS)))
    digest = hashlib.new(algorithm)
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def grouped(digest: str, size: int = 4) -> str:
    """A hash in groups of four characters, easier to copy on paper: ``d41d 8cd9 8f00 ...``."""
    return " ".join(digest[i:i + size] for i in range(0, len(digest), size))


def normalize(digest: str) -> str:
    """A hash as copied from a paper: without spaces or dashes, in lower case."""
    return "".join(ch for ch in digest.lower() if ch not in " -:\t\n")


def is_locked(path: str) -> bool:
    """Is the file read-only (nobody may write it)?"""
    return not (os.stat(path).st_mode & _WRITE)


def lock(path: str) -> None:
    """Make the file read-only for everybody (JupyterLab then refuses to save it)."""
    os.chmod(path, os.stat(path).st_mode & ~_WRITE)


def unlock(path: str) -> None:
    """Let the owner write the file again."""
    os.chmod(path, os.stat(path).st_mode | stat.S_IWUSR)


def settings(path: str) -> Optional[Dict[str, str]]:
    """The settings of the Submit button of a notebook file (its metadata ``nbgrader_submit``), or None if the
    notebook has none (or is not a notebook)."""
    try:
        with open(path, encoding="utf-8") as f:
            nb = json.load(f)
    except (OSError, ValueError):
        return None
    meta = nb.get("metadata", {}).get(METADATA_KEY) if isinstance(nb, dict) else None
    if not isinstance(meta, dict):
        return None
    algorithm = meta.get("algorithm", "md5")
    language = meta.get("language", "en")
    return {"algorithm": algorithm if algorithm in ALGORITHMS else "md5",
            "language": language if language in LANGUAGES else "en"}


def status(path: str, algorithm: str = "md5") -> Dict[str, Any]:
    """What the student is shown: whether the file is locked and, if so, its hash."""
    locked = is_locked(path)
    modified = datetime.datetime.fromtimestamp(os.stat(path).st_mtime)
    result: Dict[str, Any] = {
        "name": os.path.basename(path),
        "algorithm": algorithm,
        "locked": locked,
        "modified": modified.strftime("%Y-%m-%d %H:%M:%S"),
    }
    if locked:
        digest = file_hash(path, algorithm)
        result.update({"hash": digest, "grouped": grouped(digest)})
    return result


def submit(path: str, algorithm: str = "md5") -> Dict[str, Any]:
    """Lock the file, then hash it: nothing can change it between the two."""
    lock(path)
    return status(path, algorithm)


def submission_hashes(coursedir, assignment_id: str, algorithm: str = "md5") -> List[Dict[str, str]]:
    """The hash of every submitted notebook of an assignment (``submitted/<student>/<assignment>/*.ipynb``: copies of
    the uploaded files, byte for byte), sorted by student and notebook."""
    rows = []
    top = os.path.join(coursedir.root, coursedir.submitted_directory)
    students = sorted(os.listdir(top)) if os.path.isdir(top) else []
    for student in students:
        folder = coursedir.format_path(coursedir.submitted_directory, student, assignment_id)
        for notebook in sorted(glob.glob(os.path.join(folder, "*.ipynb"))):
            digest = file_hash(notebook, algorithm)
            rows.append({"student": student, "notebook": os.path.splitext(os.path.basename(notebook))[0],
                         "algorithm": algorithm, "hash": digest, "grouped": grouped(digest)})
    return rows


# --- the cell for students without nbgrader ---------------------------------------------------------------------------

_TEXTS = {
    "en": {
        "title": "## Submitting the exam",
        "intro": (
            "When you are done: if the toolbar has a **Submit** button, use it. Otherwise **save** the notebook "
            "(Ctrl+S) and run the next cell (answer yes). Either way the notebook is locked (you will not be able to change it) and "
            "you get a code: **copy it on the paper** that you hand in. Then you can upload this file, as it is, when "
            "you are told to."),
        "not_found": "The file of this notebook cannot be found: ask the instructor.",
        "done": "The notebook {name} is locked. Copy this code ({algorithm}) on the paper:",
        "saved": "It contains what was saved at {time}. If you changed something after that, it is not included: "
                 "run unlock(), save (Ctrl+S) and run this cell again (the code changes). If Jupyter says that the "
                 "notebook cannot be saved, that is expected: it is locked.",
        "unlocked": "The notebook is unlocked: the code you copied is no longer valid.",
        "unlock": "unlock",
        "ask": "Lock the notebook and get its code? You will not be able to change it afterwards. Type yes and press Enter: ",
        "yes": ["yes", "y"],
        "not_now": "Not locked: the notebook can still be changed.",
    },
    "ca": {
        "title": "## Entrega de l'examen",
        "intro": (
            "Quan hàgiu acabat: si a la barra d'eines hi ha el botó **Entrega**, feu-lo servir. Si no, **deseu** el "
            "quadern (Ctrl+S) i executeu la cel·la següent (responeu si). En tots dos casos el quadern queda bloquejat (no el podreu "
            "modificar) i obtindreu un codi: **copieu-lo al full** que lliureu. Després podreu pujar aquest fitxer, tal "
            "com està, quan us ho indiquin."),
        "not_found": "No es troba el fitxer d'aquest quadern: aviseu el professor.",
        "done": "El quadern {name} està bloquejat. Copieu aquest codi ({algorithm}) al full:",
        "saved": "Conté el que es va desar a les {time}. Si després hi heu fet canvis, no hi són: executeu "
                 "desbloqueja(), deseu (Ctrl+S) i torneu a executar aquesta cel·la (el codi canvia). Si el Jupyter diu "
                 "que no pot desar el quadern, és normal: està bloquejat.",
        "unlocked": "El quadern està desbloquejat: el codi que heu copiat ja no és vàlid.",
        "unlock": "desbloqueja",
        "ask": "Voleu bloquejar el quadern i obtenir-ne el codi? Després ja no el podreu modificar. Escriviu si i premeu Retorn: ",
        "yes": ["si", "sí", "s"],
        "not_now": "No s'ha bloquejat: encara podeu modificar el quadern.",
    },
    "es": {
        "title": "## Entrega del examen",
        "intro": (
            "Cuando haya terminado: si en la barra de herramientas está el botón **Entregar**, úselo. Si no, **guarde** "
            "el cuaderno (Ctrl+S) y ejecute la celda siguiente (responda si). En ambos casos el cuaderno queda bloqueado (no podrá "
            "modificarlo) y obtendrá un código: **cópielo en la hoja** que entregue. Después podrá subir este fichero, "
            "tal como está, cuando se lo indiquen."),
        "not_found": "No se encuentra el fichero de este cuaderno: avise al profesor.",
        "done": "El cuaderno {name} está bloqueado. Copie este código ({algorithm}) en la hoja:",
        "saved": "Contiene lo que se guardó a las {time}. Si después ha hecho cambios, no están: ejecute "
                 "desbloquear(), guarde (Ctrl+S) y vuelva a ejecutar esta celda (el código cambia). Si Jupyter dice "
                 "que no puede guardar el cuaderno, es normal: está bloqueado.",
        "unlocked": "El cuaderno está desbloqueado: el código que ha copiado ya no es válido.",
        "unlock": "desbloquear",
        "ask": "¿Bloquear el cuaderno y obtener su código? Después ya no podrá modificarlo. Escriba si y pulse Intro: ",
        "yes": ["si", "sí", "s"],
        "not_now": "No se ha bloqueado: todavía puede modificar el cuaderno.",
    },
}

# Plain Python (and SageMath: no numbers that the preparser would change into Sage integers where it matters, and the
# file is found from the variable that Jupyter gives the kernel, JPY_SESSION_NAME, or the one of VS Code).
_CODE = '''\
import hashlib as _hashlib, os as _os, stat as _stat, time as _time
_path = _os.environ.get("JPY_SESSION_NAME") or globals().get("__vsc_ipynb_file__") or ""
if not _os.path.isfile(_path):
    raise RuntimeError({not_found!r})
def {unlock}():
    _os.chmod(_path, _os.stat(_path).st_mode | _stat.S_IWUSR)
    print({unlocked!r})
# (Run All stops here and asks: the notebook is only locked if the answer is yes)
if input({ask!r}).strip().lower() in {yes!r}:
    _os.chmod(_path, _os.stat(_path).st_mode & ~(_stat.S_IWUSR | _stat.S_IWGRP | _stat.S_IWOTH))
    with open(_path, "rb") as _file:
        _code = _hashlib.new({algorithm!r}, _file.read()).hexdigest()
    print({done!r}.format(name=_os.path.basename(_path), algorithm={algorithm_name!r}))
    print()
    print("    " + " ".join(_code[_i:_i + 4] for _i in range(0, len(_code), 4)))
    print()
    print({saved!r}.format(time=_time.strftime("%H:%M:%S", _time.localtime(_os.stat(_path).st_mtime))))
else:
    print({not_now!r})'''


def vanilla_cells(language: str = "en", algorithm: str = "md5") -> List[Dict[str, Any]]:
    """The cells added at the end of the students' notebooks: what to do, and a code cell that locks the notebook and
    prints its hash without nbgrader. Both are ordinary cells (not graded), that cannot be edited or deleted."""
    from nbformat.v4 import new_code_cell, new_markdown_cell
    texts = _TEXTS.get(language, _TEXTS["en"])
    code = _CODE.format(not_found=texts["not_found"], algorithm=algorithm, algorithm_name=algorithm.upper(),
                        unlock=texts["unlock"], unlocked=texts["unlocked"], done=texts["done"], saved=texts["saved"],
                        ask=texts["ask"], yes=tuple(texts["yes"]), not_now=texts["not_now"])
    meta = {"editable": False, "deletable": False, METADATA_KEY: {"cell": True}}
    text = new_markdown_cell("{}\n\n{}".format(texts["title"], texts["intro"]), metadata=dict(meta))
    cell = new_code_cell(code, metadata=dict(meta, jupyter={"source_hidden": True}))
    return [text, cell]


def _section(config, name: str) -> Dict[str, Any]:
    try:
        return dict(config[name]) if name in config else {}
    except (KeyError, TypeError):
        return {}


def exam_assignments(config) -> List[str]:
    """The assignments that are exams, in a (traitlets) configuration: ``ExamSubmit.assignments``."""
    value = _section(config, "ExamSubmit").get("assignments", [])
    return [str(name) for name in value] if isinstance(value, (list, tuple)) else []


def is_exam(config, assignment_id: str) -> bool:
    """Do the notebooks of an assignment get the Submit button (``ExamSubmit.assignments`` or
    ``ExamSubmit.all_assignments``)?"""
    section = _section(config, "ExamSubmit")
    return bool(section.get("all_assignments", False)) or assignment_id in exam_assignments(config)


def exam_algorithm(config) -> str:
    """The hash function of the exams of a course (``ExamSubmit.algorithm``, md5 by default)."""
    value = _section(config, "ExamSubmit").get("algorithm", "md5")
    return value if value in ALGORITHMS else "md5"
