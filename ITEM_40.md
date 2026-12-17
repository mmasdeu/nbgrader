# Item 40: The guide follows the steps done outside nbgrader; "Course settings" instead of the configuration dump

Requested: clicking *Download* (for Moodle) should tick "Hand it out" in the guide, which otherwise never completes,
and the same for the next steps. Also: the "Current configuration" panel should be a button with a pop-up that explains
each setting.

## The steps done outside nbgrader

Handing out and giving back happen outside nbgrader for Moodle (uploading files to Moodle) and by hand, so the guide
could not see them: for Moodle "Hand it out" was only ticked once submissions were imported, and "Give the grades and
feedback back" never.

- `nbgrader/progress.py` records, per assignment, when it was **handed out** and **given back**, in
  `.nbgrader_progress.json` in the folder of the course.
- They are recorded when the instructor does them from the formgrader: downloading the student version for Moodle
  (*Download for Moodle* / *Moodle: download*), downloading the grades or the feedback of the export, or the new
  button **Mark as handed out** (by hand). `POST /formgrader/api/assignment/<id>/progress` records or forgets a step.
- **Stages and next steps** (`assignment_stage`): Moodle: generated → *Download for Moodle* → released → *Import from
  Moodle* → autograde → grade → *Export to Moodle* → (the export downloaded) done. By hand: generated → *Mark as handed
  out* → released → (submissions put in `submitted/`) → autograde → ... → generate feedback → done. The exchange is as
  before. A Moodle assignment graded again after new submissions asks for the export again.
- The row refreshes after a download, and the guide ticks the step. The guide's step texts name the buttons.

## Course settings

The "Current configuration" panel (a JSON dump of everything loaded, shown in debug mode) is replaced by a **Course
settings** button, which opens a dialog: the files read, then every option set, grouped by the part of nbgrader it
belongs to (The course, Formgrader, Header and footer, Student version, Exams handed in on paper, Late submissions,
Moodle import and export, ...), with its value, its default (if different), and **nbgrader's own help for the option**
(the `help` of the traitlet, so every option is explained, and stays right). Options set from the page (the block of the
formgrader) are marked *set here*; options that nbgrader does not know (a misspelling) are flagged. Settings of Jupyter
itself (`ServerApp`, ... from `jupyter_config.json`) are not shown. `GET /formgrader/api/course_settings`.

## Tested

- `test_distribution.py`: the stages with the recorded steps (Moodle and by hand), the progress file (record, forget,
  unreadable file), and the description of the settings (sections, order, defaults, help, *set here*, a misspelling,
  Jupyter's settings left out). `test_api.py`: the new fields of an assignment.
- In a browser, a Moodle course with a fully autograded assignment: *Download for Moodle* downloaded the notebook, the
  row went to *released* with *Import from Moodle*, the guide ticked "Hand it out"; after importing and autograding the
  next step was *Export to Moodle*; downloading `tasca.csv` from the export left no next step and the guide with all
  seven steps ticked. *By hand*: *Mark as handed out* took the assignment to *released*. *Course settings* listed the
  sections of the course with their help, without Jupyter's own.
