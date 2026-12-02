import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { ICellModel } from '@jupyterlab/cells';
import { DocumentRegistry } from '@jupyterlab/docregistry';
import { INotebookModel, INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';
import { ISettingRegistry } from '@jupyterlab/settingregistry';
import { IDisposable, DisposableDelegate } from '@lumino/disposable';
import { Widget } from '@lumino/widgets';

import {
  describeBadge,
  describePoints,
  describePopup,
  IBadgePopup,
  POPUP_LABELS,
  pointsBreakdown,
  TYPE_HELP,
  TYPE_HELP_CHOICE
} from './badge';
import {
  choiceAnswerSource,
  choiceTestSource,
  cleanOptions,
  DEFAULT_OPTIONS,
  defaultPenalty,
  findChoiceTests,
  LETTERS,
  MIN_OPTIONS,
  parseChoice,
  parseTests
} from './choice';
import { CellModel, CellType } from './create_assignment_model';
import { applyEdit, CODE_ONLY_TYPES } from './edit';
import { suggestId } from './ids';
import { IIssue } from './lint';
import { idCells, lintModel } from './lint_model';
import { ChoiceBoxes, IChoiceChange } from './choice_ui';
import { NotebookGuard } from './notebook_guard';
import { PREVIEW_COMMAND } from './preview';

type CommandRegistry = JupyterFrontEnd['commands'];

export const CELL_BADGES_PLUGIN_ID = '@jupyter/nbgrader:cell-badges';

/** Turns the "Create assignment" mode of the current notebook on or off. */
export const TOGGLE_AUTHORING_COMMAND = 'nbgrader:open-create-assignment';
/** Opens the popup with the nbgrader settings of the active cell. */
export const CELL_SETTINGS_COMMAND = 'nbgrader:cell-settings';

const REFRESH_DELAY = 200;
const BADGE_CLASS = 'nbgrader-CellBadge';
const POINTS_CLASS = 'nbgrader-CellPointsLabel';

/**
 * A button of the notebook toolbar.
 */
class ToolbarTextButton extends Widget {
  constructor(className: string, onClick: () => void) {
    super({ node: document.createElement('button') });
    this.addClass('nbgrader-ToolbarButton');
    this.addClass(className);
    (this.node as HTMLButtonElement).type = 'button';
    this.node.addEventListener('click', event => {
      event.stopPropagation();
      onClick();
    });
  }

  setText(text: string, title: string): void {
    this.node.textContent = text;
    this.node.title = title;
  }

  setPressed(pressed: boolean): void {
    this.node.setAttribute('aria-pressed', String(pressed));
  }
}

/**
 * The editing of the nbgrader settings of the cells of a notebook, in the
 * notebook itself:
 *
 * - every cell with nbgrader settings has a badge (a button) in its top right
 *   corner and is tinted by type; clicking the badge opens a popup in which the
 *   type, ID and points can be changed;
 * - the "Create assignment" button of the toolbar also gives a button to the
 *   cells without settings, so that any cell can be made an nbgrader cell;
 * - the toolbar shows the points of the notebook and the problems found in its
 *   cells (a click lists them).
 *
 * The badge and the tint are drawn by CSS from data attributes on the cell
 * node, and the button is a child of that node, so they keep working when
 * JupyterLab detaches the cells that are out of view.
 */
export class CellBadges implements IDisposable {
  constructor(panel: NotebookPanel, enabled: () => boolean, commands: CommandRegistry) {
    this._panel = panel;
    this._enabled = enabled;
    this._toggle = new ToolbarTextButton('nbgrader-AuthoringToggle', () => {
      this.authoring = !this.authoring;
    });
    this._toggle.setText('Create assignment', 'Show the nbgrader settings of all the cells and edit them');
    this._toggle.setPressed(false);
    this._summary = new ToolbarTextButton('nbgrader-Summary', () => this._toggleIssues());
    this._summary.hide();
    if (!panel.toolbar.insertAfter('cellType', 'nbgrader-authoring', this._toggle)) {
      panel.toolbar.addItem('nbgrader-authoring', this._toggle);
    }
    panel.toolbar.insertAfter('nbgrader-authoring', 'nbgrader-summary', this._summary);
    this._studentView = new ToolbarTextButton('nbgrader-StudentView', () => {
      commands.execute(PREVIEW_COMMAND).catch(reason => console.error('Student view failed', reason));
    });
    this._studentView.setText('Student view', 'Show the notebook as students will receive it (solutions removed, hidden tests removed)');
    panel.toolbar.insertAfter('nbgrader-summary', 'nbgrader-student-view', this._studentView);
    this._choiceBoxes = new ChoiceBoxes(panel, (cell, change) => this._changeChoice(cell, change));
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
    this._toggle.dispose();
    this._summary.dispose();
    this._studentView.dispose();
    this._choiceBoxes.dispose();
  }

  /** Is the "Create assignment" mode on (a button on every cell)? */
  get authoring(): boolean {
    return this._authoring;
  }
  set authoring(value: boolean) {
    if (value === this._authoring) {
      return;
    }
    this._authoring = value;
    this._toggle.setPressed(value);
    this.refresh();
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

  /** Open the popup of the active cell (turning the mode on if the cell has no badge yet). */
  openActiveCell(): void {
    const widget = this._panel.content.activeCell;
    if (!widget) {
      return;
    }
    if (!widget.node.querySelector(`:scope > .${BADGE_CLASS}`)) {
      this._authoring = true;
      this._toggle.setPressed(true);
      this.refresh();
    }
    const button = widget.node.querySelector(`:scope > .${BADGE_CLASS}`) as HTMLElement | null;
    if (button) {
      this._closePopup();
      this._toggleCellPopup(widget.node, button);
    }
  }

  refresh(): void {
    const panel = this._panel;
    if (this._disposed || panel.isDisposed || !panel.model) {
      return;
    }
    const cells = Array.from(panel.model.cells);
    // released (student) notebooks are left alone: only checksummed notebooks
    // come out of generate_assignment
    const released = cells.some(cell => !!(cell.getMetadata('nbgrader') as any)?.checksum);
    const show = this._enabled() && !released;
    const authoring = show && this._authoring;
    this._toggle.setHidden(!this._enabled() || released);
    this._studentView.setHidden(!this._enabled() || released);

    const issues = show ? lintModel(panel.model) : [];
    this._issues = issues;
    const sources = cells.map(cell => ({ cellType: cell.type as string, source: cell.sharedModel.getSource() }));
    let marked = 0;
    panel.content.widgets.forEach((widget, index) => {
      const node = widget.node;
      const data = CellModel.getNbgraderData(widget.model);
      const source = sources[index]?.source;
      const badge = show ? describeBadge(data, widget.model.type, source) : null;
      const cellIssues = issues.filter(issue => issue.index === index);
      if (badge !== null) {
        marked++;
        node.dataset.nbgraderType = badge.type;
        this._button(node).textContent = badge.text;
      } else if (authoring) {
        // a cell without settings: a button that makes it an nbgrader cell
        node.dataset.nbgraderType = 'none';
        this._button(node).textContent = 'Not graded ▾';
      } else {
        delete node.dataset.nbgraderType;
        this._removeButton(node);
      }
      // the points of a cell that is worth some, large in the left margin of the cell
      if (badge !== null && data !== null && data.isGradable()) {
        this._pointsLabel(node, data.getPoints());
      } else {
        node.querySelector(`:scope > .${POINTS_CLASS}`)?.remove();
      }
      this._cells.set(node, widget.model);
      const testsIndex = findChoiceTests(sources, index);
      this._popups.set(
        node,
        describePopup(
          data,
          widget.model.type,
          cellIssues.map(issue => issue.message),
          source,
          testsIndex === null
            ? undefined
            : {
                points: CellModel.getNbgraderData(cells[testsIndex])?.getPoints() ?? 1,
                tests: parseTests(sources[testsIndex].source)
              }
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

    this._updateSummary(show && (marked > 0 || authoring));
    // the popup that is open shows the current settings
    if (this._open !== null) {
      const { key, popup } = this._open;
      const description = this._popups.get(key);
      if (key === this._summary.node) {
        this._fillIssues(popup);
      } else if (description && (key.querySelector(`:scope > .${BADGE_CLASS}`) !== null)) {
        this._sync(popup, description);
      } else {
        this._closePopup();
      }
    }
  }

  /** The points and the problems of the notebook, in the toolbar. */
  private _updateSummary(visible: boolean): void {
    if (!visible || !this._panel.model) {
      this._summary.hide();
      return;
    }
    const points = pointsBreakdown(
      Array.from(this._panel.model.cells).map(cell => ({
        data: CellModel.getNbgraderData(cell),
        cellType: cell.type
      }))
    );
    const errors = this._issues.filter(issue => issue.severity === 'error').length;
    const warnings = this._issues.length - errors;
    let text = `${points.total} ${points.total === 1 ? 'pt' : 'pts'}`;
    let title = describePoints(points);
    if (this._issues.length > 0) {
      text += ` · ${errors} error${errors === 1 ? '' : 's'}`;
      if (warnings > 0) {
        text += `, ${warnings} warning${warnings === 1 ? '' : 's'}`;
      }
      title += '. Click to list the problems';
    }
    this._summary.setText(text, title);
    this._summary.node.dataset.issues = errors > 0 ? 'error' : warnings > 0 ? 'warning' : 'none';
    this._summary.show();
  }

  /** The badge button of a cell, created when the cell first gets a badge. */
  private _button(node: HTMLElement): HTMLButtonElement {
    let button = node.querySelector(`:scope > .${BADGE_CLASS}`) as HTMLButtonElement | null;
    if (button === null) {
      button = document.createElement('button');
      button.type = 'button';
      button.className = BADGE_CLASS;
      button.setAttribute('aria-haspopup', 'dialog');
      button.title = 'Click to see and change the nbgrader settings of this cell';
      button.addEventListener('click', event => {
        event.stopPropagation();
        this._toggleCellPopup(node, button!);
      });
      node.insertBefore(button, node.firstChild);
    }
    return button;
  }

  private _removeButton(node: HTMLElement): void {
    node.querySelector(`:scope > .${BADGE_CLASS}`)?.remove();
    node.querySelector(`:scope > .${POINTS_CLASS}`)?.remove();
  }

  /** The large points label of a cell (a number and "pt"/"pts"). */
  private _pointsLabel(node: HTMLElement, points: number): void {
    let label = node.querySelector(`:scope > .${POINTS_CLASS}`) as HTMLElement | null;
    if (label === null) {
      label = document.createElement('div');
      label.className = POINTS_CLASS;
      label.setAttribute('role', 'img');
      label.appendChild(document.createElement('span')).className = 'nbgrader-CellPointsValue';
      label.appendChild(document.createElement('span')).className = 'nbgrader-CellPointsUnit';
      node.insertBefore(label, node.firstChild);
    }
    const shown = Number.isInteger(points) ? `${points}` : `${Math.round(points * 100) / 100}`;
    label.querySelector('.nbgrader-CellPointsValue')!.textContent = shown;
    label.querySelector('.nbgrader-CellPointsUnit')!.textContent = points === 1 ? 'pt' : 'pts';
    label.setAttribute('aria-label', `${shown} ${points === 1 ? 'point' : 'points'}`);
  }

  private _toggleCellPopup(node: HTMLElement, button: HTMLElement): void {
    this._togglePopup(node, button, 'nbgrader cell settings', popup => {
      this._build(popup, node);
      const description = this._popups.get(node);
      if (description) {
        this._sync(popup, description);
      }
    });
  }

  private _toggleIssues(): void {
    if (this._issues.length === 0) {
      return;
    }
    this._togglePopup(this._summary.node, this._summary.node, 'Problems in the nbgrader cells', popup =>
      this._fillIssues(popup)
    );
  }

  /** The list of problems; clicking one selects the cell it is about. */
  private _fillIssues(popup: HTMLElement): void {
    popup.textContent = '';
    if (this._issues.length === 0) {
      this._closePopup();
      return;
    }
    const title = document.createElement('div');
    title.className = 'nbgrader-BadgePopup-title';
    title.textContent = 'Problems in the nbgrader cells';
    popup.appendChild(title);
    const list = document.createElement('ul');
    list.className = 'nbgrader-BadgePopup-issues';
    for (const issue of this._issues) {
      const item = document.createElement('li');
      item.className = issue.severity === 'error' ? 'nbgrader-mod-error' : 'nbgrader-mod-warning';
      const link = document.createElement('a');
      link.href = '#';
      link.textContent = `Cell ${issue.index + 1}: ${issue.message}`;
      link.addEventListener('click', event => {
        event.preventDefault();
        this._reveal(issue);
        this._closePopup();
      });
      item.appendChild(link);
      list.appendChild(item);
    }
    popup.appendChild(list);
  }

  private _reveal(issue: IIssue): void {
    const notebook = this._panel.content;
    notebook.activeCellIndex = issue.index;
    notebook.scrollToItem(issue.index).catch((): void => undefined);
  }

  /** Open a popup under `anchor`, or close it if it is the one open for `key`. */
  private _togglePopup(
    key: HTMLElement,
    anchor: HTMLElement,
    label: string,
    fill: (popup: HTMLElement) => void
  ): void {
    const reopen = this._open === null || this._open.key !== key;
    this._closePopup();
    if (!reopen) {
      return;
    }
    const popup = document.createElement('div');
    popup.className = 'nbgrader-BadgePopup';
    popup.setAttribute('role', 'dialog');
    popup.setAttribute('aria-label', label);
    popup.tabIndex = -1;
    fill(popup);
    document.body.appendChild(popup);
    const rect = anchor.getBoundingClientRect();
    popup.style.left = `${Math.max(8, Math.min(rect.left, window.innerWidth - popup.offsetWidth - 8))}px`;
    popup.style.top = `${Math.max(8, Math.min(rect.bottom + 4, window.innerHeight - popup.offsetHeight - 8))}px`;
    this._open = { key, popup };
    const close = (event: Event) => {
      if (event instanceof KeyboardEvent && event.key !== 'Escape') {
        return;
      }
      if (event instanceof MouseEvent && (popup.contains(event.target as Node) || anchor.contains(event.target as Node))) {
        return;
      }
      if (event.type === 'scroll' && popup.contains(event.target as Node)) {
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

  /** The form of the popup: type, ID and points of the cell. */
  private _build(popup: HTMLElement, node: HTMLElement): void {
    const cell = this._cells.get(node)!;
    popup.dataset.cellType = cell.type;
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
    const kernel = (this._panel.model?.getMetadata('kernelspec') as any)?.language as string | undefined;
    for (const value of ['', 'solution', 'choice', 'tests', 'manual', 'readonly']) {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = POPUP_LABELS[value];
      option.title = value === 'choice' ? TYPE_HELP_CHOICE : TYPE_HELP[value];
      if (cell.type !== 'code' && (CODE_ONLY_TYPES as string[]).includes(value) || cell.type !== 'code' && value === 'choice') {
        option.disabled = true;
        option.textContent += ' (code cells only)';
      } else if (value === 'choice' && kernel && !/python/i.test(kernel)) {
        option.disabled = true;
        option.textContent += ' (Python only)';
      }
      type.appendChild(option);
    }
    // manually graded: the students answer in the cell (an answer) or in cells of their own (a task)
    const mode = document.createElement('select');
    for (const [value, label] of [['here', 'in this cell'], ['own', 'in cells of their own (a task)']]) {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = label;
      mode.appendChild(option);
    }
    const id = document.createElement('input');
    id.type = 'text';
    const points = document.createElement('input');
    points.type = 'number';
    points.min = '0';
    const options = document.createElement('textarea');
    options.rows = 4;
    options.placeholder = 'One option per line';
    const correct = document.createElement('select');
    const penalty = document.createElement('input');
    penalty.type = 'number';
    penalty.min = '0';
    penalty.max = '1';
    penalty.step = 'any';
    penalty.placeholder = '1 / (options - 1)';
    const students = document.createElement('div');

    const form = document.createElement('div');
    form.className = 'nbgrader-BadgePopup-form';
    form.append(
      ...field('Type', type, 'type'),
      ...field('Students answer', mode, 'mode'),
      ...field('Options', options, 'options'),
      ...field('Correct option', correct, 'correct'),
      ...field('Wrong answer costs', penalty, 'penalty'),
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
      if (type.value === 'choice') {
        const invalid = this._commitChoice(cell, {
          id: id.value,
          points: points.value,
          options: options.value,
          correct: correct.value,
          // only when it was edited: the field shows the penalty rounded
          penalty: penalty.value !== penalty.dataset.shown ? penalty.value : undefined
        });
        for (const [name, control] of [['options', options], ['penalty', penalty]] as [string, HTMLElement][]) {
          if (invalid.includes(name)) {
            control.classList.add('nbgrader-mod-invalid');
            window.setTimeout(() => control.classList.remove('nbgrader-mod-invalid'), 1500);
          }
        }
        // show what the cell kept (the field has focus, so the refresh would leave it alone)
        this.refresh();
        return;
      }
      const cells = idCells(model.cells);
      const index = Array.from(model.cells).indexOf(cell);
      // tasks are markdown cells
      const effective = (type.value === 'manual' && mode.value === 'own' && cell.type === 'markdown'
        ? 'task'
        : type.value) as CellType;
      const result = applyEdit(
        CellModel.getNbgraderData(cell),
        cell.type,
        { type: effective, id: id.value, points: points.value },
        kind => suggestId(cells, index, kind)
      );
      if (result.invalidPoints) {
        // show the points the cell kept (the field has focus, so the refresh would leave it alone)
        points.value = String(result.data?.getPoints() ?? '');
        points.classList.add('nbgrader-mod-invalid');
        window.setTimeout(() => points.classList.remove('nbgrader-mod-invalid'), 1500);
      }
      CellModel.setNbgraderData(result.data, cell);
      // show the result at once (the notebook's own update comes a little later)
      this.refresh();
    };
    mode.addEventListener('change', commit);
    options.addEventListener('change', commit);
    correct.addEventListener('change', commit);
    penalty.addEventListener('change', commit);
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

  /** The instructor changed the question in its box: the correct option, or the text. */
  private _changeChoice(cell: ICellModel, change: IChoiceChange): void {
    this._commitChoice(cell, {
      correct: change.correct === undefined ? undefined : String(change.correct),
      question: change.question
    });
    this.refresh();
  }

  /**
   * Make the cell the answer cell of a multiple choice question, and write the
   * question (text, options, correct option and penalty) in it and in the tests
   * cell after it, which is created (collapsed) if there is none. What is not
   * given is kept.
   *
   * @returns The fields that were not valid: the previous values are kept.
   */
  private _commitChoice(
    cell: ICellModel,
    input: {
      id?: string;
      points?: string;
      options?: string;
      correct?: string;
      question?: string;
      penalty?: string;
    }
  ): string[] {
    const model = this._panel.model!;
    const cells = Array.from(model.cells);
    const index = cells.indexOf(cell);
    const previous = parseChoice(cell.sharedModel.getSource());
    const sources = cells.map(c => ({ cellType: c.type as string, source: c.sharedModel.getSource() }));
    const testsIndex = findChoiceTests(sources, index);
    const previousTests = testsIndex === null ? null : parseTests(sources[testsIndex].source);
    const invalid: string[] = [];

    // the options: at least two (keep what the question had, or start with defaults)
    let options = input.options === undefined ? (previous?.options ?? [...DEFAULT_OPTIONS]) : cleanOptions(input.options);
    if (options.length < MIN_OPTIONS) {
      invalid.push('options');
      options = previous ? previous.options : [...DEFAULT_OPTIONS];
    }
    const correctGiven = input.correct === undefined ? previous?.correct ?? 0 : parseInt(input.correct, 10) || 0;
    const correct = Math.min(Math.max(correctGiven, 0), options.length - 1);
    const question = input.question ?? previous?.question ?? '';

    // the penalty of a wrong answer: a fraction of the points, 1 / (n - 1) unless changed
    const wasDefault =
      previousTests === null || Math.abs(previousTests.penalty - defaultPenalty(previousTests.count)) < 1e-9;
    let penalty = wasDefault ? defaultPenalty(options.length) : previousTests!.penalty;
    if (input.penalty !== undefined) {
      if (input.penalty.trim() === '') {
        penalty = defaultPenalty(options.length);
      } else {
        const typed = Number(input.penalty);
        if (Number.isNaN(typed) || typed < 0 || typed > 1) {
          invalid.push('penalty');
        } else {
          penalty = typed;
        }
      }
    }

    // the answer cell: an autograded answer
    const suggest = (offset: number, taken: string[] = []) => (kind: CellType) => {
      const simulated = idCells(model.cells);
      if (offset > 0) {
        simulated.splice(index + offset, 0, { cellType: 'code', source: '', gradeId: null });
      }
      return suggestId(simulated, index + offset, kind, taken);
    };
    const answer = applyEdit(
      CellModel.getNbgraderData(cell),
      'code',
      { type: 'solution', id: input.id ?? '', points: '' },
      suggest(0)
    );
    CellModel.setNbgraderData(answer.data, cell);
    const answerSource = choiceAnswerSource(options, correct, question);
    if (cell.sharedModel.getSource() !== answerSource) {
      cell.sharedModel.setSource(answerSource);
    }

    // the tests cell that checks it, worth the points
    const testsSource = choiceTestSource(options.length, correct, penalty);
    if (testsIndex !== null) {
      const tests = cells[testsIndex];
      const result = applyEdit(
        CellModel.getNbgraderData(tests),
        'code',
        { type: 'tests', id: '', points: input.points ?? '' },
        suggest(1)
      );
      CellModel.setNbgraderData(result.data, tests);
      if (tests.sharedModel.getSource() !== testsSource) {
        tests.sharedModel.setSource(testsSource);
      }
    } else {
      const result = applyEdit(
        null,
        'code',
        { type: 'tests', id: '', points: input.points ?? '' },
        suggest(1, [answer.data?.getGradeId() ?? ''])
      );
      model.sharedModel.insertCell(index + 1, {
        cell_type: 'code',
        source: testsSource,
        // nothing for the instructor to edit by hand: collapsed
        metadata: { nbgrader: result.data!.toJson(), jupyter: { source_hidden: true } }
      } as any);
    }
    return invalid;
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
    const type = popup.querySelector('select.nbgrader-BadgePopup-type') as HTMLSelectElement;
    const mode = popup.querySelector('select.nbgrader-BadgePopup-mode') as HTMLSelectElement;
    if (document.activeElement !== type) {
      // manually graded answers and tasks are one entry of the list
      type.value = description.type === 'task' ? 'manual' : description.type;
    }
    if (document.activeElement !== mode) {
      mode.value = description.type === 'task' ? 'own' : 'here';
    }
    const isChoice = description.type === 'choice';
    const id = row('ID')?.value;
    setValue('id', id === '(none)' ? '' : id ?? '');
    setValue('points', row('Points')?.value ?? '');
    if (isChoice && description.penalty !== undefined) {
      // a fraction of the points; the field shows it rounded
      const shown = String(Math.round(description.penalty * 10000) / 10000);
      setValue('penalty', shown);
      const penaltyField = popup.querySelector('input.nbgrader-BadgePopup-penalty') as HTMLInputElement;
      if (document.activeElement !== penaltyField) {
        penaltyField.dataset.shown = shown;
      }
    }
    if (isChoice && description.choice) {
      const textarea = popup.querySelector('textarea') as HTMLTextAreaElement;
      if (document.activeElement !== textarea) {
        textarea.value = description.choice.options.join('\n');
      }
      const correct = popup.querySelector('select.nbgrader-BadgePopup-correct') as HTMLSelectElement;
      if (correct.options.length !== description.choice.options.length) {
        correct.textContent = '';
        description.choice.options.forEach((text, i) => {
          const option = document.createElement('option');
          option.value = String(i);
          option.textContent = `${LETTERS[i]}) ${text}`;
          correct.appendChild(option);
        });
      } else {
        description.choice.options.forEach((text, i) => {
          correct.options[i].textContent = `${LETTERS[i]}) ${text}`;
        });
      }
      if (document.activeElement !== correct) {
        correct.value = String(description.choice.correct);
      }
    }
    // the fields that make no sense for this kind of cell are hidden
    const markdown = popup.dataset.cellType === 'markdown';
    const visible: { [name: string]: boolean } = {
      mode: type.value === 'manual' && markdown,
      options: isChoice,
      correct: isChoice,
      penalty: isChoice,
      id: !!row('ID'),
      points: !!row('Points'),
      students: !!row('Students')
    };
    for (const name of Object.keys(visible)) {
      popup.querySelectorAll(`.nbgrader-BadgePopup-${name}`).forEach(element => {
        (element as HTMLElement).style.display = visible[name] ? '' : 'none';
      });
    }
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
  private _toggle: ToolbarTextButton;
  private _summary: ToolbarTextButton;
  private _studentView: ToolbarTextButton;
  private _choiceBoxes: ChoiceBoxes;
  private _authoring = false;
  private _issues: IIssue[] = [];
  private _timer: number | null = null;
  private _disposed = false;
  private _cells = new WeakMap<HTMLElement, ICellModel>();
  private _popups = new WeakMap<HTMLElement, IBadgePopup>();
  private _open: { key: HTMLElement; popup: HTMLElement } | null = null;
  private _unlisten: (() => void) | null = null;
}

class BadgesExtension implements DocumentRegistry.IWidgetExtension<NotebookPanel, INotebookModel> {
  constructor(enabled: () => boolean, commands: CommandRegistry) {
    this._enabled = enabled;
    this._commands = commands;
  }

  createNew(panel: NotebookPanel): IDisposable {
    const badges = new CellBadges(panel, this._enabled, this._commands);
    const guard = new NotebookGuard(panel);
    this._all.set(panel, badges);
    badges.schedule();
    return new DisposableDelegate(() => {
      this._all.delete(panel);
      badges.dispose();
      guard.dispose();
    });
  }

  /** The badges of a notebook. */
  of(panel: NotebookPanel | null): CellBadges | undefined {
    return panel ? this._all.get(panel) : undefined;
  }

  /** Update every notebook (after a change of the settings). */
  refreshAll(): void {
    this._all.forEach(badges => badges.refresh());
  }

  private _enabled: () => boolean;
  private _commands: CommandRegistry;
  private _all = new Map<NotebookPanel, CellBadges>();
}

/**
 * The plugin that edits the nbgrader settings in the notebook: badges, the
 * "Create assignment" mode and the checks that run while editing.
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
    const extension = new BadgesExtension(() => enabled, app.commands);
    app.docRegistry.addWidgetExtension('Notebook', extension);

    app.commands.addCommand(TOGGLE_AUTHORING_COMMAND, {
      label: 'Create assignment',
      caption: 'Show the nbgrader settings of all the cells of the notebook, and edit them',
      isEnabled: () => !!tracker.currentWidget,
      isToggled: () => !!extension.of(tracker.currentWidget)?.authoring,
      execute: () => {
        const badges = extension.of(tracker.currentWidget);
        if (badges) {
          badges.authoring = !badges.authoring;
        }
      }
    });
    app.commands.addCommand(CELL_SETTINGS_COMMAND, {
      label: 'Nbgrader Settings of the Cell…',
      caption: 'Change the nbgrader type, ID and points of the active cell',
      isEnabled: () => !!tracker.currentWidget,
      execute: () => extension.of(tracker.currentWidget)?.openActiveCell()
    });
    app.contextMenu.addItem({
      command: CELL_SETTINGS_COMMAND,
      selector: '.jp-Notebook .jp-Cell',
      rank: 102
    });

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
