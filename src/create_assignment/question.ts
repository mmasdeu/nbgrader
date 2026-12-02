/**
 * Questions in a single cell.
 *
 * An autograded question needs two cells for the students: an answer cell, which
 * they edit, and a locked tests cell. The instructor can write both in one cell,
 * a code cell that is both a solution and a grade cell, with the answer first, a
 * line with the delimiter, then the tests:
 *
 *     def double(x):
 *         ### BEGIN SOLUTION
 *         return 2 * x
 *         ### END SOLUTION
 *
 *     ### AUTOGRADER TESTS
 *     assert double(2) == 4
 *     ### BEGIN HIDDEN TESTS
 *     assert double(-1) == -2
 *     ### END HIDDEN TESTS
 *
 * `nbgrader generate_assignment` splits it in two (nbgrader/preprocessors/splitcells.py).
 */

/** The text of the line that separates the answer from the tests (`SplitCells.tests_delimiter`). */
export const TESTS_DELIMITER = 'AUTOGRADER TESTS';

/** The line itself, as the tool writes it. */
export const TESTS_DELIMITER_LINE = `### ${TESTS_DELIMITER}`;

/**
 * Split the source of a question cell into its answer and its tests, or return
 * null if it has no delimiter.
 */
export function splitQuestion(source: string): { answer: string; tests: string } | null {
  const lines = source.split('\n');
  const at = lines.findIndex(line => line.includes(TESTS_DELIMITER));
  if (at < 0) {
    return null;
  }
  return {
    answer: lines.slice(0, at).join('\n').replace(/\n+$/, ''),
    tests: lines.slice(at + 1).join('\n').replace(/^\n+|\n+$/g, '')
  };
}

/** Does the source of a code cell hold an answer and its tests? */
export function hasTests(source: string): boolean {
  return splitQuestion(source) !== null;
}

/** The source of a question cell from an answer and its tests. */
export function joinQuestion(answer: string, tests: string, language?: string | null): string {
  const prefix = language && /^(javascript|typescript|java|scala|kotlin|c|c\+\+|c#|go|rust|swift|php|groovy|node|sas)$/i.test(language)
    ? '//'
    : language && /^(matlab|octave)$/i.test(language)
      ? '%'
      : '###';
  return `${answer.replace(/\n+$/, '')}\n\n${prefix} ${TESTS_DELIMITER}\n${tests}`;
}

/**
 * What to append to a cell that becomes a question cell, if it has no tests yet.
 */
export const DEFAULT_TESTS = '# the tests of the question: students see them, except the hidden ones\nassert True';
