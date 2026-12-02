import { expect, test } from '@playwright/test';

import {
  choiceAnswerSource,
  choiceTestSource,
  cleanOptions,
  findChoiceTests,
  isChoiceTests,
  parseChoice,
  parseOptions,
  readAnswer,
  studentSource
} from '../../../src/create_assignment/choice';
import { lintNotebook } from '../../../src/create_assignment/lint';
import { questionTemplate } from '../../../src/create_assignment/snippets';

// The text of multiple choice questions; no browser needed.

test.describe('multiple choice questions', () => {
  const options = ['Paris', 'Rome', 'Madrid'];

  test('the answer cell reads back', () => {
    const source = choiceAnswerSource(options, 1);
    expect(parseChoice(source)).toEqual({ options, correct: 1 });
    expect(source).toContain('#   B) Rome');
    expect(source).toContain('answer = None');
  });

  test('the correct answer is only in the solution region and the hidden tests', () => {
    const answer = choiceAnswerSource(options, 2);
    const region = answer.slice(answer.indexOf('### BEGIN SOLUTION'));
    expect(region).toContain('answer = "C"');
    expect(answer.slice(0, answer.indexOf('### BEGIN SOLUTION'))).not.toContain('"C"');
    const tests = choiceTestSource(3, 2);
    const visible = tests.slice(0, tests.indexOf('### BEGIN HIDDEN TESTS'));
    expect(visible).toContain('answer in ("A", "B", "C")');
    expect(visible).not.toContain('== "C"');
  });

  test('other cells are not questions', () => {
    expect(parseChoice('answer = None')).toBeNull();
    expect(parseChoice(choiceAnswerSource(options, 0).replace('answer = "A"', 'answer = "Z"'))).toBeNull();
    expect(isChoiceTests('assert True')).toBe(false);
    expect(isChoiceTests(choiceTestSource(3, 0))).toBe(true);
  });

  test('the tests cell is the cell after the answer cell', () => {
    const cells = [
      { cellType: 'code', source: choiceAnswerSource(options, 0) },
      { cellType: 'code', source: choiceTestSource(3, 0) },
      { cellType: 'code', source: 'print(1)' }
    ];
    expect(findChoiceTests(cells, 0)).toBe(1);
    expect(findChoiceTests(cells, 1)).toBeNull();
    expect(findChoiceTests(cells, 2)).toBeNull();
  });

  test('options are cleaned', () => {
    expect(cleanOptions('  a  b \n\n c\n')).toEqual(['a b', 'c']);
    expect(cleanOptions(Array(15).fill('x'))).toHaveLength(10);
  });

  test('the template is a valid autograded question', () => {
    const cells = questionTemplate('choice', 1);
    expect(cells.map(c => c.nbgraderType)).toEqual([undefined, 'solution', 'tests']);
    expect(parseChoice(cells[1].source)).not.toBeNull();
    expect(isChoiceTests(cells[2].source)).toBe(true);
    const lint = lintNotebook(
      cells.map((c, i) => ({
        cellType: c.cellType,
        source: c.source,
        nbgrader: c.nbgraderType
          ? {
              schema_version: 3,
              grade_id: `q${i}`,
              grade: c.nbgraderType === 'tests',
              solution: c.nbgraderType === 'solution',
              locked: c.nbgraderType === 'tests',
              points: c.points
            }
          : null
      })) as any
    );
    expect(lint.filter(issue => issue.severity === 'error')).toEqual([]);
  });

  test('the options and the answer are read from the student\'s cell too', () => {
    // what nbgrader gives the student: the solution region is replaced by a stub
    const stub = choiceAnswerSource(options, 1).split('### BEGIN SOLUTION')[0] + '# YOUR CODE HERE\nraise NotImplementedError()';
    expect(parseOptions(stub)).toEqual(options);
    expect(parseChoice(stub)).toBeNull(); // no solution region: not the instructor's cell
    expect(readAnswer(stub)).toBeNull();

    const answered = studentSource(options, 2);
    expect(parseOptions(answered)).toEqual(options);
    expect(readAnswer(answered)).toBe(2);
    expect(answered).toContain('answer = "C"');
    expect(answered).not.toContain('BEGIN SOLUTION');
  });

  test('the instructor\'s cell has no student answer', () => {
    expect(readAnswer(choiceAnswerSource(options, 1))).toBeNull();
    expect(readAnswer('answer = "A"')).toBeNull();
  });
});
