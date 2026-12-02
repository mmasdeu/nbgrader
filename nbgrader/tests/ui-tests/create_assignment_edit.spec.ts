import { expect, test } from '@playwright/test';

import { NbgraderMetadata } from '../../../src/create_assignment/create_assignment_model';
import { applyEdit } from '../../../src/create_assignment/edit';

// The rules of the form of the badge popups; no browser needed.

const meta = (data: object) => new NbgraderMetadata(data as any);
const suggest = (type: string) => `suggested-${type}`;

test.describe('editing a cell in its badge popup', () => {
  test('changing the type keeps the id and points the user sees', () => {
    const previous = meta({ solution: true, grade: false, grade_id: 'q1' });
    const { data, invalidPoints } = applyEdit(previous, 'code', { type: 'tests', id: 'q1', points: '3' }, suggest);
    expect(invalidPoints).toBe(false);
    expect(data!.data).toMatchObject({ grade: true, solution: false, locked: true, grade_id: 'q1', points: 3 });
  });

  test('an empty id keeps the previous one', () => {
    const previous = meta({ grade: true, grade_id: 'q1-tests', points: 2, locked: true });
    const { data } = applyEdit(previous, 'code', { type: 'tests', id: '  ', points: '2' }, suggest);
    expect(data!.getGradeId()).toBe('q1-tests');
  });

  test('a cell without id gets a suggestion', () => {
    const previous = meta({ solution: true, grade: false });
    const { data } = applyEdit(previous, 'code', { type: 'solution', id: '', points: '' }, suggest);
    expect(data!.getGradeId()).toBe('suggested-solution');
  });

  test('invalid points keep the previous points and are reported', () => {
    const previous = meta({ grade: true, grade_id: 'a', points: 4, locked: true });
    for (const points of ['', '-1', 'abc']) {
      const { data, invalidPoints } = applyEdit(previous, 'code', { type: 'tests', id: 'a', points }, suggest);
      expect(invalidPoints).toBe(true);
      expect(data!.getPoints()).toBe(4);
    }
  });

  test('the user can edit the id', () => {
    const previous = meta({ grade: true, grade_id: 'a', points: 1, locked: true });
    const { data } = applyEdit(previous, 'code', { type: 'tests', id: ' new-id ', points: '1' }, suggest);
    expect(data!.getGradeId()).toBe('new-id');
  });

  test('choosing no type removes the settings', () => {
    const previous = meta({ grade: true, grade_id: 'a', points: 1, locked: true });
    expect(applyEdit(previous, 'code', { type: '', id: 'a', points: '1' }, suggest).data).toBeNull();
  });

  test('manual answer and task are worth points; an answer is not', () => {
    expect(applyEdit(null, 'markdown', { type: 'manual', id: 'e', points: '5' }, suggest).data!.data)
      .toMatchObject({ grade: true, solution: true, locked: false, points: 5 });
    expect(applyEdit(null, 'markdown', { type: 'task', id: 't', points: '2' }, suggest).data!.data)
      .toMatchObject({ task: true, points: 2 });
    expect(applyEdit(null, 'code', { type: 'solution', id: 's', points: '9' }, suggest).data!.data.points)
      .toBeUndefined();
  });

  test('an ordinary cell that gets a type gets an id and one point', () => {
    const { data, invalidPoints } = applyEdit(null, 'code', { type: 'tests', id: '', points: '' }, suggest);
    expect(invalidPoints).toBe(false);
    expect(data!.data).toMatchObject({ grade: true, grade_id: 'suggested-tests', points: 1 });
  });
});
