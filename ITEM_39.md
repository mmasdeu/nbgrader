# Item 39: The code of an exam: the hash function and the number of characters, per assignment

Requested: when ticking Exam, choose the hash (a dropdown, MD5 by default) and how many characters are shown (by
default the first 5).

## What was done

- **Dialog of the assignment** (pencil): when *Exam* is ticked, a row *Code: the first [5] characters of the [MD5]*
  (MD5, SHA-1, SHA-256). The number goes from 4 to the length of the hash (32, 40, 64), which means the whole hash; a
  note explains the trade-off (below). The *exam* label of the list says what the students copy.
- **Configuration**: per exam, `ExamSubmit.assignment_algorithms = {assignment: algorithm}` and
  `ExamSubmit.assignment_digits = {assignment: n}` (written by the formgrader, with `ExamSubmit.assignments`, in its
  block of options; unticking removes the three entries). Defaults for exams without their own: `ExamSubmit.algorithm`
  (md5) and the new `ExamSubmit.digits` (5; 0 is the whole hash).
- **The notebook** (metadata `nbgrader_submit`) carries `digits` besides `algorithm` and `language`. The server of the
  student computes the whole hash and gives the code (its first characters); the Submit dialog shows the code ("Els
  primers 6 caràcters del SHA-256 del fitxer ...") and the plain Python cell prints only the code. Notebooks generated
  before keep showing the whole hash (no `digits` in their metadata).
- **Check the paper codes**: the code of each submission in bold followed by the rest of the hash in grey; a typed code
  matches when it is as long as the code; the CSV has a `code` column besides the hash. The hash function and length
  are those of the assignment now.
- The hash functions are written MD5, SHA-1 and SHA-256 everywhere.

## The trade-off of a short code

5 hexadecimal characters are about a million codes. Someone who can compute hashes can change a notebook (a comment,
say) and try variants until the first 5 characters match, in seconds. So a short code catches changes by mistake and
identifies the file of each student, but does not stop a deliberate change; more characters do (16 already take far too
long to forge). This is said in the dialog, the help of `ExamSubmit.digits` and the README; the default is the 5 that
was asked for.

## Tested

- `test_exam_submit.py`: the code is the start of the hash (short codes as they are, long ones in groups), the limits
  of the number of characters, the settings of each exam and the defaults (also through the preprocessor and in the
  cell), the cell prints only the code. `test_api.py`: the new fields of an assignment. 279 tests of the affected areas
  passed.
- In a browser: the row appears only when Exam is ticked, with MD5 and 5; SHA-256 and 6 were written to the
  configuration and kept when the dialog was opened again; the generated notebook has them; Submit showed `9f07cb`, the
  start of the SHA-256 of the file, "Els primers 6 caràcters del SHA-256 ..."; on the check page 4 characters asked for
  more and the 6 (typed in capitals) matched.
