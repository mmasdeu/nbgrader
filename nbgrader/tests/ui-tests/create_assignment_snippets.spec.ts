import { expect, test } from '@playwright/test';

import {
  commentPrefix,
  questionTemplate,
  wrapHiddenTests,
  wrapRegion,
  wrapSolution
} from '../../../src/create_assignment/snippets';
import { lintNotebook } from '../../../src/create_assignment/lint';

// These test the text that the commands insert; they don't need a browser.

test.describe('snippets', () => {
  test('comment prefix by language', () => {
    expect(commentPrefix('python')).toBe('###');
    expect(commentPrefix('R')).toBe('###');
    expect(commentPrefix(undefined)).toBe('###');
    expect(commentPrefix('JavaScript')).toBe('//');
    expect(commentPrefix('octave')).toBe('%');
  });

  test('wrap the whole cell', () => {
    expect(wrapSolution('x = 1\ny = 2', null, null)).toBe(
      '### BEGIN SOLUTION\nx = 1\ny = 2\n### END SOLUTION'
    );
  });

  test('wrap some lines, indented like the first one', () => {
    const source = 'def f(x):\n    a = 1\n    return a\nprint(f(1))';
    expect(wrapSolution(source, 1, 2)).toBe(
      'def f(x):\n    ### BEGIN SOLUTION\n    a = 1\n    return a\n    ### END SOLUTION\nprint(f(1))'
    );
  });

  test('line numbers are clamped to the cell', () => {
    expect(wrapRegion('a\nb', 5, 9, 'B', 'E', '#')).toBe('a\n# B\nb\n# E');
    expect(wrapRegion('a\nb', 1, 0, 'B', 'E', '#')).toBe('a\n# B\nb\n# E');
  });

  test('hidden tests, with other comment markers', () => {
    expect(wrapHiddenTests('assert x', null, null, 'javascript')).toBe(
      '// BEGIN HIDDEN TESTS\nassert x\n// END HIDDEN TESTS'
    );
  });

  test('the templates pass the cell checks', () => {
    for (const kind of ['autograded', 'written', 'task'] as const) {
      const cells = questionTemplate(kind, 3, 'python').map((t, i) => ({
        cellType: t.cellType,
        source: t.source,
        nbgrader: t.nbgraderType
          ? {
              grade_id: `q3-${i}`,
              grade: t.nbgraderType === 'tests' || t.nbgraderType === 'manual',
              solution: t.nbgraderType === 'solution' || t.nbgraderType === 'manual',
              task: t.nbgraderType === 'task',
              points: t.points
            }
          : null
      }));
      expect(lintNotebook(cells), kind).toEqual([]);
    }
  });

  test('the autograded template has a prompt, an answer and tests', () => {
    const cells = questionTemplate('autograded', 2, 'python');
    expect(cells.map(c => c.nbgraderType)).toEqual([undefined, 'solution', 'tests']);
    expect(cells[0].source).toContain('Question 2');
    expect(cells[1].source).toContain('BEGIN SOLUTION');
  });
});
