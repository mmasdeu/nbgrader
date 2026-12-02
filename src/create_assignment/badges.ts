import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { ICellModel } from '@jupyterlab/cells';
import { DocumentRegistry } from '@jupyterlab/docregistry';
import { INotebookModel, INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';
import { ISettingRegistry } from '@jupyterlab/settingregistry';
import { IDisposable, DisposableDelegate } from '@lumino/disposable';

import { suggestId } from './ids';
import { describeBadge, describePopup, IBadgePopup, TYPE_HELP, TYPE_LABELS } from './badge';
import { CellModel, CellType } from './create_assignment_model';
import { applyEdit, CODE_ONLY_TYPES } from './edit';
import { idCells, lintModel } from './lint_model';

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
      this._cells.set(node, widget.model);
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
        this._sync(popup, this._popups.get(node)!);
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
    this._build(popup, node);
    this._sync(popup, description);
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

  /** The form of the popup: the same settings as the sidebar. */
  private _build(popup: HTMLElement, node: HTMLElement): void {
    const cell = this._cells.get(node)!;
    const field = (label: string, control: HTMLElement, name: string) => {
      const term = document.createElement('label');
      term.textContent = label;
      term.className = `nbgrader-BadgePopup-label nbgrader-BadgePopup-${name}`;
      control.classList.add(`nbgrader-BadgePopup-${name}`);
      return [term, control];
    };
    const title = document.createElement('div');
    title.className = 'nbgrader-BadgePopup-title';
    const help = document.createElement('p');
    help.className = 'nbgrader-BadgePopup-help';

    const type = document.createElement('select');
    for (const value of ['manual', 'task', 'solution', 'tests', 'readonly', ''] as CellType[]) {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = value === '' ? 'Not an nbgrader cell (remove settings)' : TYPE_LABELS[value];
      option.title = TYPE_HELP[value];
      if (cell.type !== 'code' && CODE_ONLY_TYPES.includes(value)) {
        option.disabled = true;
        option.textContent += ' (code cells only)';
      }
      type.appendChild(option);
    }
    const id = document.createElement('input');
    id.type = 'text';
    const points = document.createElement('input');
    points.type = 'number';
    points.min = '0';
    const students = document.createElement('div');

    const form = document.createElement('div');
    form.className = 'nbgrader-BadgePopup-form';
    form.append(
      ...field('Type', type, 'type'),
      ...field('ID', id, 'id'),
      ...field('Points', points, 'points'),
      ...field('Students', students, 'students')
    );
    const issues = document.createElement('ul');
    issues.className = 'nbgrader-BadgePopup-issues';
    popup.append(title, help, form, issues);

    const commit = () => {
      const model = this._panel.model;
      if (!model) {
        return;
      }
      const cells = idCells(model.cells);
      const index = Array.from(model.cells).indexOf(cell);
      const result = applyEdit(
        CellModel.getNbgraderData(cell),
        cell.type,
        { type: type.value as CellType, id: id.value, points: points.value },
        kind => suggestId(cells, index, kind)
      );
      if (result.invalidPoints) {
        points.classList.add('nbgrader-mod-invalid');
        window.setTimeout(() => points.classList.remove('nbgrader-mod-invalid'), 1500);
      }
      CellModel.setNbgraderData(result.data, cell);
      if (result.data === null) {
        this._closePopup();
      }
    };
    type.addEventListener('change', commit);
    id.addEventListener('change', commit);
    points.addEventListener('change', commit);
    // Enter applies the change (and Escape is handled by the popup itself)
    popup.addEventListener('keydown', event => {
      if (event.key === 'Enter' && event.target instanceof HTMLInputElement) {
        commit();
      }
      event.stopPropagation();
    });
  }

  /** Show the current settings in the form (without disturbing what is being typed). */
  private _sync(popup: HTMLElement, description: IBadgePopup): void {
    const row = (label: string) => description.rows.find(r => r.label === label);
    const setValue = (name: string, value: string) => {
      const control = popup.querySelector(`input.nbgrader-BadgePopup-${name}`) as HTMLInputElement;
      if (control && document.activeElement !== control) {
        control.value = value;
      }
    };
    popup.querySelector('.nbgrader-BadgePopup-title')!.textContent = description.title;
    popup.querySelector('.nbgrader-BadgePopup-help')!.textContent = description.help;
    const type = popup.querySelector('select') as HTMLSelectElement;
    const typeLabel = row('Type')?.value;
    const current = (Object.keys(TYPE_LABELS) as CellType[]).find(t => TYPE_LABELS[t] === typeLabel) ?? '';
    if (document.activeElement !== type) {
      type.value = current;
    }
    const id = row('ID')?.value;
    setValue('id', id === '(none)' ? '' : id ?? '');
    const points = row('Points');
    setValue('points', points?.value ?? '');
    popup.querySelectorAll('.nbgrader-BadgePopup-points').forEach(element => {
      (element as HTMLElement).style.display = points ? '' : 'none';
    });
    popup.querySelector('div.nbgrader-BadgePopup-students')!.textContent = row('Students')?.value ?? '';
    const issues = popup.querySelector('.nbgrader-BadgePopup-issues') as HTMLElement;
    issues.textContent = '';
    for (const message of description.issues) {
      const item = document.createElement('li');
      item.textContent = message;
      issues.appendChild(item);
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
  private _cells = new WeakMap<HTMLElement, ICellModel>();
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
