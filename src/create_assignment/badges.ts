import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { DocumentRegistry } from '@jupyterlab/docregistry';
import { INotebookModel, INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';
import { ISettingRegistry } from '@jupyterlab/settingregistry';
import { IDisposable, DisposableDelegate } from '@lumino/disposable';

import { describeBadge } from './badge';
import { CellModel } from './create_assignment_model';
import { lintModel } from './lint_model';

export const CELL_BADGES_PLUGIN_ID = '@jupyter/nbgrader:cell-badges';

const REFRESH_DELAY = 200;

/**
 * Shows the nbgrader settings of each cell of an assignment being created
 * (type, points, id, lock) in a badge above the cell, and marks the cells
 * that have problems.
 *
 * The badge is drawn by CSS from data attributes on the cell, which keeps
 * working when JupyterLab detaches the cells that are out of view.
 */
class CellBadges implements IDisposable {
  constructor(panel: NotebookPanel, enabled: () => boolean) {
    this._panel = panel;
    this._enabled = enabled;
    panel.context.ready.then(() => {
      if (this.isDisposed) {
        return;
      }
      panel.model.contentChanged.connect(this.schedule, this);
      panel.content.activeCellChanged.connect(this.schedule, this);
      this.schedule();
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
    if (this._timer !== null) {
      window.clearTimeout(this._timer);
    }
    this._panel.model?.contentChanged.disconnect(this.schedule, this);
    this._panel.content?.activeCellChanged.disconnect(this.schedule, this);
  }

  /** Update the badges soon (several changes are handled together). */
  schedule(): void {
    if (this._timer !== null) {
      window.clearTimeout(this._timer);
    }
    this._timer = window.setTimeout(() => {
      this._timer = null;
      this.refresh();
    }, REFRESH_DELAY);
  }

  refresh(): void {
    const panel = this._panel;
    if (this._disposed || panel.isDisposed || !panel.model) {
      return;
    }
    const cells = Array.from(panel.model.cells);
    const guardCells = cells.map(cell => {
      const data = cell.getMetadata('nbgrader') as any;
      return {
        gradeId: data && typeof data.grade_id === 'string' ? data.grade_id : null,
        hasChecksum: !!(data && data.checksum)
      };
    });
    // released (student) notebooks are left alone: only checksummed notebooks
    // come out of generate_assignment
    const show = this._enabled() && !guardCells.some(cell => cell.hasChecksum);

    const issues = show ? lintModel(panel.model) : [];
    panel.content.widgets.forEach((widget, index) => {
      const node = widget.node;
      const badge = show
        ? describeBadge(CellModel.getNbgraderData(widget.model), widget.model.type)
        : null;
      if (badge === null) {
        delete node.dataset.nbgraderBadge;
        delete node.dataset.nbgraderType;
      } else {
        node.dataset.nbgraderBadge = badge.text;
        node.dataset.nbgraderType = badge.type;
      }
      const cellIssues = issues.filter(issue => issue.index === index);
      if (cellIssues.some(issue => issue.severity === 'error')) {
        node.dataset.nbgraderIssue = 'error';
      } else if (cellIssues.length > 0) {
        node.dataset.nbgraderIssue = 'warning';
      } else {
        delete node.dataset.nbgraderIssue;
      }
      if (cellIssues.length > 0 && badge !== null) {
        node.dataset.nbgraderIssueText = cellIssues.map(issue => issue.message).join(' ');
      } else {
        delete node.dataset.nbgraderIssueText;
      }
    });
  }

  private _panel: NotebookPanel;
  private _enabled: () => boolean;
  private _timer: number | null = null;
  private _disposed = false;
}

class BadgesExtension implements DocumentRegistry.IWidgetExtension<NotebookPanel, INotebookModel> {
  constructor(enabled: () => boolean) {
    this._enabled = enabled;
  }

  createNew(panel: NotebookPanel): IDisposable {
    const badges = new CellBadges(panel, this._enabled);
    this._all.add(badges);
    badges.schedule();
    return new DisposableDelegate(() => {
      this._all.delete(badges);
      badges.dispose();
    });
  }

  /** Update every notebook (after a change of the settings). */
  refreshAll(): void {
    this._all.forEach(badges => badges.refresh());
  }

  private _enabled: () => boolean;
  private _all = new Set<CellBadges>();
}

/**
 * The cell badges plugin.
 */
export const cellBadgesExtension: JupyterFrontEndPlugin<void> = {
  id: CELL_BADGES_PLUGIN_ID,
  autoStart: true,
  requires: [INotebookTracker],
  optional: [ISettingRegistry],
  activate: async (
    app: JupyterFrontEnd,
    tracker: INotebookTracker,
    settingRegistry: ISettingRegistry | null
  ) => {
    let enabled = true;
    const extension = new BadgesExtension(() => enabled);
    app.docRegistry.addWidgetExtension('Notebook', extension);
    if (settingRegistry) {
      try {
        const settings = await settingRegistry.load(CELL_BADGES_PLUGIN_ID);
        const update = () => {
          enabled = settings.get('enabled').composite as boolean;
          extension.refreshAll();
        };
        update();
        settings.changed.connect(update);
      } catch (reason) {
        console.error(`Failed to load settings for ${CELL_BADGES_PLUGIN_ID}.`, reason);
      }
    }
    console.debug('JupyterLab extension cell-badges is activated!');
  }
};
