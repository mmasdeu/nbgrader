Working with Moodle (the Campus Virtual of the UAB)
===================================================

Moodle collects the work of the students and nbgrader grades it. Moodle has no way of giving the submissions to
another program, so the files are moved by hand: the instructor downloads two files from the assignment of
Moodle, and uploads two files with the grades. nbgrader reads and writes those files, so that nothing else has to be
done by hand: apart from setting up the course once, everything is done in the browser, in the formgrader and in the
page of Moodle.

This replaces the scripts of `moodle_nbgrader <https://github.com/mmasdeu/moodle_nbgrader>`_.

Setting up a course
-------------------

From JupyterLab: start it in the folder of the course (``cd AlgebraLineal; jupyter lab``) and choose **Nbgrader → Set Up the
Course for Moodle…** (or find it in the command palette). The dialog says which folder it is (the folder where JupyterLab was
started: that is where nbgrader looks for its configuration), asks the language and the name of the course, and writes the
files. If there is a configuration or a header already, nothing is changed unless you tick *Replace the configuration and
the header* (the notebooks and everything else are kept). It works at once: the Moodle buttons of the formgrader appear
without restarting JupyterLab. The same from the command line::

    nbgrader moodle_init AlgebraLineal
    cd AlgebraLineal
    jupyter lab

``moodle_init`` writes the configuration of the UAB (``nbgrader_config.py``), the header that every notebook gets,
with the name, last name and NIU of the student (``source/header.ipynb``), the folder ``imports/`` and a ``README.md``
that explains the steps. It never deletes anything: if there is a configuration already it changes nothing, unless
``--force`` is given (and then it only replaces the configuration and the header). The language of the header, the
text that the students get in place of the solution and the guide is Catalan (as at the UAB), or ``--language=es``
or ``--language=en``.

In an existing course, ``nbgrader moodle_init .`` adds this, and
``c.FormgradeExtension.moodle = True`` shows the Moodle buttons in the formgrader.

The cycle of an assignment
--------------------------

1. Create the assignment in the formgrader, write it, and *Generate* it. The button **Moodle: download** gives the
   student version (the notebook, or a zip if there are several); upload it to Moodle.
2. When the work is in, download from the assignment of Moodle the submissions (*Download all submissions*, **not in
   folders**) and the grading worksheet (*Download grading worksheet*). In the settings of the assignment, under
   *Feedback types*, *Offline grading worksheet* and *Feedback files* must be on.
3. **Moodle: import** (or ``nbgrader moodle_collect ASSIGNMENT`` with the files as ``imports/ASSIGNMENT.zip`` and
   ``imports/ASSIGNMENT.csv``) collects the submissions into ``submitted/<NIU>/<ASSIGNMENT>/``.
4. The next step, *Autograde submissions*, opens the list of submissions: **Autograde all** autogrades all of them, one after
   the other, showing the progress (from the command line, ``nbgrader autograde ASSIGNMENT``). Grade by hand there if needed.
5. **Moodle: export** (it generates the feedback first, so that it is that of the final grades; or, from the command line,
   ``nbgrader generate_feedback`` and ``nbgrader moodle_export ASSIGNMENT``) writes ``exports/ASSIGNMENT.csv``, to upload as *Upload
   grading worksheet*, and ``exports/ASSIGNMENT_feedback.zip``, to upload as *Upload multiple feedback files in a zip*.

What the collection does
------------------------

- The student id is the first 7 characters of the column *ID number* (the NIU); change ``MoodleCollector.student_id_chars``
  if yours are different. The worksheet links each file of the zip (``Full name_<participant>_assignsubmission_file_...``)
  to a student. Every participant of the worksheet becomes a student of the gradebook.
- A notebook is collected with the name of the notebook of the assignment, whatever the student called the file (if the
  assignment has several notebooks, with the name the student gave it, which must be that of a notebook of the assignment).
- A student who uploaded several notebooks to an assignment with one is graded on the most recent (by the date stored in
  the zip); the log says so. Someone who has submitted according to Moodle but has no notebook is reported.
- The names of the columns of the worksheet are recognised in Catalan, Spanish and English. If yours are different,
  give them with ``MoodleCollector.column_names`` and ``MoodleExportPlugin.column_names``, for example
  ``c.MoodleCollector.column_names = {"idnumber": "Matrícula"}``; the error message lists the columns that were found.
- **Late submissions.** By default the times are not read and nothing is late. With ``--timestamps=sheet`` (or the
  option of the dialog, or ``c.MoodleCollector.timestamp_source = 'sheet'``) the time of each submission is read from the
  column *Last modified (submission)*, in the time zone of the person who downloaded it (``MoodleCollector.timezone``,
  ``Europe/Madrid`` by default), and the due date of the assignment and ``LateSubmissionPlugin`` apply as for any
  submission. Check the first times (``--debug`` shows them) before relying on them.

What the export does
--------------------

- The grade is the score of the submission **after the late penalty**, and never below 0 (Moodle does not take negative
  grades, which multiple choice questions with negative marks can give: those students get 0, and the log says so).
- Only the students who have a submission are written. Their grade and the maximum grade (the maximum score of the
  assignment; ``MoodleExportPlugin.update_max_grade = False`` leaves it) are filled in; the other columns are kept.
- ``--decimal=,`` writes decimal commas, if Moodle wants them. The grades have at most two decimals.
- The feedback zip has the HTML of each student in the folder that Moodle expects, so that it can be uploaded in one go.
  A student without feedback is reported (``nbgrader generate_feedback``).

What has been checked
---------------------

The commands are tested with worksheets and zip files that imitate those of the Campus Virtual (invented students),
through the whole cycle, and the buttons of the formgrader were used in a browser. They have **not** been tried
against a real export: check the first one, in particular the format of the dates, the separator of the decimals and,
if Moodle is not in Catalan, the names of the columns.

Exam templates
--------------

The "+ notebook" button offers an exam in Catalan (*Examen en català*: no header, it comes from ``source/header.ipynb``)
and in English (``exam``). Both are five SageMath problems of ten points, with solutions and hidden tests with partial
credit.
