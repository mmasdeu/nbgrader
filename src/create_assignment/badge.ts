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
 * One-line explanations of the cell types, shown under the type selector.
 */
export const TYPE_HELP: { [type: string]: string } = {
  '': 'An ordinary cell: students can edit it, and it is not graded.',
  manual:
    'Written answer, graded by hand: students edit it, and you give it points in the formgrader.',
  task:
    'A task (a multi-part question) with its own points, graded by hand. Students cannot edit the task text.',
  solution:
    'Students write code here. It is not worth points itself: the "Autograded tests" cells after it grade it.',
  tests:
    'Tests that grade the answer above: worth points, students cannot edit them, and they can contain hidden tests.',
  readonly: 'Students can see this cell but changes to it are discarded.'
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

/**
 * The points of a notebook, by kind of cell.
 */
export interface IPointsBreakdown {
  autograded: number;
  manual: number;
  tasks: number;
  total: number;
}

/**
 * Add up the points of the cells of a notebook by kind: autograded tests,
 * manually graded answers and tasks.
 */
export function pointsBreakdown(
  cells: { data: NbgraderMetadata | null; cellType: nbformat.CellType }[]
): IPointsBreakdown {
  const result: IPointsBreakdown = { autograded: 0, manual: 0, tasks: 0, total: 0 };
  for (const { data, cellType } of cells) {
    if (data === null || !data.isGradable()) {
      continue;
    }
    const points = data.getPoints();
    switch (data.getType(cellType)) {
      case 'tests':
        result.autograded += points;
        break;
      case 'manual':
        result.manual += points;
        break;
      case 'task':
        result.tasks += points;
        break;
      default:
        continue;
    }
    result.total += points;
  }
  return result;
}

/**
 * The text that summarises the points of a notebook.
 */
export function describePoints(points: IPointsBreakdown): string {
  return `Autograded ${points.autograded} · Manual ${points.manual} · Tasks ${points.tasks}`;
}

/**
 * What the popup of a badge shows about a cell.
 */
export interface IBadgePopup {
  /** The nbgrader type of the cell ('' for a cell that is not graded). */
  type: CellType;
  title: string;
  /** What this kind of cell means for the students. */
  help: string;
  /** The settings of the cell, as label/value pairs. */
  rows: { label: string; value: string }[];
  /** The problems of the cell (messages of the checks). */
  issues: string[];
}

/**
 * Describe the nbgrader settings of a cell in full, for the popup of its badge.
 * A cell without nbgrader settings gets a description too (type '', help for
 * ordinary cells, no ID or points), so that the popup can make it one.
 */
export function describePopup(
  data: NbgraderMetadata | null,
  cellType: nbformat.CellType,
  issues: string[] = []
): IBadgePopup {
  const type = data === null ? '' : data.getType(cellType);
  if (data === null || type === '') {
    return {
      type: '',
      title: 'Not graded',
      help: TYPE_HELP[''],
      rows: [{ label: 'Type', value: 'Not graded' }],
      issues
    };
  }
  const rows = [{ label: 'Type', value: TYPE_LABELS[type] }];
  rows.push({ label: 'ID', value: data.getGradeId() || '(none)' });
  if (data.isGradable()) {
    const points = data.getPoints();
    rows.push({ label: 'Points', value: `${points}` });
  }
  rows.push({
    label: 'Students',
    value: data.isLocked() ? 'cannot edit this cell 🔒' : 'can edit this cell'
  });
  return { type, title: TYPE_LABELS[type], help: TYPE_HELP[type], rows, issues };
}
