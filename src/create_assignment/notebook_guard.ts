import { Dialog } from '@jupyterlab/apputils';
import { ICellModel } from '@jupyterlab/cells';
import { URLExt } from '@jupyterlab/coreutils';
import { DocumentRegistry } from '@jupyterlab/docregistry';
import { INotebookModel, NotebookPanel } from '@jupyterlab/notebook';
import { IObservableList } from '@jupyterlab/observables';
import { ServerConnection } from '@jupyterlab/services';
import { IDisposable } from '@lumino/disposable';
import { Widget } from '@lumino/widgets';

import { CellModel, NBGRADER_SCHEMA_VERSION } from './create_assignment_model';
import { renewDuplicateIds, suggestId } from './ids';
import { idCells, lintModel } from './lint_model';

const CSS_ERROR_DIALOG = 'nbgrader-ErrorDialog';

function showErrorDialog<T>(options: Partial<Dialog.IOptions<T>> = {}): Promise<Dialog.IResult<T>> {
  const dialog = new Dialog(options);
  dialog.addClass(CSS_ERROR_DIALOG);
  return dialog.launch();
}

/**
 * The checks that run on a notebook while it is edited, whether or not the
 * user is in the "Create assignment" mode:
 *
 * - when the notebook is saved, the errors of its nbgrader cells are listed;
 * - when it is opened, an outdated version of the nbgrader metadata is offered
 *   an update;
 * - cells that are added with an nbgrader ID that is already used (a copied
 *   graded cell) get a new ID.
 *
 * Released (student) notebooks are left alone: they have checksums.
 */
export class NotebookGuard implements IDisposable {
  constructor(panel: NotebookPanel) {
    this._panel = panel;
    panel.context.ready.then(() => {
      if (this._disposed || panel.isDisposed || !panel.model) {
        return;
      }
      panel.model.cells.changed.connect(this._onCellsChange, this);
      panel.context.saveState.connect(this._onSaveState, this);
      if (!this._released) {
        this._validateSchemaVersion();
      }
    });
  }

  get isDisposed(): boolean {
    return this._disposed;
  }

  dispose(): void {
    if (this._disposed) {
      return;
    }
    this._disposed = true;
    this._panel.model?.cells?.changed?.disconnect(this._onCellsChange, this);
    this._panel.context?.saveState?.disconnect(this._onSaveState, this);
  }

  private get _released(): boolean {
    for (const cell of this._panel.model?.cells ?? []) {
      if ((cell.getMetadata('nbgrader') as any)?.checksum) {
        return true;
      }
    }
    return false;
  }

  private _onCellsChange(_: unknown, args: IObservableList.IChangedArgs<ICellModel>): void {
    if (args.type === 'add' && !this._released) {
      this._renewDuplicateIds(args.newValues);
    }
  }

  /**
   * Give new ids to the added cells whose nbgrader id is already used by
   * another cell, which is what happens when a graded cell is copied.
   */
  private _renewDuplicateIds(added: ICellModel[]): void {
    const model = this._panel.model!;
    const addedSet = new Set(added);
    const gradeId = (cellModel: ICellModel): string | null =>
      CellModel.getNbgraderData(cellModel)?.data.grade_id ?? null;
    const existing: (string | null)[] = [];
    for (const cellModel of model.cells) {
      if (!addedSet.has(cellModel)) {
        existing.push(gradeId(cellModel));
      }
    }
    // readable ids, from the heading above each cell and its type
    const cells = idCells(model.cells);
    const all = Array.from(model.cells);
    const indices = added.map(cellModel => all.indexOf(cellModel));
    const fresh = renewDuplicateIds(
      existing,
      added.map(gradeId),
      (position, taken) =>
        suggestId(
          cells,
          indices[position],
          CellModel.getNbgraderData(added[position])?.getType(added[position].type) ?? '',
          taken
        )
    );
    added.forEach((cellModel, i) => {
      const newId = fresh[i];
      if (newId !== null) {
        const data = CellModel.getNbgraderData(cellModel);
        data.data.grade_id = newId;
        CellModel.setNbgraderData(data, cellModel);
      }
    });
  }

  private _onSaveState(_: unknown, state: DocumentRegistry.SaveState): void {
    if (state === 'started' && !this._released) {
      this._validateIds();
    }
  }

  /**
   * Check the cells when the notebook is saved, and list all the errors.
   */
  private _validateIds(): void {
    const errors = lintModel(this._panel.model!).filter(issue => issue.severity === 'error');
    if (errors.length === 0) {
      return;
    }
    const body = document.createElement('div');
    const intro = document.createElement('p');
    intro.innerText =
      'The nbgrader cells of this notebook have problems that must be fixed ' +
      'before the assignment can be generated:';
    body.appendChild(intro);
    const list = document.createElement('ul');
    for (const issue of errors) {
      const item = document.createElement('li');
      item.innerText = `Cell ${issue.index + 1}: ${issue.message}`;
      list.appendChild(item);
    }
    body.appendChild(list);
    showErrorDialog({
      buttons: [Dialog.okButton()],
      title: 'Problems in the nbgrader cells',
      body: new Widget({ node: body })
    });
  }

  private _validateSchemaVersion(): void {
    for (const cellModel of this._panel.model!.cells) {
      const nbgraderData = CellModel.getNbgraderData(cellModel);
      let version = nbgraderData === null ? null : nbgraderData.data.schema_version;
      version = version === undefined ? 0 : version;
      if (version != null && version < NBGRADER_SCHEMA_VERSION) {
        this._warnSchemaVersion(version);
        return;
      }
    }
  }

  private _warnSchemaVersion(schemaVersion: number): void {
    const version = schemaVersion.toString();
    const notebookPath = this._panel.sessionContext.path;
    const body = document.createElement('div');
    const intro = document.createElement('p');
    intro.innerText =
      `At least one cell has an old version (${version}) of the nbgrader metadata. This is optional: ` +
      'nbgrader generate_assignment, autograde and validate use the notebook as it is (the file is not changed). ' +
      'To update the metadata in this notebook, press "Update now" (and save), or from the command line, ' +
      'after backing up this notebook, run: ';
    const code = document.createElement('code');
    code.innerText = `nbgrader update ${notebookPath}`;
    intro.appendChild(code);
    body.appendChild(intro);
    const updateButton = Dialog.createButton({ label: 'Update now' });
    showErrorDialog({
      title: 'Old nbgrader metadata',
      body: new Widget({ node: body }),
      buttons: [Dialog.cancelButton({ label: 'Not now' }), updateButton]
    }).then(result => {
      if (result.button.accept && result.button.label === 'Update now') {
        this._updateMetadata();
      }
    });
  }

  /**
   * Upgrade the nbgrader metadata of the cells (on the server, in memory:
   * nothing is written to disk, and unsaved changes are kept).
   */
  private async _updateMetadata(): Promise<void> {
    const model: INotebookModel = this._panel.model!;
    const settings = ServerConnection.makeSettings();
    const url = URLExt.join(settings.baseUrl, 'formgrader', 'api', 'update_notebook_metadata');
    let result: { success: boolean; metadata?: (object | null)[]; error?: string };
    try {
      const response = await ServerConnection.makeRequest(
        url,
        { method: 'POST', body: JSON.stringify({ notebook: model.toJSON() }) },
        settings
      );
      result = response.ok
        ? await response.json()
        : { success: false, error: `${response.status} ${response.statusText}` };
    } catch (reason) {
      result = { success: false, error: String(reason) };
    }
    if (!result.success || !result.metadata) {
      showErrorDialog({
        title: 'The metadata could not be updated',
        body: result.error ?? 'Unknown error',
        buttons: [Dialog.okButton()]
      });
      return;
    }
    const metadata = result.metadata;
    let index = 0;
    for (const cellModel of model.cells) {
      const updated = metadata[index++];
      if (updated) {
        cellModel.setMetadata('nbgrader', updated as any);
      } else if (cellModel.getMetadata('nbgrader') !== undefined) {
        cellModel.deleteMetadata('nbgrader');
      }
    }
  }

  private _panel: NotebookPanel;
  private _disposed = false;
}
