import { expect, test } from '@playwright/test';

import {
  findPastedCopies,
  IGuardCell,
  isReleasedNotebook
} from '../../../src/paste_guard/guard';

// These are tests of the decision logic only; they don't need a browser.

const released = (id: string): IGuardCell => ({ gradeId: id, hasChecksum: true });
const plain: IGuardCell = { gradeId: null, hasChecksum: false };

test.describe('paste guard', () => {
  test('source notebooks (no checksums) are left alone', () => {
    const cells = [{ gradeId: 'a', hasChecksum: false }, { gradeId: 'a', hasChecksum: false }];
    expect(isReleasedNotebook(cells)).toBe(false);
    expect(findPastedCopies(cells, [1])).toEqual([]);
  });

  test('a pasted copy of a graded cell is detected', () => {
    const cells = [released('a'), plain, released('a')];
    expect(findPastedCopies(cells, [2])).toEqual([2]);
  });

  test('a pasted copy before the original is detected, too', () => {
    const cells = [released('a'), released('b'), released('a')];
    // the added cell is the first one
    expect(findPastedCopies(cells, [0])).toEqual([0]);
  });

  test('a moved cell (cut and paste) is not a copy', () => {
    // the original was removed first, so the id only appears once
    const cells = [released('b'), released('a')];
    expect(findPastedCopies(cells, [1])).toEqual([]);
  });

  test('ordinary cells and unknown ids are ignored', () => {
    const cells = [released('a'), plain, plain];
    expect(findPastedCopies(cells, [1, 2])).toEqual([]);
  });

  test('several cells pasted at once', () => {
    const cells = [released('a'), released('b'), released('a'), released('b'), released('c')];
    expect(findPastedCopies(cells, [2, 3, 4])).toEqual([2, 3]);
  });

  test('duplicates inside one paste: the first stays the original', () => {
    const cells = [plain, released('a'), released('a')];
    // none of the ids existed before, but a is pasted twice
    expect(findPastedCopies(cells, [1, 2])).toEqual([2]);
  });
});
