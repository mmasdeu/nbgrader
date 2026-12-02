import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { DocumentRegistry } from '@jupyterlab/docregistry';
import { INotebookModel, INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';
import { ISettingRegistry } from '@jupyterlab/settingregistry';
import { IDisposable, DisposableDelegate } from '@lumino/disposable';

import { describeBadge, describePopup, IBadgePopup } from './badge';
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
    this._closePopup();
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
      const cellIssues = issues.filter(issue => issue.index === index);
      if (badge === null) {
        delete node.dataset.nbgraderType;
        this._removeButton(node);
      } else {
        node.dataset.nbgraderType = badge.type;
        this._button(node).textContent = badge.text;
      }
      this._popups.set(
        node,
        badge === null
          ? null
          : describePopup(
              CellModel.getNbgraderData(widget.model),
              widget.model.type,
              cellIssues.map(issue => issue.message)
            )
      );
      if (cellIssues.some(issue => issue.severity === 'error')) {
        node.dataset.nbgraderIssue = 'error';
      } else if (cellIssues.length > 0) {
        node.dataset.nbgraderIssue = 'warning';
      } else {
        delete node.dataset.nbgraderIssue;
      }
    });
    // the popup of the badge that is open shows the current settings
    if (this._open !== null) {
      const { node, popup } = this._open;
      if (this._popups.get(node)) {
        this._fill(popup, this._popups.get(node)!);
      } else {
        this._closePopup();
      }
    }
  }

  /** The badge button of a cell, created when the cell first gets a badge. */
  private _button(node: HTMLElement): HTMLButtonElement {
    let button = node.querySelector(':scope > .nbgrader-CellBadge') as HTMLButtonElement | null;
    if (button === null) {
      button = document.createElement('button');
      button.type = 'button';
      button.className = 'nbgrader-CellBadge';
      button.setAttribute('aria-haspopup', 'dialog');
      button.title = 'Click for details about this cell';
      button.addEventListener('click', event => {
        event.stopPropagation();
        this._toggle(node, button!);
      });
      node.insertBefore(button, node.firstChild);
    }
    return button;
  }

  private _removeButton(node: HTMLElement): void {
    node.querySelector(':scope > .nbgrader-CellBadge')?.remove();
  }

  private _toggle(node: HTMLElement, button: HTMLElement): void {
    const reopen = this._open === null || this._open.node !== node;
    this._closePopup();
    const description = this._popups.get(node);
    if (!reopen || !description) {
      return;
    }
    const popup = document.createElement('div');
    popup.className = 'nbgrader-BadgePopup';
    popup.setAttribute('role', 'dialog');
    popup.setAttribute('aria-label', 'nbgrader cell settings');
    popup.tabIndex = -1;
    this._fill(popup, description);
    document.body.appendChild(popup);
    const rect = button.getBoundingClientRect();
    popup.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - popup.offsetWidth - 8))}px`;
    popup.style.top = `${Math.min(rect.bottom + 4, window.innerHeight - popup.offsetHeight - 8)}px`;
    this._open = { node, popup };
    const close = (event: Event) => {
      if (event instanceof KeyboardEvent && event.key !== 'Escape') {
        return;
      }
      if (event instanceof MouseEvent && popup.contains(event.target as Node)) {
        return;
      }
      this._closePopup();
    };
    document.addEventListener('mousedown', close, true);
    document.addEventListener('keydown', close, true);
    document.addEventListener('scroll', close, true);
    this._unlisten = () => {
      document.removeEventListener('mousedown', close, true);
      document.removeEventListener('keydown', close, true);
      document.removeEventListener('scroll', close, true);
    };
    popup.focus();
  }

  private _fill(popup: HTMLElement, description: IBadgePopup): void {
    popup.textContent = '';
    const title = document.createElement('div');
    title.className = 'nbgrader-BadgePopup-title';
    title.textContent = description.title;
    popup.appendChild(title);
    const help = document.createElement('p');
    help.textContent = description.help;
    popup.appendChild(help);
    const list = document.createElement('dl');
    for (const row of description.rows) {
      const term = document.createElement('dt');
      term.textContent = row.label;
      const value = document.createElement('dd');
      value.textContent = row.value;
      list.append(term, value);
    }
    popup.appendChild(list);
    if (description.issues.length > 0) {
      const issues = document.createElement('ul');
      issues.className = 'nbgrader-BadgePopup-issues';
      for (const message of description.issues) {
        const item = document.createElement('li');
        item.textContent = message;
        issues.appendChild(item);
      }
      popup.appendChild(issues);
    }
  }

  private _closePopup(): void {
    this._unlisten?.();
    this._unlisten = null;
    this._open?.popup.remove();
    this._open = null;
  }

  private _panel: NotebookPanel;
  private _enabled: () => boolean;
  private _timer: number | null = null;
  private _disposed = false;
  private _popups = new WeakMap<HTMLElement, IBadgePopup | null>();
  private _open: { node: HTMLElement; popup: HTMLElement } | null = null;
  private _unlisten: (() => void) | null = null;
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
