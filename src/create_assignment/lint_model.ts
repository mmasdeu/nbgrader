import { ICellModel } from '@jupyterlab/cells';
import { INotebookModel } from '@jupyterlab/notebook';

import { CellModel } from './create_assignment_model';
import { IIdCell } from './ids';
import { IIssue, ILintCell, lintNotebook } from './lint';

/**
 * Check the nbgrader cells of a notebook.
 */
export function lintModel(model: INotebookModel): IIssue[] {
  const cells: ILintCell[] = [];
  for (const cellModel of model.cells) {
    cells.push({
      cellType: cellModel.type as ILintCell['cellType'],
      source: cellModel.sharedModel.getSource(),
      nbgrader: (cellModel.getMetadata('nbgrader') ?? null) as unknown as ILintCell['nbgrader']
    });
  }
  return lintNotebook(cells);
}

/**
 * What the id suggestions need to know about the cells of a notebook.
 */
export function idCells(cells: Iterable<ICellModel>): IIdCell[] {
  return Array.from(cells).map(cell => ({
    cellType: cell.type,
    source: cell.sharedModel.getSource(),
    gradeId: CellModel.getNbgraderData(cell)?.data.grade_id || null
  }));
}
