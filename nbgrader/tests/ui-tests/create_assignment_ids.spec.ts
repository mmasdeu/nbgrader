import { expect, test } from '@playwright/test';

import { randomCellId, renewDuplicateIds } from '../../../src/create_assignment/ids';

// These test the id logic only; they don't need a browser.

let counter = 0;
const gen = () => `new-${++counter}`;

test.describe('create assignment ids', () => {
  test.beforeEach(() => {
    counter = 0;
  });

  test('random ids look like cell-<16 hex digits>', () => {
    expect(randomCellId()).toMatch(/^cell-[0-9a-f]{16}$/);
    expect(randomCellId()).not.toEqual(randomCellId());
  });

  test('a copy of a graded cell gets a new id', () => {
    expect(renewDuplicateIds(['a', 'b', null], ['a'], gen)).toEqual(['new-1']);
  });

  test('a cell with an unused id keeps it (cut and paste, undo)', () => {
    expect(renewDuplicateIds(['b'], ['a'], gen)).toEqual([null]);
  });

  test('cells without an id are left alone', () => {
    expect(renewDuplicateIds(['a'], [null, null], gen)).toEqual([null, null]);
  });

  test('several cells pasted at once', () => {
    expect(renewDuplicateIds(['a', 'b'], ['a', 'c', 'b'], gen)).toEqual(['new-1', null, 'new-2']);
  });

  test('duplicates within one paste: the first keeps the id', () => {
    expect(renewDuplicateIds([], ['a', 'a', 'a'], gen)).toEqual([null, 'new-1', 'new-2']);
  });

  test('a generated id never collides with an existing one', () => {
    expect(renewDuplicateIds(['a', 'new-1'], ['a'], gen)).toEqual(['new-2']);
  });
});
