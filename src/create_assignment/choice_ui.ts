import { ICellModel } from '@jupyterlab/cells';
import { NotebookPanel } from '@jupyterlab/notebook';
import { IDisposable } from '@lumino/disposable';
import { Widget } from '@lumino/widgets';

import { CellModel } from './create_assignment_model';
import {
  IChoiceTests,
  LETTERS,
  parseChoice,
  parseQuestion,
  parseTests,
  readAnswer,
  studentSource
} from './choice';

const BOX_CLASS = 'nbgrader-ChoiceBox';
const REFRESH_DELAY = 100;

/** What the instructor changes in a question by clicking in its box. */
export interface IChoiceChange {
  /** The index of the correct option. */
  correct?: number;
  /** The text of the question (Markdown). */
  question?: string;
}

function points(value: number): string {
  return `${Math.round(value * 100) / 100}`;
}

/**
 * Shows the answer cell of a multiple choice question as a box with the
 * question (rendered Markdown) and the options, which can be clicked, instead
 * of its code, in the notebook of the instructor and in the notebook of the
 * students.
 *
 * The cell stays ordinary code: clicking an option writes it in the cell
 * (`answer = "B"` for a student; the correct option, in the solution region
 * and the hidden test, for the instructor), and the box is only drawn over the
 * editor, so nothing changes for grading, and without this extension the cell
 * is still editable code. A button under the box shows the code. The
 * instructor can also edit the question, as Markdown, in the box.
 */
export class ChoiceBoxes implements IDisposable {
  /**
   * @param change Called when the instructor changes the question in the box.
   */
  constructor(panel: NotebookPanel, change: (cell: ICellModel, change: IChoiceChange) => void) {
    this._panel = panel;
    this._change = change;
    panel.context.ready.then(() => {
      if (this._disposed || panel.isDisposed || !panel.model) {
        return;
      }
      panel.model.contentChanged.connect(this.schedule, this);
      panel.model.stateChanged.connect(this.schedule, this);   // read-only or not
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
    this._panel.model?.stateChanged.disconnect(this.schedule, this);
    this._panel.content?.activeCellChanged.disconnect(this.schedule, this);
    this._panel.node?.querySelectorAll(`.${BOX_CLASS}`).forEach(box => this._disposeRenderers(box as HTMLElement));
  }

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
    let retry = false;
    panel.content.widgets.forEach(widget => {
      const node = widget.node;
      const model = widget.model;
      const source = model.type === 'code' ? model.sharedModel.getSource() : '';
      if (parseQuestion(source) === null) {
        this._remove(node);
        return;
      }
      // the input area is not there while JupyterLab has not drawn the cell yet
      const area = node.querySelector(':scope .jp-InputArea') as HTMLElement | null;
      if (area === null) {
        retry = true;
        return;
      }
      // the instructor's cell holds the tests (and the points) too
      const tests = parseTests(source);
      const data = CellModel.getNbgraderData(model);
      const worth = tests !== null && data?.isGradable() ? data.getPoints() : null;
      this._render(node, area, model, source, tests, worth);
    });
    if (retry && this._retries++ < 20) {
      this.schedule();
    } else if (!retry) {
      this._retries = 0;
    }
  }

  private _remove(node: HTMLElement): void {
    const box = node.querySelector(`:scope .${BOX_CLASS}`) as HTMLElement | null;
    if (box) {
      this._disposeRenderers(box);
      box.remove();
    }
    delete node.dataset.nbgraderChoice;
    delete node.dataset.nbgraderChoiceCode;
  }

  private _disposeRenderers(box: HTMLElement): void {
    this._renderers.get(box)?.forEach(widget => widget.dispose());
    this._renderers.delete(box);
  }

  /** Render Markdown with the renderer of the notebook (maths included). */
  private async _markdown(box: HTMLElement, host: HTMLElement, text: string): Promise<void> {
    const rendermime = this._panel.content.rendermime;
    const renderer = rendermime.createRenderer('text/markdown');
    this._renderers.set(box, [...(this._renderers.get(box) ?? []), renderer]);
    Widget.attach(renderer, host);
    try {
      await renderer.renderModel(rendermime.createModel({ data: { 'text/markdown': text } }));
    } catch (reason) {
      host.textContent = text;
    }
  }

  private _render(
    node: HTMLElement,
    area: HTMLElement,
    model: ICellModel,
    source: string,
    tests: IChoiceTests | null,
    worth: number | null
  ): void {
    const question = parseQuestion(source)!;
    const options = question.options;
    // the instructor's cell has the solution region, the student's has not
    const instructor = parseChoice(source);
    const chosen = instructor ? instructor.correct : readAnswer(source);
    const showCode = node.dataset.nbgraderChoiceCode === '1';

    let box = area.querySelector(`:scope > .${BOX_CLASS}`) as HTMLElement | null;
    const editing = box?.dataset.editing === '1';
    // a read-only notebook (an exam that was submitted, see exam_submit) cannot be answered any more
    const readOnly = !!this._panel.model?.readOnly;
    const signature = JSON.stringify([question, chosen, instructor !== null, showCode, tests, worth, editing, readOnly]);
    if (box !== null && box.dataset.signature === signature) {
      return;
    }
    if (box === null) {
      box = document.createElement('div');
      box.className = BOX_CLASS;
      // Lumino's keyboard shortcuts of the notebook (d d, a, b, ...) must not
      // fire while the focus is in the box; arrows, tab and typing keep working
      box.addEventListener('keydown', event => event.stopPropagation());
      area.appendChild(box);
    }
    this._disposeRenderers(box);
    box.dataset.signature = signature;
    box.dataset.mode = instructor ? 'instructor' : 'student';
    box.textContent = '';
    node.dataset.nbgraderChoice = '1';
    if (showCode) {
      node.dataset.nbgraderChoiceCode = '1';
    } else {
      delete node.dataset.nbgraderChoiceCode;
    }

    // the question
    const questionHost = document.createElement('div');
    questionHost.className = `${BOX_CLASS}-question jp-RenderedHTMLCommon`;
    if (editing) {
      const textarea = document.createElement('textarea');
      textarea.className = `${BOX_CLASS}-question-editor`;
      textarea.value = question.question;
      textarea.rows = Math.max(3, question.question.split('\n').length + 1);
      textarea.placeholder = 'The question, in Markdown (maths with $...$)';
      const done = document.createElement('button');
      done.type = 'button';
      done.className = `${BOX_CLASS}-button`;
      done.textContent = 'Done';
      const finish = () => {
        box!.dataset.editing = '0';
        if (textarea.value !== question.question) {
          this._change(model, { question: textarea.value });
        }
        this.schedule();
      };
      done.addEventListener('click', event => {
        event.stopPropagation();
        finish();
      });
      textarea.addEventListener('keydown', event => {
        if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
          finish();
        }
      });
      questionHost.append(textarea, done);
      box.appendChild(questionHost);
      window.setTimeout(() => textarea.focus(), 0);
    } else {
      if (question.question.trim() !== '') {
        box.appendChild(questionHost);
        this._markdown(box, questionHost, question.question);
      } else if (instructor) {
        questionHost.classList.add(`${BOX_CLASS}-empty`);
        questionHost.textContent = 'No question text yet.';
        box.appendChild(questionHost);
      }
      if (instructor) {
        const edit = document.createElement('button');
        edit.type = 'button';
        edit.className = `${BOX_CLASS}-button`;
        edit.textContent = question.question.trim() === '' ? 'Write the question' : 'Edit the question';
        edit.addEventListener('click', event => {
          event.stopPropagation();
          box!.dataset.editing = '1';
          this.schedule();
        });
        box.appendChild(edit);
      }
    }

    // the instructor is told what a click does; the student sees the options, and nothing else
    if (instructor) {
      const title = document.createElement('div');
      title.className = `${BOX_CLASS}-title`;
      title.textContent = 'Click the correct option';
      box.appendChild(title);
    }

    const group = document.createElement('div');
    group.setAttribute('role', 'radiogroup');
    group.setAttribute('aria-label', instructor ? 'Click the correct option' : 'Options');
    const name = `nbgrader-choice-${model.id}`;
    options.forEach((text, i) => {
      const label = document.createElement('label');
      label.className = `${BOX_CLASS}-option`;
      if (chosen === i) {
        label.classList.add('nbgrader-mod-chosen');
      }
      const input = document.createElement('input');
      input.type = 'radio';
      input.name = name;
      input.checked = chosen === i;
      input.disabled = readOnly;
      input.addEventListener('change', () => {
        if (this._panel.model?.readOnly) {
          this.schedule();
          return;
        }
        if (!input.checked) {
          return;
        }
        if (instructor) {
          this._change(model, { correct: i });
        } else {
          model.sharedModel.setSource(studentSource(options, i, question.question, question.language));
        }
      });
      const letter = document.createElement('span');
      letter.className = `${BOX_CLASS}-letter`;
      letter.textContent = LETTERS[i];
      const content = document.createElement('span');
      content.className = `${BOX_CLASS}-text`;
      content.textContent = text;
      label.append(input, letter, content);
      if (instructor && chosen === i) {
        const mark = document.createElement('span');
        mark.className = `${BOX_CLASS}-correct`;
        mark.textContent = worth === null ? '✓ correct' : `✓ correct: +${points(worth)}`;
        label.appendChild(mark);
      } else if (instructor && tests !== null && worth !== null && tests.penalty > 0) {
        const mark = document.createElement('span');
        mark.className = `${BOX_CLASS}-wrong`;
        mark.textContent = `−${points(worth * tests.penalty)}`;
        label.appendChild(mark);
      }
      group.appendChild(label);
    });
    box.appendChild(group);

    const code = document.createElement('button');
    code.type = 'button';
    code.className = `${BOX_CLASS}-code`;
    code.textContent = showCode ? 'Hide the code' : 'Show the code';
    code.addEventListener('click', event => {
      event.stopPropagation();
      if (showCode) {
        delete node.dataset.nbgraderChoiceCode;
      } else {
        node.dataset.nbgraderChoiceCode = '1';
      }
      this.schedule();
    });
    box.appendChild(code);
  }

  private _panel: NotebookPanel;
  private _change: (cell: ICellModel, change: IChoiceChange) => void;
  private _renderers = new WeakMap<HTMLElement, Widget[]>();
  private _timer: number | null = null;
  private _retries = 0;
  private _disposed = false;
}
