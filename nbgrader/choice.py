"""Multiple choice questions, as written by the "Multiple choice question" type of the Create assignment tool
(``src/create_assignment/choice.ts``): the first part of the answer cell is

    # Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".
    # The question, in **Markdown**.
    #   A) first option
    #   B) second option
    answer = None
    ...

(the first line can also be in Catalan or Spanish, see ``CHOICE_HEADERS``).

This module reads that text, so that nbgrader can give the students the question as a Markdown cell of its own
(see :class:`nbgrader.preprocessors.SplitCells`) and show it in the preview."""
import re
from typing import List, Optional, Tuple

#: The first line of the answer cell of a multiple choice question, by language (``CHOICE_LANGUAGES`` in
#: choice.ts): a question is written in the language of the others of its notebook.
CHOICE_HEADERS = {
    "en": '# Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".',
    "ca": '# Pregunta de resposta múltiple: assigneu a `answer` la lletra de la resposta triada, p. ex. answer = "A".',
    "es": '# Pregunta de respuesta múltiple: asigne a `answer` la letra de la respuesta elegida, p. ej. answer = "A".',
}

#: The message of the check that the answer is one of the options, by language.
CHOICE_ONE_OF = {
    "en": "Set answer to one of",
    "ca": "Assigneu a answer una de les lletres",
    "es": "Asigne a answer una de las letras",
}

#: The English first line (the default).
CHOICE_HEADER = CHOICE_HEADERS["en"]

_OPTION = re.compile(r"^#   ([A-J])\) ?(.*)$")
_LETTERS = "ABCDEFGHIJ"


def _parse(source: str) -> Optional[Tuple[str, List[str], int, int]]:
    """``(question, options, first option line, end of the comments)``, line numbers in ``source``, or None."""
    lines = source.split("\n")
    if lines[0] not in CHOICE_HEADERS.values():
        return None
    end = 1
    while end < len(lines) and lines[end].startswith("#"):
        end += 1
    comments = lines[1:end]
    # the options are the last lines of the comments: A), B), ... in order (a line of the question
    # that looks like an option is not one)
    for start in range(len(comments) - 1, -1, -1):
        first = _OPTION.match(comments[start])
        if not first or first.group(1) != "A":
            continue
        options: List[str] = []
        for line in comments[start:]:
            match = _OPTION.match(line)
            if not match or match.group(1) != _LETTERS[len(options)]:
                break
            options.append(match.group(2))
        else:
            if len(options) >= 2:
                question = "\n".join(
                    line[2:] if line.startswith("# ") else line[1:] for line in comments[:start]).rstrip()
                return question, options, start + 1, end
    return None


def choice_question(source: str) -> Optional[Tuple[str, List[str]]]:
    """The question (Markdown) and the options of a multiple choice question, read from the source of its answer
    cell, or None if the cell is not one."""
    parsed = _parse(source)
    return (parsed[0], parsed[1]) if parsed else None


def choice_options(source: str) -> Optional[List[str]]:
    """The options of a multiple choice question (see :func:`choice_question`), or None."""
    parsed = choice_question(source)
    return parsed[1] if parsed else None


def without_question(source: str) -> str:
    """The answer cell of a multiple choice question without the lines of the question (the header, the options and
    the code are kept). Any other source is returned as it is."""
    parsed = _parse(source)
    if parsed is None:
        return source
    _, _, first_option, end = parsed
    lines = source.split("\n")
    return "\n".join([lines[0]] + lines[first_option:])


def choice_cell_source(question: str, options: List[str], correct: int, penalty: Optional[float] = None,
                       language: str = "en") -> str:
    """The source of the instructor's cell of a multiple choice question, as the Create assignment tool writes it
    (``choiceCellSource`` in choice.ts): the answer, ``### AUTOGRADER TESTS`` and the tests. ``penalty`` is the
    fraction of the points that a wrong answer costs (by default 1 / (number of options - 1); 0 for none)."""
    if not 2 <= len(options) <= len(_LETTERS):
        raise ValueError("A multiple choice question has from 2 to {} options".format(len(_LETTERS)))
    if not 0 <= correct < len(options):
        raise ValueError("The correct option is not one of the options")
    if penalty is None:
        penalty = 1 / (len(options) - 1)
    letters = _LETTERS[:len(options)]
    lines = [CHOICE_HEADERS[language]]
    text = question.strip("\n").rstrip()
    if text:
        lines += ["# " + line if line else "#" for line in text.split("\n")]
    lines += ["#   {}) {}".format(letter, " ".join(option.split())) for letter, option in zip(letters, options)]
    right = letters[correct]
    lines += [
        "answer = None",
        "### BEGIN SOLUTION",
        'answer = "{}"'.format(right),
        "### END SOLUTION",
        "",
        "### AUTOGRADER TESTS",
        'assert answer in ({}), "{}: {}"'.format(
            ", ".join('"{}"'.format(letter) for letter in letters), CHOICE_ONE_OF[language], ", ".join(letters)),
        "### BEGIN HIDDEN TESTS",
    ]
    if penalty > 0:
        lines += [
            "# a wrong answer costs a fraction of the points of the question; no answer costs nothing",
            'if answer != "{}":'.format(right),
            '    display({{"application/vnd.nbgrader.score+json": {{"fraction": {}}}}}, raw=True)'.format(
                _js_number(-penalty)),
        ]
    else:
        lines.append('assert answer == "{}"'.format(right))
    lines.append("### END HIDDEN TESTS")
    return "\n".join(lines)


def _js_number(x: float) -> str:
    """A number as JavaScript writes it (``-0.5``, ``-1``, ``-0.3333333333333333``), so that the cell is the same
    as the one the Create assignment tool writes."""
    return str(int(x)) if x == int(x) else repr(x)
