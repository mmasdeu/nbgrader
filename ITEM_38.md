# Item 38: The Moodle setup only in the formgrader guide; "Moodle: download" works inside JupyterLab

Requested: remove the menu item **Nbgrader → Set Up the Course for Moodle…**, now that the Getting started guide of the
formgrader (item 35) chooses Moodle, after giving the guide what the menu had and it lacked. Also: the button
**Moodle: download** did nothing.

## "Moodle: download" did nothing

The formgrader runs in JupyterLab inside an iframe that `src/formgrader/index.ts` sandboxes with `allow-scripts`,
`allow-same-origin` and `allow-forms`. A sandboxed frame without **`allow-downloads`** has its downloads dropped
silently, so the button (which only navigates to the file) did nothing, and neither did the other downloads of the
formgrader (the CSV of the paper codes, ...). The tests of the earlier items opened `/formgrader` as a page of its own,
outside the iframe, where downloads work; that is why it was missed. Added `allow-downloads`, and `allow-popups` (the
links that open a new tab, such as the terminal link of the submissions page). Checked in JupyterLab: the button
downloads the notebook.

## The guide does what the menu did

What the menu item had and the guide did not:

1. **The name of the course**: the Moodle card asks for it (filled with the current course id or the folder name);
   it is passed to the setup of a new course, or written as `CourseDirectory.course_id`.
2. **A course with a configuration already**: before, the guide only switched the Moodle buttons on, and the notebooks
   got no header (name, last name, NIU). Now the card offers *Add the header of the notebooks and a guide* (ticked),
   which runs `nbgrader.moodle.profile.complete_course`: it writes `source/header.ipynb` and `README.md` only if they do
   not exist, and returns the options that the configuration does not set yet (`IncludeHeaderFooter.header`, the
   stubs of `ClearSolutions`, `ExamSubmit.language`), which go to the block of options of the formgrader. Nothing is
   replaced: a header configured elsewhere, stubs of your own or an existing header file are kept. If the course
   already has the header the card says so. While a Moodle course has no header, the guide says so and links to the
   card (`#warning-moodle-header`).

The menu's *Replace the configuration and the header* box is not carried over: it overwrote files, and the guide only
adds. `nbgrader moodle_init --force` still does it.

## Removed

The menu item and its palette command (`src/moodle/setup.ts`), its endpoint `/formgrader/api/moodle_setup`, and its
styles. `describe_course` stays (used by its tests, and harmless). `write_options` now also writes dictionaries of plain
values (the stubs), still as literals.

## Tested

- `test_moodle.py`: `complete_course` on a course with only a course id (files, options, the configuration read back,
  and nothing more the second time), and on a course with its own header file, guide, text stub and exam language
  (nothing replaced, nothing written; a header configured elsewhere is kept; an unknown language refused).
  `test_distribution.py`: dictionaries in the block of options, and values that are still refused.
- In JupyterLab 4.2 with a headless browser, with the formgrader opened from the Nbgrader menu (in its iframe): the
  menu has no setup item; on a course with a configuration and the exchange detected, *Change* → the Moodle card
  (course name, language, the box) → the header, the guide and the options were written, the course id updated, no
  warning left; *Generate* gave a notebook that starts with the NOM/COGNOMS/NIU cell; **Moodle: download** downloaded
  `p1.ipynb`.
