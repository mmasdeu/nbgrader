import { expect, test } from '@playwright/test';

import { describeBadge, describePoints, describePopup, pointsBreakdown, TYPE_HELP, TYPE_LABELS } from '../../../src/create_assignment/badge';
import { NbgraderMetadata } from '../../../src/create_assignment/create_assignment_model';

// These test the text of the badges only; they don't need a browser.

const meta = (data: object) => new NbgraderMetadata(data as any);

test.describe('cell badges', () => {
  test('cells without nbgrader settings have no badge', () => {
    expect(describeBadge(null, 'code')).toBeNull();
    expect(describeBadge(meta({ grade: false, solution: false, locked: false }), 'code')).toBeNull();
  });

  test('autograded tests', () => {
    const badge = describeBadge(meta({ grade: true, grade_id: 'q1-tests', points: 2, locked: true }), 'code');
    expect(badge).toEqual({ type: 'tests', text: 'Autograded tests · 2 pts · q1-tests 🔒' });
  });

  test('autograded answer: not worth points and not locked', () => {
    const badge = describeBadge(meta({ solution: true, grade: false, grade_id: 'q1' }), 'code');
    expect(badge).toEqual({ type: 'solution', text: 'Autograded answer · q1' });
  });

  test('manually graded answer, one point', () => {
    const badge = describeBadge(meta({ solution: true, grade: true, grade_id: 'essay', points: 1 }), 'markdown');
    expect(badge).toEqual({ type: 'manual', text: 'Manually graded answer · 1 pt · essay' });
  });

  test('read-only cell', () => {
    const badge = describeBadge(meta({ locked: true, grade_id: 'intro' }), 'markdown');
    expect(badge).toEqual({ type: 'readonly', text: 'Read-only · intro 🔒' });
  });

  test('every cell type has a label and an explanation', () => {
    for (const type of ['manual', 'task', 'solution', 'tests', 'readonly']) {
      expect(TYPE_LABELS[type]).toBeTruthy();
      expect(TYPE_HELP[type].length).toBeGreaterThan(20);
    }
    expect(TYPE_HELP['']).toBeTruthy();
  });

  test('points by kind of cell', () => {
    const cell = (data: object | null, cellType: 'code' | 'markdown' = 'code') => ({
      data: data === null ? null : meta(data),
      cellType
    });
    const points = pointsBreakdown([
      cell(null),
      cell({ solution: true, grade: false, grade_id: 'a' }),
      cell({ grade: true, grade_id: 't1', points: 2, locked: true }),
      cell({ grade: true, grade_id: 't2', points: 1.5, locked: true }),
      cell({ solution: true, grade: true, grade_id: 'm', points: 3 }, 'markdown'),
      cell({ task: true, grade_id: 'k', points: 4 }, 'markdown'),
      cell({ locked: true, grade_id: 'r' }, 'markdown')
    ]);
    expect(points).toEqual({ autograded: 3.5, manual: 3, tasks: 4, total: 10.5 });
    expect(describePoints(points)).toBe('Autograded 3.5 · Manual 3 · Tasks 4');
  });
});

test.describe('badge popups', () => {
  test('cells without nbgrader settings get a popup that can make them nbgrader cells', () => {
    for (const data of [null, meta({ grade: false, solution: false, locked: false })]) {
      const popup = describePopup(data, 'code', ['a problem']);
      expect(popup.type).toBe('');
      expect(popup.title).toBe('Not graded');
      expect(popup.help).toBe(TYPE_HELP['']);
      expect(popup.rows).toEqual([{ label: 'Type', value: 'Not graded' }]);
      expect(popup.issues).toEqual(['a problem']);
    }
  });

  test('autograded tests', () => {
    const popup = describePopup(meta({ grade: true, grade_id: 'q1-tests', points: 2, locked: true }), 'code', [
      'Points must be positive'
    ]);
    expect(popup).toEqual({
      type: 'tests',
      title: TYPE_LABELS.tests,
      help: TYPE_HELP.tests,
      rows: [
        { label: 'Type', value: TYPE_LABELS.tests },
        { label: 'ID', value: 'q1-tests' },
        { label: 'Points', value: '2' },
        { label: 'Students', value: 'cannot edit this cell 🔒' }
      ],
      issues: ['Points must be positive']
    });
  });

  test('an answer is not worth points and has no id yet', () => {
    const popup = describePopup(meta({ solution: true, grade: false, locked: false }), 'code');
    expect(popup!.rows.map(row => row.label)).toEqual(['Type', 'ID', 'Students']);
    expect(popup!.rows[1].value).toBe('(none)');
    expect(popup!.rows[2].value).toBe('can edit this cell');
    expect(popup!.issues).toEqual([]);
  });
});
