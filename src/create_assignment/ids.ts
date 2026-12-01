/**
 * Helpers for the nbgrader cell ids (`grade_id`) of the Create Assignment tool.
 */

/**
 * A new random cell id, like `cell-0123456789abcdef`.
 */
export function randomCellId(): string {
  const chars = 'abcdef0123456789';
  let result = 'cell-';
  for (let i = 0; i < 16; i++) {
    result += chars[Math.floor(Math.random() * chars.length)];
  }
  return result;
}

/**
 * Decide which of the newly added cells need a new id.
 *
 * Copying and pasting a cell copies its nbgrader id, and ids must be unique in
 * a notebook (`nbgrader generate_assignment` rejects the notebook otherwise).
 *
 * @param existing The ids of the cells that were already in the notebook (null
 * for cells without an nbgrader id).
 * @param added The ids of the newly added cells, in notebook order (several
 * cells can be added at once, e.g. by a paste).
 * @param generate Creates a new id for the added cell at the given position, given
 * the ids that are already taken.
 * @returns For each added cell, its new id, or null if it keeps its id.
 */
export function renewDuplicateIds(
  existing: Iterable<string | null>,
  added: (string | null)[],
  generate: (position: number, taken: Set<string>) => string = () => randomCellId()
): (string | null)[] {
  const taken = new Set<string>();
  for (const id of existing) {
    if (id) {
      taken.add(id);
    }
  }
  return added.map((id, position) => {
    if (!id) {
      return null;
    }
    if (!taken.has(id)) {
      taken.add(id);
      return null;
    }
    let fresh = generate(position, taken);
    while (taken.has(fresh)) {
      fresh = generate(position, taken);
    }
    taken.add(fresh);
    return fresh;
  });
}

/**
 * What `suggestId` needs to know about a cell.
 */
export interface IIdCell {
  cellType: string;
  source: string;
  /** The nbgrader id of the cell, if it has one. */
  gradeId: string | null;
}

const TYPE_SUFFIXES: { [type: string]: string } = {
  manual: 'answer',
  solution: 'answer',
  tests: 'tests',
  task: 'task',
  readonly: 'text'
};

const MAX_SLUG_LENGTH = 24;

/**
 * The text of the last markdown heading of a cell, if it has one.
 */
function headingOf(cell: IIdCell): string | null {
  if (cell.cellType !== 'markdown') {
    return null;
  }
  let heading: string | null = null;
  for (const line of cell.source.split('\n')) {
    const match = /^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$/.exec(line);
    if (match) {
      heading = match[1];
    }
  }
  return heading;
}

/**
 * Turn a heading into a short id fragment: `Part A: Loops!` gives `part-a-loops`.
 */
export function slugify(text: string): string {
  const slug = text
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return slug.slice(0, MAX_SLUG_LENGTH).replace(/-+$/, '');
}

/**
 * A readable id for a cell that is given an nbgrader type, e.g. `loops-tests`.
 *
 * It uses the nearest markdown heading above the cell (or `q<n>`, with n the
 * position among the cells that already have an id, if there is none), plus a
 * suffix for the type of cell, and a number if the id is taken.
 *
 * @param cells All the cells of the notebook.
 * @param index The index of the cell that needs an id.
 * @param type The nbgrader cell type of the cell (`solution`, `tests`, ...).
 * @param taken More ids that must not be used.
 */
export function suggestId(
  cells: IIdCell[],
  index: number,
  type: string,
  taken: Iterable<string> = []
): string {
  const used = new Set<string>(taken);
  cells.forEach((cell, i) => {
    if (i !== index && cell.gradeId) {
      used.add(cell.gradeId);
    }
  });

  let base = '';
  for (let i = index - 1; i >= 0 && base === ''; i--) {
    const heading = headingOf(cells[i]);
    if (heading !== null) {
      base = slugify(heading);
    }
  }
  if (base === '') {
    const before = cells.slice(0, index).filter(cell => cell.gradeId).length;
    base = `q${before + 1}`;
  }
  const suffix = TYPE_SUFFIXES[type];
  const id = suffix ? `${base}-${suffix}` : base;

  let candidate = id;
  for (let n = 2; used.has(candidate); n++) {
    candidate = `${id}-${n}`;
  }
  return candidate;
}
