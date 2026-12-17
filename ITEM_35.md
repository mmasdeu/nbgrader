# Item 35: One setup for the three ways of handing out assignments, and a guide in the formgrader

Requested: the formgrader showed a warning about the native release system (the exchange) not being set up, also to
people who use Moodle. Unify the native exchange and Moodle: detect which one is set up, allow choosing neither, and
make the main formgrader page guide the user through the steps.

## Before

- The Manage Assignments page had an "Instructions" accordion and three alerts: Windows (no exchange), an exchange
  folder that does not exist or is not writable, and a missing course id. They were shown whatever the course used.
- Moodle was a separate switch (`FormgradeExtension.moodle`), turned on by `moodle_init`; the Next Step column still
  proposed *Release* and *Collect* (exchange steps) to Moodle courses.

## What was done

- **Three methods**, `exchange`, `moodle` and `manual` ("by hand": the instructor hands out `release/` and puts the
  submissions in `submitted/`), in the new module `nbgrader/distribution.py`:
  - `detect()`: an explicit `c.FormgradeExtension.distribution` wins; otherwise Moodle if `FormgradeExtension.moodle`,
    the exchange if it is usable or `Exchange.root` is configured, else nothing chosen. A course id alone is not taken
    as a choice. It also says what is wrong with the exchange (folder missing or not writable, no course id, Windows).
  - `write_options()`: writes the options in a delimited block at the end of `nbgrader_config.py` (created if
    missing), replacing the block if it is there; the rest of the file is not touched. Values are written with `repr`,
    option names are validated (no code can be injected), `None` removes an option. The block is last, so it wins over
    earlier lines of the file.
  - `create_exchange_folder()`: creates the folder with mode 777 (as the exchange needs), or explains the `sudo`
    commands when it may not.
- **Config** `FormgradeExtension.distribution` (`""` by default = detect). `moodle_enabled()` follows it: a chosen
  method other than `moodle` hides the Moodle buttons even if `moodle = True` is still in the file. Choosing a method in
  the page also removes `moodle` from the block.
- **API** `GET/POST /formgrader/api/distribution`: the state (method, detected or chosen, the exchange's problem, config
  file), and the choice. Choosing Moodle in a course with no `nbgrader_config.py` runs the same setup as `moodle_init`
  (header and guide, in the chosen language). Choosing the exchange validates the course id and the folder (absolute
  path) and can create the folder.
- **Next Step** (`assignment_stage`) knows the method: Moodle proposes *Import from Moodle* after generating and
  *Export to Moodle* after grading; by hand has no release/collect/feedback steps; the exchange is as before. With no
  method the old behaviour is kept.
- **The page**: the instructions and the warnings are replaced by a *Getting started* box (`guide.js`, `guide.css`)
  with seven steps (method, create, write and generate, hand out, collect, grade, give back). Done steps are ticked
  (from the assignments in the table), the current one is open, the text of each step depends on the method, and a
  button does the next step of the assignment that is furthest behind. Step 1 is three cards (Moodle with a language
  menu, the exchange with its status or a small form, by hand). Once chosen, step 1 shows the method and a *Change* link;
  a broken exchange shows its problem (`#warning-exchange`, as the old alert) with a *Fix it* link. *Hide guide* is
  remembered in the browser. The Release, Collect and Release Feedback columns are shown only for the exchange.

## Tested

- `nbgrader/tests/utils/test_distribution.py`: detection in each case, the config block (rest of the file kept, block
  wins on reload, update, removal, injection refused), folder creation with mode 777, and the Next Step for each
  method. The existing tests (`tests/utils`, `tests/api`, `test_api.py`, `test_moodle.py`, the formgrader ones): 428
  passed.
- In JupyterLab 4.2 with a headless browser (XSRF on), a course with a generated assignment and no config: no
  warnings and the three cards; *By hand* wrote the block and removed the Next Step button; switching to Moodle gave
  *Import from Moodle*; the exchange with a missing course id showed the form, created the folder (777), showed the
  exchange columns, and *Release* put the assignment in the exchange; removing the folder showed `#warning-exchange`;
  *Hide guide* survived a reload.

## Not done / limits

- The galata UI tests were not run (as for the earlier items). One of them expects `#warning-exchange` for a broken
  exchange: the id is kept.
- The choice is written to the `nbgrader_config.py` of the folder where JupyterLab runs, not to a user or system config.
  An option set in a system config (e.g. `/etc/jupyter`) is seen by the detection but is overridden by the block.
