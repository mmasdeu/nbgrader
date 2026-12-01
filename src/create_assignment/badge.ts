import { CellType, NbgraderMetadata } from './create_assignment_model';
import * as nbformat from '@jupyterlab/nbformat';

export const TYPE_LABELS: { [type: string]: string } = {
  manual: 'Manually graded answer',
  task: 'Manually graded task',
  solution: 'Autograded answer',
  tests: 'Autograded tests',
  readonly: 'Read-only'
};

/**
 * What a cell's badge shows.
 */
export interface IBadge {
  /** The nbgrader cell type, used to colour the badge. */
  type: CellType;
  /** The text of the badge. */
  text: string;
}

/**
 * Describe the nbgrader settings of a cell for its badge, or return null if
 * the cell has none (it then gets no badge).
 */
export function describeBadge(
  data: NbgraderMetadata | null,
  cellType: nbformat.CellType
): IBadge | null {
  if (data === null) {
    return null;
  }
  const type = data.getType(cellType);
  if (type === '') {
    return null;
  }
  const parts = [TYPE_LABELS[type]];
  if (data.isGradable()) {
    const points = data.getPoints();
    parts.push(`${points} ${points === 1 ? 'pt' : 'pts'}`);
  }
  const id = data.getGradeId();
  if (id) {
    parts.push(id);
  }
  let text = parts.join(' · ');
  if (data.isLocked()) {
    text += ' 🔒';
  }
  return { type, text };
}
