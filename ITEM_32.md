# Item 32: Integration with moodle_nbgrader (Moodle at the UAB)

Requested: investigate how to integrate with `mmasdeu/moodle_nbgrader` to make it easiest for UAB users, and then do:
(1) fix the scripts and the README, (2) package as plugins, (3) the UAB configuration and templates, (4) formgrader buttons.

## What `moodle_nbgrader` was, and what was wrong

A command line bridge: `collect` (unzip Moodle's zip into `submitted/<NIU>/<assignment>/`, using the worksheet to map
"Participant123" to the NIU), `gradesheet` (write the grades in the worksheet, zip the feedback), and a UAB
`nbgrader_config.py` (725 generated lines; the active ones: Catalan stubs, the header) and `header.ipynb`. Reading it
against this fork showed:

- the README told to use "View → Cell Toolbar → Create Assignment" (not in this fork);
- `gradesheet` wrote `submission.score`, the score **before** the late penalty, and `collect` never wrote
  `timestamp.txt`, so late penalties could not work at all;
- the check for dubious scores used `int(score)`: 0.75 was reported as 0, and negative marks (multiple choice) as errors;
- a single notebook per assignment (the first file of `release/<assignment>`);
- a student who uploaded two notebooks was not handled;
- the names of the columns were Catalan only (to change language, edit `i18n.py`);
- the README said `exports/<assignment>_feedback.zip` but the code wrote `feedback_<assignment>.zip`;
- Moodle takes no negative grades, which the new multiple choice questions can give.

## What was done

All in this fork, in the package `nbgrader/moodle/`; the old repository is now a thin wrapper.

1. **The scripts** (`/home/float/Claude/moodle_nbgrader`, branch `fork-integration`, committed, **not pushed**):
   `moodle_nbgrader` keeps `collect`, `gradesheet` and `release_zip` but calls the new commands (and explains
   what to install if nbgrader is the old one); `i18n.py` and the 725-line config are gone (the config is the short UAB
   profile, 22 lines); the README is rewritten in Catalan for the new workflow, with what has and has not been verified.
2. **Plugins and commands** (built on nbgrader's own extension points):
   - `nbgrader moodle_collect ASSIGNMENT`: `zip_collect` with the collector plugin `MoodleCollector`
     (`--zip`, `--csv`, `--timestamps=none|sheet`, `--timezone`). The worksheet (`MoodleSheet`) detects Catalan,
     Spanish or English columns (comparing without accents or case), or takes `column_names`, and explains what it found
     when it cannot read the file. The student id is the start of the ID number (`student_id_chars`, 7). The notebook is
     named as the only notebook of the assignment. The most recent of several uploads wins (by the date in the zip: a first
     version let nbgrader stop with "Duplicate submission file", or silently keep the one that sorted last). Everybody in
     the worksheet becomes a student (with the name of Moodle). Importing again replaces the earlier collection.
     `timestamps=sheet` reads the date of the last modification (`parse_moodle_datetime`: Catalan, Spanish and
     English long dates, numeric dates, 12 and 24 hours, in the given time zone, stored in UTC).
   - `nbgrader moodle_export ASSIGNMENT`: the export plugin `MoodleExportPlugin`: the grade is the score **after the late
     penalty** (the penalty is recomputed, as for the CSV export), at least 0 (logged), formatted with at most two
     decimals and `--decimal`; the maximum grade is updated; only students with a submission are written; the feedback
     is zipped in `<name>_<participant>_assignsubmission_file_/` folders (a student without feedback is reported).
   - `NbGraderAPI.moodle_collect` and `moodle_export`, used by the formgrader.
3. **UAB configuration and templates**: `nbgrader moodle_init FOLDER [--language ca|es|en] [--course-id] [--force]`
   writes the configuration (Catalan stubs without `raise`, as the UAB's; the header; `FormgradeExtension.moodle`; commented
   examples for late penalties), `source/header.ipynb` (NOM, COGNOMS, NIU), `imports/` and a guide, and **never deletes
   anything** (`quickstart --force` removes the whole folder; this does not): existing configuration or header are only
   replaced with `--force`. The Catalan, UAB-written text is that of `moodle_nbgrader`; the Spanish and the English are my
   translations. The exam in Catalan, `exam_ca` (`nbgrader/starter_notebooks/exam_ca.ipynb`), is the instructor's source
   with each answer and its tests in one cell and the same corrections as the English exam; it has no header (it comes
   from `source/header.ipynb`) so that, with the profile, the release has exactly the 24 cells of the original.
4. **Formgrader**: with `c.FormgradeExtension.moodle = True`, the *Next Step* column has *Moodle: download* (the generated
   notebook, or a zip), *Moodle: import* (a dialog: the zip, the worksheet, whether to read the times and their time zone;
   the files are saved in `imports/` and collected) and *Moodle: export* (writes the files and offers both for download).
   Endpoints under `/formgrader/api/moodle/<assignment>/` (`release`, `import`, `export`, `download/grades|feedback`); the
   assignment name must be a name (not a path) and the feature must be enabled.

## Afterwards: the whole cycle in the browser

The first version of step 4 left a gap: the formgrader had **no way of autograding all the submissions** (its page said
to use a terminal), so the cycle was not in the browser. Fixed:

- The page of the submissions has **Autograde all (N)**: it autogrades the submissions that are not autograded yet, one
  request at a time (the server answers in between and nothing times out), showing "Autograding 3 of 90: 1111111...", and
  at the end a summary with the students whose autograding failed and the last line of the error.
- **Moodle: export** generates the feedback first (`NbGraderAPI.moodle_export(generate_feedback=True)`), so that the zip is
  that of the final grades and there is no separate step; the command line is unchanged.
- The guides of `moodle_init` and of `moodle_nbgrader` say so.

## Afterwards: the course setup in JupyterLab

**Nbgrader → Set Up the Course for Moodle…** (menu and palette; `src/moodle/setup.ts`, endpoint `GET/POST
/formgrader/api/moodle_setup`) does what `nbgrader moodle_init` does. The course is the folder where JupyterLab was
started (nbgrader looks for `nbgrader_config.py` there, and one folder is one course: the dialog says which). It asks the
language and the name; if the configuration or the header exist it refuses, saying so, unless the box *Replace* is ticked
(nothing else is ever touched); what was typed is kept when it refuses, so that it can be corrected; afterwards it offers to
open the formgrader. The Moodle buttons work at once because the formgrader now reads the option `moodle` again from the
configuration files (`FormgradeExtension.moodle_enabled()`), so a restart is not needed.

Because the setup can be asked from the browser, the name of the course is checked (letters, digits, spaces, dots, hyphens
and underscores, at most 64) and written to the configuration as a Python string (`repr`), so that it cannot inject code
into `nbgrader_config.py`; the endpoint takes no path (the folder is the course folder) and is protected like the others.
Checked in a real JupyterLab with XSRF checking on, in an empty folder: the menu entry, the dialog, the files, a second
attempt (refused, then replaced with the box), an invalid name, Spanish, a file of the user that survives, and the formgrader
seeing the Moodle option without a restart.

What still needs something outside the formgrader: the **move of the files between the page of Moodle
and the formgrader** (the browser saves the downloads, and the import dialog asks for them). Removing that would need
Moodle's web services (a token for the instructor), which I have not investigated and which the Campus Virtual may not
allow.

## Tests

- `nbgrader/tests/apps/test_moodle.py` (46): a synthetic Catalan worksheet and zip (five participants: on time, a day late,
  wrong, no submission, submitted without a file) through `generate_assignment` → `moodle_collect` → `autograde` →
  `generate_feedback` → `moodle_export` (grades 10 / 9 / 0, the maximum grade, the feedback folders), also by default (no
  times), with decimal commas, a repeated import (a new submission replaces the old), a student with three notebooks, the
  API methods, a missing file; the sheet in the three languages, unknown columns, given columns; the names of the files
  (accents, underscores, folders); the dates; the profile in three languages, nothing deleted, `--force`, the command;
  the Catalan exam (structure, corrections, and in a course made by `moodle_init` the release has 24 cells and 7 stubs); the
  checks of the endpoints.
- By hand, in a real formgrader with a headless browser, with the same files: the three buttons, the import dialog with
  its validation, the download of the notebook, the export dialog and both downloads (grades 10, 9, 0).
- With a real SageMath kernel: the Catalan exam in a course made by `moodle_init`: 24 cells in the release, 7 Catalan
  stubs, no hidden tests, and every solution and hidden test runs with full marks.
- The wrapper of `moodle_nbgrader` against a real course (collect, gradesheet with decimal commas, release_zip) and with the
  old nbgrader (it explains what to install).

## Not verified, and how to check

All the data are invented imitations: **a real export of the Campus Virtual has not been used**. Check, with the first one:
(1) the Spanish and English names of the columns and the status text (they are Moodle's names from memory; the Catalan ones come
from `moodle_nbgrader`); (2) that the column *Número ID* holds the NIU in its first 7 characters (as `moodle_nbgrader` assumed);
(3) the format of the date in *Darrera modificació (tramesa)* (`--debug` shows how each was read), and that the time zone is
right; (4) whether Moodle wants `.` or `,` in the grades; (5) that Moodle accepts the zip of feedback with that folder naming
(the script used it). Because of (3) the times are not read unless asked (`timestamps=sheet`).
Also not tried: a course with several notebooks per assignment through the real Moodle, and the other languages of Moodle.
