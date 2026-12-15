"""Multiple choice questions, as written by the "Multiple choice question" type of the Create assignment tool
(``src/create_assignment/choice.ts``): the first part of the answer cell is

    # Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".
    # The question, in **Markdown**.
    #   A) first option
    #   B) second option
    answer = None
    ...

This module reads that text, so that nbgrader can give the students the question as a Markdown cell of its own
(see :class:`nbgrader.preprocessors.SplitCells`) and show it in the preview."""
import re
from typing import List, Optional, Tuple

#: The first line of the answer cell of a multiple choice question (``HEADER`` in choice.ts).
CHOICE_HEADER = '# Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".'

_OPTION = re.compile(r"^#   ([A-J])\) ?(.*)$")
_LETTERS = "ABCDEFGHIJ"


def _parse(source: str) -> Optional[Tuple[str, List[str], int, int]]:
    """``(question, options, first option line, end of the comments)``, line numbers in ``source``, or None."""
    lines = source.split("\n")
    if lines[0] != CHOICE_HEADER:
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
