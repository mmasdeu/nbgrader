import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { Notification } from '@jupyterlab/apputils';
import { ICellModel } from '@jupyterlab/cells';
import { INotebookModel, INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';
import { CellList } from '@jupyterlab/notebook/lib/celllist';
import { IObservableList } from '@jupyterlab/observables';
import { ISettingRegistry } from '@jupyterlab/settingregistry';

import { findPastedCopies, IGuardCell } from './guard';

export const PASTE_GUARD_PLUGIN_ID = '@jupyter/nbgrader:paste-guard';

const NBGRADER_KEY = 'nbgrader';

function describe(cell: ICellModel): IGuardCell {
  const data = cell.getMetadata(NBGRADER_KEY) as any;
  const gradeId = data && typeof data.grade_id === 'string' ? data.grade_id : null;
  return { gradeId, hasChecksum: !!(data && data.checksum) };
}

/**
 * Turns copy-pasted nbgrader cells in a student's notebook into ordinary cells.
 *
 * A pasted copy keeps the nbgrader id of the original, and the locking
 * metadata that nbgrader adds to released notebooks, so the student would end
 * up with a graded cell twice (and, for test cells, with a copy they can
 * neither edit nor delete). Only one of them is graded.
 */
class PasteGuard {
  constructor(panel: NotebookPanel) {
    panel.context.ready.then(() => {
      if (panel.isDisposed || !panel.model) {
        return;
      }
      panel.model.cells.changed.connect(this._onCellsChanged, this);
    });
  }

  private _onCellsChanged(
    cells: CellList,
    args: IObservableList.IChangedArgs<ICellModel>
  ): void {
    if (args.type !== 'add') {
      return;
    }
    const all: ICellModel[] = Array.from(cells);
    const added = args.newValues.map(cell => all.indexOf(cell)).filter(i => i >= 0);
    const copies = findPastedCopies(all.map(describe), added);
    if (copies.length === 0) {
      return;
    }
    for (const index of copies) {
      const cell = all[index];
      cell.deleteMetadata(NBGRADER_KEY);
      cell.deleteMetadata('deletable');
      cell.deleteMetadata('editable');
    }
    Notification.info(
      copies.length === 1
        ? 'You pasted a copy of a graded cell. The copy is now an ordinary cell; only the original is graded.'
        : `You pasted copies of ${copies.length} graded cells. The copies are now ordinary cells; only the originals are graded.`,
      { autoClose: 8000 }
    );
  }
}

/**
 * The paste guard plugin.
 */
export const pasteGuardExtension: JupyterFrontEndPlugin<void> = {
  id: PASTE_GUARD_PLUGIN_ID,
  autoStart: true,
  requires: [INotebookTracker],
  optional: [ISettingRegistry],
  activate: async (
    app: JupyterFrontEnd,
    tracker: INotebookTracker,
    settingRegistry: ISettingRegistry | null
  ) => {
    let enabled = true;
    if (settingRegistry) {
      try {
        const settings = await settingRegistry.load(PASTE_GUARD_PLUGIN_ID);
        const update = () => {
          enabled = settings.get('enabled').composite as boolean;
        };
        update();
        settings.changed.connect(update);
      } catch (reason) {
        console.error(`Failed to load settings for ${PASTE_GUARD_PLUGIN_ID}.`, reason);
      }
    }

    const guarded = new WeakSet<INotebookModel>();
    tracker.widgetAdded.connect((_, panel) => {
      panel.context.ready.then(() => {
        if (enabled && panel.model && !guarded.has(panel.model)) {
          guarded.add(panel.model);
          new PasteGuard(panel);
        }
      });
    });
    console.debug('JupyterLab extension paste-guard is activated!');
  }
};
