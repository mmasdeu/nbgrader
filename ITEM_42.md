# Item 42: One Nbgrader menu per kind of user, and a course switcher in the formgrader

Requested: unify the menu items (Assignment List, Course List, Formgrader) into the Formgrader, which would view and
switch courses, assignments and so on, to remove friction. Agreed form: one Formgrader entry with a course switcher, and
a menu that depends on the user, since students need the Assignment List and must not land in a grading tool (opening
the formgrader in a student's folder would also create a gradebook there).

## The menu

`GET /nbgrader/role` (students' server extension) says whether the folder of Jupyter is a course
(`nbgrader.courses.is_course`: a gradebook, or `nbgrader_config.py` and `source/`; a configuration alone is not enough,
students may have one). The menu is built after it:

- a course: **Formgrader**, **Create assignment**, then *Students' Assignment List*;
- anything else: **Assignments** (the students' list), then *Formgrader (for Instructors)…* (to start a course: it
  opens with the Getting started guide) and *Create assignment*.

*Course List* and *Formgrader (local)* are no longer in the menu (they stay in the command palette): the switcher does
what they did. In Notebook 7, the notebook pages keep *Create assignment* as before.

## The course switcher

Every page of the formgrader shows, at the top left, the course it shows (its `course_id`, or the folder's name, and
where it is) and **Switch course**, a dialog with:

- the courses in the folder of Jupyter and its folders (up to 3 deep, not inside another course, no hidden folders),
- the courses opened recently (`nbgrader_recent_courses.json` in Jupyter's data folder, the last 10),
- any folder, typed relative to the folder of Jupyter (checked: it must exist and be inside it); one that is not a
  course opens with the Getting started guide, which sets it up.

Opening a course goes through `/formgrader?path=...`, the mechanism of *Formgrader (local)*, which makes it the course
of the formgrader; the dialog says that this changes it in every tab. `GET/POST /formgrader/api/courses`.

## Tested

- `tests/utils/test_courses.py`: what is a course, finding courses (names from the configuration, depth, hidden
  folders, courses inside courses), the recent courses (order, limit), paths inside a folder.
- In JupyterLab with a headless browser (Jupyter's data folder in the scratch space): a folder with two courses
  (`Algebra/`, `Cursos/Calcul/`) and an ordinary folder: the menu was *Assignments, Formgrader (for Instructors)…,
  Create assignment*; the formgrader said "not set up yet" with *Switch course (2)*, which listed both; switching
  showed each course with its own assignments; `../etc` was refused; `notes` opened with the guide; the recent courses
  were recorded. Started inside `Algebra/`, the menu was *Formgrader, Create assignment, Students' Assignment List*, and
  the last opened the students' list. *Course List* is still in the palette.
