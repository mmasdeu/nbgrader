import { CellType, NbgraderMetadata } from './create_assignment_model';
import * as nbformat from '@jupyterlab/nbformat';

import { defaultPenalty, IChoice, IChoiceTests, parseChoice } from './choice';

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

/** What the popup of a badge offers: the types of the nbgrader tool and multiple choice questions. */
export type PopupType = CellType | 'choice';

/**
 * The types of the popup. Manually graded answers and tasks are one entry, with
 * a choice of where the students answer (see `IBadgePopup.type`).
 */
export const POPUP_LABELS: { [type: string]: string } = {
  '': 'Not graded',
  solution: 'Autograded answer',
  choice: 'Multiple choice question',
  tests: 'Autograded tests',
  manual: 'Manually graded',
  readonly: 'Read-only'
};

export const TYPE_HELP_CHOICE =
  'The students choose one option by setting `answer` to its letter in the answer cell; ' +
  'a tests cell after it, worth the points, checks it (a wrong answer can cost part of the points). ' +
  'The question is written in Markdown in the cell. Choosing this type replaces the content of the cell.';

/**
 * What a cell's badge shows.
 */
export interface IBadge {
  /** The nbgrader cell type, used to colour the badge. */
  type: PopupType;
  /** The text of the badge. */
  text: string;
}

/**
 * Describe the nbgrader settings of a cell for its badge, or return null if
 * the cell has none (it then gets no badge).
 */
export function describeBadge(
  data: NbgraderMetadata | null,
  cellType: nbformat.CellType,
  source?: string
): IBadge | null {
  if (data === null) {
    return null;
  }
  const type = data.getType(cellType);
  if (type === '') {
    return null;
  }
  const choice = type === 'solution' && source !== undefined && parseChoice(source) !== null;
  const parts = [choice ? POPUP_LABELS.choice : TYPE_LABELS[type]];
  // the points are shown large in the margin of the cell, not in the badge
  const id = data.getGradeId();
  if (id) {
    parts.push(id);
  }
  let text = parts.join(' · ');
  if (data.isLocked()) {
    text += ' 🔒';
  }
  return { type: choice ? 'choice' : type, text };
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

export interface IBadgePopup {
  /**
   * The type of the cell: the type of the nbgrader tool ('' for a cell that is
   * not graded), or 'choice' for the answer cell of a multiple choice question.
   * 'manual' and 'task' are shown as one entry of the popup, "Manually graded".
   */
  type: PopupType;
  title: string;
  /** What this kind of cell means for the students. */
  help: string;
  /** The settings of the cell, as label/value pairs. */
  rows: { label: string; value: string }[];
  /** The problems of the cell (messages of the checks). */
  issues: string[];
  /** The question, for a multiple choice question. */
  choice?: IChoice;
  /** The fraction of the points that a wrong answer costs, for a multiple choice question. */
  penalty?: number;
}

/**
 * Describe the nbgrader settings of a cell in full, for the popup of its badge.
 * A cell without nbgrader settings gets a description too (type '', help for
 * ordinary cells, no ID or points), so that the popup can make it one.
 *
 * @param source The text of the cell, to recognise a multiple choice question.
 * @param choiceTests The tests cell of a multiple choice question: its points and checks.
 */
export function describePopup(
  data: NbgraderMetadata | null,
  cellType: nbformat.CellType,
  issues: string[] = [],
  source?: string,
  choiceTests?: { points: number; tests: IChoiceTests | null }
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
  const choice = type === 'solution' && source !== undefined ? parseChoice(source) : null;
  if (choice !== null) {
    const penalty = choiceTests?.tests?.penalty ?? defaultPenalty(choice.options.length);
    return {
      type: 'choice',
      title: POPUP_LABELS.choice,
      help: TYPE_HELP_CHOICE,
      rows: [
        { label: 'Type', value: POPUP_LABELS.choice },
        { label: 'ID', value: data.getGradeId() || '(none)' },
        { label: 'Points', value: `${choiceTests?.points ?? 1}` },
        { label: 'Students', value: 'can edit this cell' }
      ],
      issues,
      choice,
      penalty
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
