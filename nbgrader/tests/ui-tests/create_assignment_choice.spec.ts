import { expect, test } from '@playwright/test';

import {
  choiceAnswerSource,
  choiceCellSource,
  choiceSupported,
  choiceTestSource,
  cleanOptions,
  defaultPenalty,
  parseChoice,
  parseOptions,
  parseQuestion,
  parseTests,
  readAnswer,
  studentSource
} from '../../../src/create_assignment/choice';
import { lintNotebook } from '../../../src/create_assignment/lint';
import { splitQuestion } from '../../../src/create_assignment/question';
import { questionTemplate } from '../../../src/create_assignment/snippets';

// The text of multiple choice questions; no browser needed.

test.describe('multiple choice questions', () => {
  const options = ['Paris', 'Rome', 'Madrid'];

  test('the answer cell reads back', () => {
    const source = choiceAnswerSource(options, 1);
    expect(parseChoice(source)).toEqual({ question: '', options, correct: 1 });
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
    expect(parseTests('assert True')).toBeNull();
    expect(parseTests(choiceTestSource(3, 0))).not.toBeNull();
  });

  test('the cell of the instructor holds the answer and the tests, split by one line', () => {
    const source = choiceCellSource(options, 1, 'Which?');
    const parts = splitQuestion(source)!;
    expect(parts.answer).toBe(choiceAnswerSource(options, 1, 'Which?'));
    expect(parts.tests).toBe(choiceTestSource(3, 1));
    expect(source).toContain('\n### AUTOGRADER TESTS\n');
    expect(parseChoice(source)).toEqual({ question: 'Which?', options, correct: 1 });
    expect(parseTests(source)).toEqual({ count: 3, correct: 1, penalty: 0.5 });
    expect(readAnswer(source)).toBeNull();
  });

  test('options are cleaned', () => {
    expect(cleanOptions('  a  b \n\n c\n')).toEqual(['a b', 'c']);
    expect(cleanOptions(Array(15).fill('x'))).toHaveLength(10);
  });

  test('the template is a single valid cell', () => {
    const cells = questionTemplate('choice', 1);
    expect(cells.map(c => c.nbgraderType)).toEqual(['question']);
    expect(parseChoice(cells[0].source)).not.toBeNull();
    expect(parseTests(cells[0].source)).not.toBeNull();
    const lint = lintNotebook([
      {
        cellType: 'code',
        source: cells[0].source,
        nbgrader: { schema_version: 3, grade_id: 'q1', grade: true, solution: true, locked: false, points: cells[0].points }
      } as any
    ]);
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

  test('the question is Markdown in the comments of the answer cell', () => {
    const question = '## Capitals\n\nWhich is the capital of **Spain**?\n\n  A) not an option, this is the question';
    const source = choiceAnswerSource(options, 2, question);
    expect(parseQuestion(source)).toEqual({ question, options });
    expect(parseChoice(source)).toEqual({ question, options, correct: 2 });
    // the student's cell keeps the question
    const answered = studentSource(options, 0, question);
    expect(parseQuestion(answered)).toEqual({ question, options });
    expect(readAnswer(answered)).toBe(0);
    // no question
    expect(parseQuestion(choiceAnswerSource(options, 0))).toEqual({ question: '', options });
    // blank lines of the question survive
    expect(parseQuestion(choiceAnswerSource(options, 0, 'a\n\nb'))!.question).toBe('a\n\nb');
  });

  test('a wrong answer costs 1/(n-1) of the points by default', () => {
    expect(defaultPenalty(2)).toBe(1);
    expect(defaultPenalty(4)).toBeCloseTo(1 / 3);
    const tests = choiceTestSource(4, 2);
    expect(tests).toContain('"fraction": -0.3333333333333333');
    expect(tests).toContain('if answer != "C":');
    expect(parseTests(tests)).toEqual({ count: 4, correct: 2, penalty: 1 / 3 });
    // the penalty is only in the hidden tests
    const visible = tests.slice(0, tests.indexOf('### BEGIN HIDDEN TESTS'));
    expect(visible).not.toContain('fraction');
    expect(visible).not.toContain('"C":');
  });

  test('another penalty, or none', () => {
    expect(parseTests(choiceTestSource(3, 0, 0.25))).toEqual({ count: 3, correct: 0, penalty: 0.25 });
    const none = choiceTestSource(3, 1, 0);
    expect(none).toContain('assert answer == "B"');
    expect(none).not.toContain('fraction');
    expect(parseTests(none)).toEqual({ count: 3, correct: 1, penalty: 0 });
    expect(parseTests('assert True')).toBeNull();
  });

  test('questions can be written in Python and in Sage', () => {
    for (const language of ['python', 'Python', 'python3', 'sage', 'Sage', undefined, null, '']) {
      expect(choiceSupported(language), String(language)).toBe(true);
    }
    for (const language of ['julia', 'R', 'octave', 'javascript']) {
      expect(choiceSupported(language), language).toBe(false);
    }
  });

  test('the cell with the question of a multiple choice question needs a free ID', () => {
    const data = { schema_version: 3, grade_id: 'mc', grade: true, solution: true, locked: false, points: 1 };
    const source = choiceCellSource(options, 1, 'Which?');
    const taken = { cellType: 'markdown', source: 'x', nbgrader: { schema_version: 3, grade_id: 'mc-question', locked: true } };
    const errors = (cells: any[]) =>
      lintNotebook(cells)
        .filter(issue => issue.severity === 'error')
        .map(issue => issue.message);
    expect(errors([{ cellType: 'code', source, nbgrader: data }])).toEqual([]);
    expect(errors([{ cellType: 'code', source, nbgrader: data }, taken]).join(' ')).toContain('"mc-question"');
    // without a question there is no such cell, so the ID is not needed
    const bare = choiceCellSource(options, 1, '');
    expect(errors([{ cellType: 'code', source: bare, nbgrader: data }, taken])).toEqual([]);
  });
});
