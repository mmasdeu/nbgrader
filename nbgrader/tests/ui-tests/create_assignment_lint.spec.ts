import { expect, test } from '@playwright/test';

import { ILintCell, lintNotebook } from '../../../src/create_assignment/lint';

// These test the checks only; they don't need a browser.

const plain = (source = 'x = 1'): ILintCell => ({ cellType: 'code', source, nbgrader: null });
const answer = (id: string, source = '# YOUR CODE HERE'): ILintCell => ({
  cellType: 'code',
  source,
  nbgrader: { grade_id: id, solution: true, grade: false }
});
const tests = (id: string, points: number | null = 1, source = 'assert True'): ILintCell => ({
  cellType: 'code',
  source,
  nbgrader: { grade_id: id, solution: false, grade: true, points }
});
const manual = (id: string, points = 2, source = 'text'): ILintCell => ({
  cellType: 'markdown',
  source,
  nbgrader: { grade_id: id, solution: true, grade: true, points }
});
const messages = (cells: ILintCell[]) => lintNotebook(cells).map(i => `${i.index}:${i.severity}:${i.message}`);

test.describe('lintNotebook', () => {
  test('a correct notebook has no issues', () => {
    expect(lintNotebook([plain(), answer('a'), tests('t'), manual('m')])).toEqual([]);
  });

  test('invalid ids', () => {
    const issues = lintNotebook([tests('bad id!')]);
    expect(issues).toHaveLength(1);
    expect(issues[0].severity).toBe('error');
    expect(issues[0].message).toContain('invalid');
  });

  test('a graded cell without an id', () => {
    const cell = tests('x');
    cell.nbgrader!.grade_id = '';
    expect(lintNotebook([cell])[0].message).toContain('no nbgrader ID');
  });

  test('duplicate ids are reported on every cell involved', () => {
    const issues = lintNotebook([tests('a'), plain(), tests('a'), tests('a')]);
    expect(issues.map(i => i.index)).toEqual([0, 2, 3]);
    expect(issues[0].message).toContain('also used by cell 3, 4');
  });

  test('solution markers', () => {
    expect(lintNotebook([answer('a', '### BEGIN SOLUTION\nx\n### END SOLUTION'), tests('t')])).toEqual([]);
    expect(messages([answer('a', '### BEGIN SOLUTION\nx'), tests('t')])[0]).toContain('Missing "END SOLUTION"');
    expect(messages([answer('a', 'x\n### END SOLUTION'), tests('t')])[0]).toContain('without a matching');
    expect(
      messages([answer('a', '### BEGIN SOLUTION\n### BEGIN SOLUTION\n### END SOLUTION'), tests('t')])[0]
    ).toContain('Nested');
  });

  test('a solution region in a cell that is not a solution cell', () => {
    expect(messages([plain('### BEGIN SOLUTION\nx\n### END SOLUTION')])[0]).toContain('not a solution cell');
  });

  test('hidden tests markers', () => {
    expect(
      lintNotebook([answer('a'), tests('t', 1, 'a\n### BEGIN HIDDEN TESTS\nb\n### END HIDDEN TESTS')])
    ).toEqual([]);
    expect(messages([answer('a'), tests('t', 1, '### BEGIN HIDDEN TESTS\nb')])[0]).toContain(
      'Missing "END HIDDEN TESTS"'
    );
    expect(messages([plain('### BEGIN HIDDEN TESTS\nb\n### END HIDDEN TESTS')])[0]).toContain('not a tests cell');
  });

  test('points', () => {
    expect(messages([answer('a'), tests('t', 0)])).toEqual(['1:warning:This cell is worth 0 points.']);
    expect(messages([answer('a'), tests('t', null)])[0]).toContain('points is missing');
    expect(messages([answer('a'), tests('t', NaN)])[0]).toContain('points is missing');
    expect(messages([answer('a'), tests('t', -1)])[0]).toContain('negative');
    const strPoints = tests('t');
    strPoints.nbgrader!.points = '2';
    expect(lintNotebook([answer('a'), strPoints])).toEqual([]);
  });

  test('an autograded answer without tests after it is only a warning', () => {
    expect(messages([tests('t'), answer('a')])).toEqual([
      '1:warning:This autograded answer has no "Autograded tests" cell after it.'
    ]);
  });

  test('issues are sorted by cell', () => {
    const indices = lintNotebook([answer('a', '### BEGIN SOLUTION'), tests('t', 0), tests('a')]).map(i => i.index);
    expect(indices.length).toBeGreaterThan(2);
    expect(indices).toEqual([...indices].sort((a, b) => a - b));
  });
});
