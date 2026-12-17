# Item 36: Templates in Catalan, and multiple choice questions in Catalan or Spanish

Requested: a better set of templates, all in Catalan: a blank one, one with each type of question, a fully manual one,
and a multiple choice quiz.

## What was done

- **Four templates** in `nbgrader/starter_notebooks/`, written by `tools/make_catalan_templates.py` (the script is
  the source; a test checks that the notebooks are what it writes):
  - `ca_tipus`, *Un exemple de cada tipus de pregunta* (10 points): a read-only code cell (`es_primer`), an autograded
    question in one cell, one with partial credit (the hidden tests end with the score), an autograded answer with two
    tests cells of 1 point, a multiple choice question, a written answer (question and model answer in one Markdown
    cell), code graded by hand, and a task followed by an empty cell. The first cell explains the types to the
    instructor, and the notes for the instructor are inside the solution regions, so they never reach the students.
  - `ca_test`, *Qüestionari tipus test*: ten multiple choice questions of 1 point (maths and one on Python), the default
    penalty 1/(n-1), and instructions for the students (also for those who see the options as code).
  - `ca_manual`, *Tot corregit a mà* (10 points): two written answers, code graded by hand, a task.
  - `ca_buida`, *En blanc*: a title cell.
  The code works in Python and in SageMath (`**`, no division whose result depends on the kernel, no imports), so it
  needs nothing installed in the students' kernel.
- **The "+ notebook" dialog** gets its templates from the server (`GET /formgrader/api/notebook_templates`, from
  `nbgrader.starter.TEMPLATE_CHOICES`), grouped *En català* (first) and *In English*, plus the configured `custom`
  template, and has a **kernel** menu: Python 3 and SageMath, plus the installed Python or Sage kernels; SageMath is
  preselected when it is installed. The SageMath exams keep their kernel (the menu is disabled for them). The POST of
  `…/notebook` takes `kernel`; an unknown kernel is refused.
- **Multiple choice questions in Catalan and Spanish.** The first line of the cell and the message of the check have
  English, Catalan and Spanish versions (`CHOICE_LANGUAGES` in `choice.ts`, `CHOICE_HEADERS` and `CHOICE_ONE_OF` in
  `nbgrader/choice.py`). Both parsers accept the three; a question keeps its language when it is edited in the popup or
  answered by a student; a new question (popup or *Add Multiple Choice Question*) takes the language of the questions
  already in the notebook, including the placeholders (*Pregunta 11*, *Primera opció*, ...).
- `nbgrader.choice.choice_cell_source()` writes the cell of a question as the JupyterLab extension does (a test compares
  it with the English text that `choice.ts` writes); the template script uses it.

## Tested

- `tests/apps/test_starter.py`: the templates are those of the script; valid metadata, unique ids (also after the
  split), 10 points, the types of each template, the quiz in Catalan, the kernel choice; and a run of
  `generate_assignment` and `autograde` with a Python kernel: the solutions get every autograded point (and the written
  answers, the code graded by hand and the tasks wait for manual grading), the released notebooks get 0, and wrong
  choices cost 1/3 (four options) or 1 (two). `tests/utils/test_choice_question.py`: the Catalan and Spanish first
  lines, and `choice_cell_source`. 475 tests of the affected areas passed.
- The same generate and autograde run, by hand, with the **SageMath 10.9** kernel: the same scores.
- In JupyterLab with a headless browser: the dialog (groups, SageMath preselected, the kernel menu disabled for the
  exam), notebooks created with each kernel; the quiz drawn as clickable options; choosing another correct option kept
  the Catalan text; *Add Multiple Choice Question* in that notebook wrote a Catalan question; the Student view.

## Notes

- Autograding with the SageMath kernel needs nbgrader to run with Sage's Python: `jupyter_client` replaces the
  `python` of the kernelspec of SageMath by the Python that runs nbgrader.
- The labels of the formgrader stay in English; only the templates and the multiple choice texts are in Catalan.
