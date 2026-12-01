import { INotebookModel } from '@jupyterlab/notebook';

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
