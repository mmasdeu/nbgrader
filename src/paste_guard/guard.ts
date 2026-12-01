/**
 * The nbgrader metadata of a cell, reduced to what the paste guard needs.
 */
export interface IGuardCell {
  /** The nbgrader `grade_id`, if the cell has nbgrader metadata. */
  gradeId: string | null;
  /** Whether the nbgrader metadata has a checksum (added by generate_assignment). */
  hasChecksum: boolean;
}

/**
 * Whether the notebook is a released (student) notebook: only
 * `nbgrader generate_assignment` adds checksums, so the instructor's source
 * notebooks (the ones that are being created) never have them.
 */
export function isReleasedNotebook(cells: IGuardCell[]): boolean {
  return cells.some(cell => cell.hasChecksum);
}

/**
 * Find the newly added cells that are copies of another cell, i.e. that have
 * a `grade_id` which another cell of the notebook already has.
 *
 * @param cells All the cells of the notebook, after the change.
 * @param added Indices (in `cells`) of the cells that were just added.
 * @returns The indices of the added cells that must be turned into ordinary cells.
 */
export function findPastedCopies(cells: IGuardCell[], added: number[]): number[] {
  if (!isReleasedNotebook(cells)) {
    return [];
  }
  const addedSet = new Set(added);
  // ids of cells that were already there
  const existing = new Set<string>();
  cells.forEach((cell, index) => {
    if (!addedSet.has(index) && cell.gradeId !== null) {
      existing.add(cell.gradeId);
    }
  });

  const copies: number[] = [];
  for (const index of [...added].sort((a, b) => a - b)) {
    const id = cells[index]?.gradeId;
    if (id === null || id === undefined) {
      continue;
    }
    if (existing.has(id)) {
      copies.push(index);
    } else {
      // the first of several newly added cells with this id is the "original"
      existing.add(id);
    }
  }
  return copies;
}
