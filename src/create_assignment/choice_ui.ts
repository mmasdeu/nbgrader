import { ICellModel } from '@jupyterlab/cells';
import { NotebookPanel } from '@jupyterlab/notebook';
import { IDisposable } from '@lumino/disposable';

import { LETTERS, parseChoice, parseOptions, readAnswer, studentSource } from './choice';

const BOX_CLASS = 'nbgrader-ChoiceBox';
const REFRESH_DELAY = 100;

/**
 * Shows the answer cell of a multiple choice question as a list of options
 * that can be clicked, instead of its code, in the notebook of the instructor
 * and in the notebook of the students.
 *
 * The cell stays ordinary code: clicking an option writes it in the cell
 * (`answer = "B"` for a student, the solution and the hidden test for the
 * instructor), and the box is only drawn over the editor, so nothing changes
 * for grading, and without this extension the cell is still editable code.
 * A button under the box shows the code.
 */
export class ChoiceBoxes implements IDisposable {
  /**
   * @param setCorrect Called when the instructor clicks an option: makes it the
   * correct one (in the answer cell and in its tests cell).
   */
  constructor(panel: NotebookPanel, setCorrect: (cell: ICellModel, index: number) => void) {
    this._panel = panel;
    this._setCorrect = setCorrect;
    panel.context.ready.then(() => {
      if (this._disposed || panel.isDisposed || !panel.model) {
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
      const options = parseOptions(source);
      if (options === null) {
        this._remove(node);
        return;
      }
      // the input area is not there while JupyterLab has not drawn the cell yet
      const area = node.querySelector(':scope .jp-InputArea') as HTMLElement | null;
      if (area === null) {
        retry = true;
        return;
      }
      this._render(node, area, model, options, source);
    });
    if (retry && this._retries++ < 20) {
      this.schedule();
    } else if (!retry) {
      this._retries = 0;
    }
  }

  private _remove(node: HTMLElement): void {
    node.querySelector(`:scope .${BOX_CLASS}`)?.remove();
    delete node.dataset.nbgraderChoice;
    delete node.dataset.nbgraderChoiceCode;
  }

  private _render(
    node: HTMLElement,
    area: HTMLElement,
    model: ICellModel,
    options: string[],
    source: string
  ): void {
    // the instructor's cell has the solution region, the student's has not
    const instructor = parseChoice(source);
    const chosen = instructor ? instructor.correct : readAnswer(source);
    const showCode = node.dataset.nbgraderChoiceCode === '1';
    const signature = JSON.stringify([options, chosen, instructor !== null, showCode]);

    let box = area.querySelector(`:scope > .${BOX_CLASS}`) as HTMLElement | null;
    if (box !== null && box.dataset.signature === signature) {
      return;
    }
    if (box === null) {
      box = document.createElement('div');
      box.className = BOX_CLASS;
      // Lumino's keyboard shortcuts of the notebook (d d, a, b, ...) must not
      // fire while the focus is on an option; arrows and tab keep working
      box.addEventListener('keydown', event => event.stopPropagation());
      area.appendChild(box);
    }
    box.dataset.signature = signature;
    box.dataset.mode = instructor ? 'instructor' : 'student';
    box.textContent = '';
    node.dataset.nbgraderChoice = '1';
    if (showCode) {
      node.dataset.nbgraderChoiceCode = '1';
    } else {
      delete node.dataset.nbgraderChoiceCode;
    }

    const title = document.createElement('div');
    title.className = `${BOX_CLASS}-title`;
    title.textContent = instructor
      ? 'Multiple choice question: click the correct option'
      : 'Choose one option';
    box.appendChild(title);

    const group = document.createElement('div');
    group.setAttribute('role', 'radiogroup');
    group.setAttribute('aria-label', title.textContent);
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
      input.addEventListener('change', () => {
        if (!input.checked) {
          return;
        }
        if (instructor) {
          this._setCorrect(model, i);
        } else {
          model.sharedModel.setSource(studentSource(options, i));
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
        mark.textContent = '✓ correct';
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
  private _setCorrect: (cell: ICellModel, index: number) => void;
  private _timer: number | null = null;
  private _retries = 0;
  private _disposed = false;
}
