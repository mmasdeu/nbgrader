"""Moodle's offline grading worksheet (a CSV file), and its names in the languages of the Campus Virtual."""
import csv
import re
import unicodedata

from typing import Dict, List, NamedTuple, Optional

#: The names that Moodle gives to the columns of the worksheet, and the text that its status column has
#: for a submission, in each language. The Catalan names are those used at the UAB (they come from
#: ``moodle_nbgrader``); the Spanish and English ones are Moodle's, from memory: if your Moodle shows
#: another name, give the right one with ``column_names`` (see :class:`nbgrader.moodle.MoodleSheet`).
LANGUAGES: Dict[str, Dict[str, str]] = {
    "ca": dict(identifier="Identificador", fullname="Nom complet", idnumber="Número ID",
               email="Adreça electrònica", status="Estat", grade="Qualificació",
               max_grade="Qualificació màxima", modified="Darrera modificació (tramesa)",
               submitted="S'ha tramès"),
    "es": dict(identifier="Identificador", fullname="Nombre completo", idnumber="Número de ID",
               email="Dirección de correo", status="Estado", grade="Calificación",
               max_grade="Calificación máxima", modified="Última modificación (entrega)",
               submitted="Enviado para calificar"),
    "en": dict(identifier="Identifier", fullname="Full name", idnumber="ID number",
               email="Email address", status="Status", grade="Grade",
               max_grade="Maximum Grade", modified="Last modified (submission)",
               submitted="Submitted for grading"),
}

#: The columns that the worksheet must have (the others are optional).
REQUIRED = ("identifier", "fullname", "status", "grade", "max_grade")


def plain(text: str) -> str:
    """Lower case, without accents or extra spaces: how names are compared."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.casefold().replace("’", "'")).strip()


class SheetError(Exception):
    """The worksheet cannot be read."""


class Row(NamedTuple):
    """A row of the worksheet: a participant of the course."""
    participant: str      # the number in "Participant123"
    fullname: str
    student_id: str       # the identifier of the student in the gradebook (the UAB's NIU)
    status: str
    submitted: bool       # whether Moodle says that something was submitted
    grade: str
    max_grade: str
    modified: str         # when the submission was last modified, as Moodle shows it
    data: Dict[str, str]  # the whole row


class MoodleSheet:
    """The offline grading worksheet of an assignment of Moodle.

    Arguments
    ---------
    path:
        The CSV file (``Descarrega el full de càlcul per qualificar``).
    student_id_chars:
        The student id is the first characters of the column with the ID number (7: the UAB's NIU).
    column_names:
        The names of the columns, by key (``identifier``, ``fullname``, ``idnumber``, ``email``, ``status``,
        ``grade``, ``max_grade``, ``modified``), if they are not those of one of the languages in ``LANGUAGES``.
    """

    def __init__(self, path: str, student_id_chars: int = 7, column_names: Optional[Dict[str, str]] = None):
        self.path = path
        self.student_id_chars = student_id_chars
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            self.fieldnames: List[str] = list(reader.fieldnames or [])
            self._lines = list(reader)
        self.language, self.names = self._detect(column_names or {})
        self.submitted_text = plain(self.names.get("submitted", ""))
        self.rows = [self._row(line) for line in self._lines]

    # ---------------------------------------------------------------- columns
    def _find(self, wanted: str) -> Optional[str]:
        """The real name of the column that is called `wanted` (compared without accents or case)."""
        target = plain(wanted)
        for name in self.fieldnames:
            if plain(name) == target:
                return name
        return None

    def _detect(self, overrides: Dict[str, str]):
        best = None
        for language, names in LANGUAGES.items():
            merged = {**names, **overrides}
            found = {key: self._find(name) for key, name in merged.items() if key != "submitted"}
            missing = [key for key in REQUIRED if found.get(key) is None]
            if not (found.get("idnumber") or found.get("email")):
                missing.append("idnumber")
            score = len(REQUIRED) + 1 - len(missing)
            if best is None or score > best[0]:
                best = (score, language, found, merged, missing)
        _, language, found, merged, missing = best
        if missing:
            raise SheetError(
                "The worksheet {!r} does not look like a Moodle grading worksheet: no column for {} "
                "(columns found: {}). If your Moodle uses other names, set them with `column_names`.".format(
                    self.path, ", ".join(missing), ", ".join(repr(n) for n in self.fieldnames)))
        self.columns = {key: name for key, name in found.items() if name is not None}
        return language, merged

    # ------------------------------------------------------------------- rows
    def _row(self, line: Dict[str, str]) -> Row:
        get = lambda key: (line.get(self.columns.get(key, ""), "") or "").strip()
        match = re.search(r"(\d+)\s*$", get("identifier"))
        id_text = get("idnumber") or get("email")
        status = get("status")
        return Row(
            participant=match.group(1) if match else "",
            fullname=get("fullname"),
            student_id=id_text[:self.student_id_chars],
            status=status,
            submitted=bool(self.submitted_text) and self.submitted_text in plain(status),
            grade=get("grade"),
            max_grade=get("max_grade"),
            modified=get("modified"),
            data=dict(line))

    def by_participant(self) -> Dict[str, Row]:
        return {row.participant: row for row in self.rows if row.participant}

    def by_student(self) -> Dict[str, Row]:
        return {row.student_id: row for row in self.rows if row.student_id}
