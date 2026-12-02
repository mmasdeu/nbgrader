import * as nbformat from '@jupyterlab/nbformat';

import { CellModel, CellType, NbgraderMetadata, ToolData } from './create_assignment_model';

/**
 * What the user typed in the form of a badge popup.
 */
export interface IEdit {
  type: CellType;
  /** The text of the ID field. */
  id: string;
  /** The text of the points field. */
  points: string;
}

/**
 * The result of an edit.
 */
export interface IEditResult {
  /** The new settings of the cell (null: the cell is no longer an nbgrader cell). */
  data: NbgraderMetadata | null;
  /** The points field was not a valid number: the previous points were kept. */
  invalidPoints: boolean;
}

/** The types that only make sense for code cells. */
export const CODE_ONLY_TYPES: CellType[] = ['question', 'solution', 'tests'];

/**
 * Compute the settings of a cell after the user changed its type, ID or
 * points in a badge popup. It follows the rules of the sidebar: a cell that
 * gets a type without an ID (or with an empty one) gets a suggested ID, and
 * invalid points keep the previous points.
 *
 * @param previous The current settings of the cell, or null.
 * @param suggestId Gives a readable, unused ID for a type.
 */
export function applyEdit(
  previous: NbgraderMetadata | null,
  cellType: nbformat.CellType,
  edit: IEdit,
  suggestId: (type: CellType) => string
): IEditResult {
  const toolData = new ToolData();
  toolData.type = edit.type;
  const typed = edit.id.trim();
  // an empty field gets the id the cell had, or else a suggestion
  toolData.id = typed !== '' ? typed : previous?.getGradeId() || suggestId(edit.type);

  let invalidPoints = false;
  const empty = edit.points.trim() === '';
  const points = empty ? NaN : Number(edit.points);
  if (empty && !previous?.isGradable()) {
    // the field was not there (the cell was not worth points yet): one point to start with
    toolData.points = 1;
  } else if (Number.isNaN(points) || points < 0) {
    invalidPoints = true;
    toolData.points = previous?.getPoints() ?? 0;
  } else {
    toolData.points = points;
  }
  return { data: CellModel.newNbgraderData(toolData), invalidPoints };
}
