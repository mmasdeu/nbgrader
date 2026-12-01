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
 * @param generate Creates a new id.
 * @returns For each added cell, its new id, or null if it keeps its id.
 */
export function renewDuplicateIds(
  existing: Iterable<string | null>,
  added: (string | null)[],
  generate: () => string = randomCellId
): (string | null)[] {
  const taken = new Set<string>();
  for (const id of existing) {
    if (id) {
      taken.add(id);
    }
  }
  return added.map(id => {
    if (!id) {
      return null;
    }
    if (!taken.has(id)) {
      taken.add(id);
      return null;
    }
    let fresh = generate();
    while (taken.has(fresh)) {
      fresh = generate();
    }
    taken.add(fresh);
    return fresh;
  });
}
