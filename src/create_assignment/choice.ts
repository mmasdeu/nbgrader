/**
 * Multiple choice questions.
 *
 * nbgrader has no multiple choice cells, so a question is made of the cells it
 * already knows: an autograded answer cell, in which the student sets `answer`
 * to the letter of the chosen option, and an autograded tests cell after it that
 * checks the letter. Nothing is stored in the metadata: the cells are
 * recognised, and the question read back, from their text. That also keeps the
 * correct answer out of the notebook the students get, since it is only in the
 * solution region and the hidden tests.
 *
 *     # Multiple choice question: ...
 *     #   A) first option
 *     #   B) second option
 *     answer = None
 *     ### BEGIN SOLUTION
 *     answer = "B"
 *     ### END SOLUTION
 *
 *     assert answer in ("A", "B"), "Set answer to one of: A, B"
 *     ### BEGIN HIDDEN TESTS
 *     assert answer == "B"
 *     ### END HIDDEN TESTS
 */

/** The letters of the options. */
export const LETTERS = 'ABCDEFGHIJ';
export const MAX_OPTIONS = LETTERS.length;
export const MIN_OPTIONS = 2;

export const DEFAULT_OPTIONS = ['First option', 'Second option', 'Third option'];

const HEADER = '# Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".';

export interface IChoice {
  options: string[];
  /** The index of the correct option. */
  correct: number;
}

/** Clean the text of the options: one line each, no empty ones, at most MAX_OPTIONS. */
export function cleanOptions(text: string | string[]): string[] {
  const lines = Array.isArray(text) ? text : text.split('\n');
  return lines
    .map(line => line.replace(/\s+/g, ' ').trim())
    .filter(line => line !== '')
    .slice(0, MAX_OPTIONS);
}

/** The source of the answer cell. */
export function choiceAnswerSource(options: string[], correct: number): string {
  const lines = [HEADER];
  options.forEach((option, i) => lines.push(`#   ${LETTERS[i]}) ${option}`));
  lines.push('answer = None');
  lines.push('### BEGIN SOLUTION');
  lines.push(`answer = "${LETTERS[correct]}"`);
  lines.push('### END SOLUTION');
  return lines.join('\n');
}

/** The source of the tests cell that checks the answer cell. */
export function choiceTestSource(count: number, correct: number): string {
  const letters = Array.from({ length: count }, (_, i) => LETTERS[i]);
  const quoted = letters.map(letter => `"${letter}"`).join(', ');
  return [
    `assert answer in (${quoted}), "Set answer to one of: ${letters.join(', ')}"`,
    '### BEGIN HIDDEN TESTS',
    `assert answer == "${LETTERS[correct]}"`,
    '### END HIDDEN TESTS'
  ].join('\n');
}

/**
 * The options of a multiple choice question, read from the header of its answer
 * cell. This works on the instructor's cell and on the student's (where the
 * solution region has been replaced), or returns null for any other cell.
 */
export function parseOptions(source: string): string[] | null {
  const lines = source.split('\n');
  if (lines[0] !== HEADER) {
    return null;
  }
  const options: string[] = [];
  for (const line of lines.slice(1)) {
    const match = /^#   ([A-J])\) ?(.*)$/.exec(line);
    if (!match || match[1] !== LETTERS[options.length]) {
      break;
    }
    options.push(match[2]);
  }
  return options.length >= MIN_OPTIONS ? options : null;
}

/**
 * The index of the option a student has chosen (the line `answer = "B"` outside
 * a solution region), or null if the answer has not been given.
 */
export function readAnswer(source: string): number | null {
  const options = parseOptions(source);
  if (options === null) {
    return null;
  }
  for (const line of source.split('\n')) {
    if (line.trim() === '### BEGIN SOLUTION') {
      return null;
    }
    const match = /^answer = "([A-J])"\s*$/.exec(line);
    if (match && LETTERS.indexOf(match[1]) < options.length) {
      return LETTERS.indexOf(match[1]);
    }
  }
  return null;
}

/** The source of a student's answer cell once an option is chosen. */
export function studentSource(options: string[], chosen: number): string {
  const lines = [HEADER];
  options.forEach((option, i) => lines.push(`#   ${LETTERS[i]}) ${option}`));
  lines.push(`answer = "${LETTERS[chosen]}"`);
  return lines.join('\n');
}

/**
 * Read a question back from the source of its answer cell, or null if the cell
 * is not an answer cell of a multiple choice question.
 */
export function parseChoice(source: string): IChoice | null {
  const options = parseOptions(source);
  const correct = /### BEGIN SOLUTION\s*\n\s*answer = "([A-J])"\s*\n\s*### END SOLUTION/.exec(source);
  if (options === null || !correct) {
    return null;
  }
  const index = LETTERS.indexOf(correct[1]);
  return index < options.length ? { options, correct: index } : null;
}

/** Is this the tests cell of a multiple choice question? */
export function isChoiceTests(source: string): boolean {
  return /^assert answer in \(.*\)/.test(source) && /### BEGIN HIDDEN TESTS\s*\n\s*assert answer == "[A-J]"/.test(source);
}

/**
 * The index of the tests cell of the multiple choice question whose answer
 * cell is at `index`: the cell right after it, if it is one, or null.
 */
export function findChoiceTests(
  cells: { cellType: string; source: string }[],
  index: number
): number | null {
  const next = cells[index + 1];
  return next && next.cellType === 'code' && isChoiceTests(next.source) ? index + 1 : null;
}
