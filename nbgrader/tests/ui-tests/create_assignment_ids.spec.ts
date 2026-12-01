import { expect, test } from '@playwright/test';

import {
  IIdCell,
  randomCellId,
  renewDuplicateIds,
  slugify,
  suggestId
} from '../../../src/create_assignment/ids';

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

const md = (source: string, gradeId: string | null = null): IIdCell => ({ cellType: 'markdown', source, gradeId });
const code = (gradeId: string | null = null, source = 'x'): IIdCell => ({ cellType: 'code', source, gradeId });

test.describe('readable ids', () => {
  test('slugify', () => {
    expect(slugify('Part A: Loops!')).toBe('part-a-loops');
    expect(slugify('  Exercici 1 — càlcul  ')).toBe('exercici-1-calcul');
    expect(slugify('!!!')).toBe('');
    expect(slugify('a very long heading that goes on and on forever').length).toBeLessThanOrEqual(24);
    expect(slugify('a very long heading that goes on and on forever')).not.toMatch(/-$/);
  });

  test('uses the nearest heading above the cell and the type', () => {
    const cells = [md('# Intro'), md('## Loops\n\ntext'), code()];
    expect(suggestId(cells, 2, 'solution')).toBe('loops-answer');
    expect(suggestId(cells, 2, 'tests')).toBe('loops-tests');
    expect(suggestId(cells, 2, 'task')).toBe('loops-task');
    expect(suggestId(cells, 2, 'manual')).toBe('loops-answer');
  });

  test('the last heading of the nearest markdown cell wins', () => {
    expect(suggestId([md('# A\ntext\n## B'), code()], 1, 'tests')).toBe('b-tests');
  });

  test('headings below the cell, and in code cells, are ignored', () => {
    const cells = [code(null, '# not a heading'), code(), md('# Later')];
    expect(suggestId(cells, 1, 'tests')).toBe('q1-tests');
  });

  test('without a heading it falls back to q<n>', () => {
    const cells = [code('a'), code('b'), code()];
    expect(suggestId(cells, 2, 'tests')).toBe('q3-tests');
    expect(suggestId([code()], 0, 'solution')).toBe('q1-answer');
  });

  test('a number is added when the id is taken', () => {
    const cells = [md('# Loops'), code('loops-tests'), code('loops-tests-2'), code()];
    expect(suggestId(cells, 3, 'tests')).toBe('loops-tests-3');
    expect(suggestId([md('# Loops'), code()], 1, 'tests', ['loops-tests'])).toBe('loops-tests-2');
  });

  test('the cell itself does not count as taking its own id', () => {
    const cells = [md('# Loops'), code('loops-tests')];
    expect(suggestId(cells, 1, 'tests')).toBe('loops-tests');
  });

  test('unknown types get no suffix', () => {
    expect(suggestId([md('# Loops'), code()], 1, '')).toBe('loops');
  });

  test('a copied cell gets a readable id', () => {
    // the pasted copy (index 2) has the id of the original
    const cells = [md('# Loops'), code('loops-tests'), code('loops-tests')];
    const fresh = renewDuplicateIds(['loops-tests'], ['loops-tests'], (_, taken) =>
      suggestId(cells, 2, 'tests', taken)
    );
    expect(fresh).toEqual(['loops-tests-2']);
  });
});
