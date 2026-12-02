import { expect, test } from '@playwright/test';

import { describeBadge, describePopup, pointsBreakdown, questionKind } from '../../../src/create_assignment/badge';
import { NbgraderMetadata } from '../../../src/create_assignment/create_assignment_model';
import { applyEdit } from '../../../src/create_assignment/edit';
import { lintNotebook } from '../../../src/create_assignment/lint';
import { hasTests, joinQuestion, splitQuestion } from '../../../src/create_assignment/question';

// Questions in a single cell (the answer and its tests); no browser needed.

const SOURCE = [
  'def double(x):',
  '    ### BEGIN SOLUTION',
  '    return 2 * x',
  '    ### END SOLUTION',
  '',
  '### AUTOGRADER TESTS',
  'assert double(2) == 4',
  '### BEGIN HIDDEN TESTS',
  'assert double(-1) == -2',
  '### END HIDDEN TESTS'
].join('\n');
const meta = (data: object) => new NbgraderMetadata(data as any);
const both = { schema_version: 3, grade_id: 'q1', grade: true, solution: true, locked: false, points: 3 };

test.describe('questions in a single cell', () => {
  test('the cell splits into the answer and the tests', () => {
    const parts = splitQuestion(SOURCE)!;
    expect(parts.answer).toBe('def double(x):\n    ### BEGIN SOLUTION\n    return 2 * x\n    ### END SOLUTION');
    expect(parts.tests).toBe('assert double(2) == 4\n### BEGIN HIDDEN TESTS\nassert double(-1) == -2\n### END HIDDEN TESTS');
    expect(hasTests(SOURCE)).toBe(true);
    expect(splitQuestion('x = 1')).toBeNull();
    expect(joinQuestion(parts.answer, parts.tests)).toBe(SOURCE);
  });

  test('the delimiter is a comment of the language', () => {
    expect(joinQuestion('a', 'b', 'javascript')).toBe('a\n\n// AUTOGRADER TESTS\nb');
    expect(joinQuestion('a', 'b', 'octave')).toBe('a\n\n% AUTOGRADER TESTS\nb');
    expect(joinQuestion('a', 'b', 'sage')).toBe('a\n\n### AUTOGRADER TESTS\nb');
  });

  test('a solution and grade code cell with the delimiter is a question', () => {
    expect(questionKind('manual', 'code', SOURCE)).toBe('question');
    // otherwise it is an ordinary manually graded answer
    expect(questionKind('manual', 'code', 'x = 1')).toBeNull();
    expect(questionKind('manual', 'markdown', SOURCE)).toBeNull();
    expect(questionKind('tests', 'code', SOURCE)).toBeNull();
    const badge = describeBadge(meta(both), 'code', SOURCE);
    expect(badge).toEqual({ type: 'question', text: 'Autograded question · q1' });
    expect(describeBadge(meta(both), 'code', 'x = 1')!.type).toBe('manual');
    expect(describePopup(meta(both), 'code', [], SOURCE).type).toBe('question');
  });

  test('its points count as autograded', () => {
    const cells = [{ data: meta(both), cellType: 'code' as const, source: SOURCE }];
    expect(pointsBreakdown(cells)).toEqual({ autograded: 3, manual: 0, tasks: 0, total: 3 });
    expect(pointsBreakdown([{ data: meta(both), cellType: 'code' as const, source: 'x = 1' }]).manual).toBe(3);
  });

  test('the popup makes a question', () => {
    const result = applyEdit(null, 'code', { type: 'question', id: 'q1', points: '' }, () => 'q1');
    expect(result.data!.data).toMatchObject({ solution: true, grade: true, locked: false, points: 1, grade_id: 'q1' });
  });

  test('the checks of a question cell', () => {
    const errors = (source: string, extra: object[] = []) =>
      lintNotebook([{ cellType: 'code', source, nbgrader: both } as any, ...(extra as any)])
        .filter(issue => issue.severity === 'error')
        .map(issue => issue.message);
    expect(errors(SOURCE)).toEqual([]);
    expect(errors('x = 1\n### AUTOGRADER TESTS\n')[0]).toContain('no tests after');
    expect(errors(joinQuestion('x = 1', 'assert x'))[0]).toContain('BEGIN SOLUTION');
    // the tests get the ID "q1-tests": it must be free
    const other = { cellType: 'code', source: 'assert True', nbgrader: { ...both, grade_id: 'q1-tests', solution: false } };
    expect(errors(SOURCE, [other]).join(' ')).toContain('"q1-tests"');
  });
});
