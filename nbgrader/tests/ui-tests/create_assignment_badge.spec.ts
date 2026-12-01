import { expect, test } from '@playwright/test';

import { describeBadge, TYPE_HELP, TYPE_LABELS } from '../../../src/create_assignment/badge';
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
});
