/**
 * The Submit button of an exam handed in on paper (see nbgrader/exam_submit.py).
 *
 * Notebooks generated for an exam carry the metadata `nbgrader_submit`
 * (`{algorithm, language}`). Their toolbar gets a Submit button that saves the
 * notebook, asks the server to make the file read-only and to hash it, and
 * shows the hash, to be copied on paper. A read-only file cannot be saved by
 * JupyterLab, so the file stays as it was hashed; the cells are also shown as
 * read-only. The button then shows the hash again, and can unlock the notebook.
 */
import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { Dialog, showDialog } from '@jupyterlab/apputils';
import { URLExt } from '@jupyterlab/coreutils';
import { INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';
import { ServerConnection } from '@jupyterlab/services';
import { Widget } from '@lumino/widgets';

export const EXAM_SUBMIT_PLUGIN_ID = '@jupyter/nbgrader:exam-submit';

export const METADATA_KEY = 'nbgrader_submit';

const UNLOCK_CLASS = 'nbgrader-ExamSubmit-unlock';

/** How the hash functions are called. */
const NAMES: { [algorithm: string]: string } = { md5: 'MD5', sha1: 'SHA-1', sha256: 'SHA-256' };

interface IStatus {
  name: string;
  algorithm: string;
  language: string;
  locked: boolean;
  modified: string;
  hash?: string;
  grouped?: string;
  /** How many characters of the hash the student copies (0: all of it). */
  digits?: number;
  /** The code to copy (the first `digits` characters of the hash), and as it is shown. */
  code?: string;
  code_shown?: string;
}

/** The texts, in the language set by the instructor (ExamSubmit.language). */
const TEXTS: { [language: string]: { [key: string]: string } } = {
  en: {
    submit: 'Submit',
    submitted: 'Submitted ✓',
    tooltip: 'Lock the notebook and get the code to copy on your paper',
    confirmTitle: 'Submit the exam?',
    confirmBody:
      'The notebook is saved and locked: you will not be able to change it any more. You get a code that you copy on the paper you hand in.',
    cancel: 'Cancel',
    doneTitle: 'Exam submitted',
    copy: 'Copy this code on your paper:',
    which: '{algorithm} of the file {name}, saved at {time}.',
    first: 'the first {n} characters of the {algorithm}',
    upload: 'When you are told to, upload this file, as it is: {name}. Do not open it with another program before.',
    close: 'Done',
    unlock: 'Unlock',
    unlockTitle: 'Unlock the notebook?',
    unlockBody:
      'You will be able to change it again, but the code you copied will no longer be valid: you will have to submit it again and copy the new code.',
    unlocked: 'The notebook is unlocked: the code you copied is no longer valid.',
    error: 'The notebook could not be submitted',
    noServer: 'Use the cell at the end of the notebook instead (save the notebook first, then run it).',
    saveFailed: 'The notebook could not be saved, so it was not submitted.'
  },
  ca: {
    submit: 'Entrega',
    submitted: 'Entregat ✓',
    tooltip: 'Bloqueja el quadern i dona el codi que heu de copiar al full',
    confirmTitle: "Voleu entregar l'examen?",
    confirmBody:
      'El quadern es desa i queda bloquejat: ja no el podreu modificar. Obtindreu un codi que heu de copiar al full que lliureu.',
    cancel: 'Cancel·la',
    doneTitle: 'Examen entregat',
    copy: 'Copieu aquest codi al full:',
    which: '{algorithm} del fitxer {name}, desat a les {time}.',
    first: 'els primers {n} caràcters del {algorithm}',
    upload:
      'Quan us ho indiquin, pugeu aquest fitxer tal com està: {name}. No l\'obriu abans amb cap altre programa.',
    close: "D'acord",
    unlock: 'Desbloqueja',
    unlockTitle: 'Voleu desbloquejar el quadern?',
    unlockBody:
      "El podreu tornar a modificar, però el codi que heu copiat deixarà de ser vàlid: l'haureu de tornar a entregar i copiar el codi nou.",
    unlocked: 'El quadern està desbloquejat: el codi que heu copiat ja no és vàlid.',
    error: "No s'ha pogut entregar el quadern",
    noServer: 'Feu servir la cel·la del final del quadern (deseu-lo primer i després executeu-la).',
    saveFailed: "No s'ha pogut desar el quadern: no s'ha entregat."
  },
  es: {
    submit: 'Entregar',
    submitted: 'Entregado ✓',
    tooltip: 'Bloquea el cuaderno y da el código que debe copiar en la hoja',
    confirmTitle: '¿Entregar el examen?',
    confirmBody:
      'El cuaderno se guarda y queda bloqueado: ya no podrá modificarlo. Obtendrá un código que debe copiar en la hoja que entregue.',
    cancel: 'Cancelar',
    doneTitle: 'Examen entregado',
    copy: 'Copie este código en la hoja:',
    which: '{algorithm} del fichero {name}, guardado a las {time}.',
    first: 'los primeros {n} caracteres del {algorithm}',
    upload: 'Cuando se lo indiquen, suba este fichero tal como está: {name}. No lo abra antes con ningún otro programa.',
    close: 'De acuerdo',
    unlock: 'Desbloquear',
    unlockTitle: '¿Desbloquear el cuaderno?',
    unlockBody:
      'Podrá volver a modificarlo, pero el código que ha copiado dejará de ser válido: tendrá que volver a entregarlo y copiar el código nuevo.',
    unlocked: 'El cuaderno está desbloqueado: el código que ha copiado ya no es válido.',
    error: 'No se ha podido entregar el cuaderno',
    noServer: 'Use la celda del final del cuaderno (guárdelo primero y después ejecútela).',
    saveFailed: 'No se ha podido guardar el cuaderno: no se ha entregado.'
  }
};

function fill(text: string, values: { [key: string]: string }): string {
  return text.replace(/\{(\w+)\}/g, (all, key) => (key in values ? values[key] : all));
}

/** Ask the server (nbgrader's student server extension). */
async function request(path: string, action: 'status' | 'submit' | 'unlock'): Promise<IStatus> {
  const settings = ServerConnection.makeSettings();
  const url = URLExt.join(settings.baseUrl, 'nbgrader', 'exam_submit');
  const response = await ServerConnection.makeRequest(
    url,
    { method: 'POST', body: JSON.stringify({ path, action }) },
    settings
  );
  if (!response.ok) {
    let reason = response.statusText;
    try {
      const data = await response.json();
      reason = data.message || data.reason || reason;
    } catch {
      // not JSON
    }
    const error = new Error(reason) as Error & { status?: number };
    error.status = response.status;
    throw error;
  }
  return (await response.json()) as IStatus;
}

/** The hash, large and in groups of four characters. */
function hashNode(status: IStatus, texts: { [key: string]: string }, extra?: string): Widget {
  const node = document.createElement('div');
  node.className = 'nbgrader-ExamSubmit-dialog';
  const copy = document.createElement('p');
  copy.textContent = texts.copy;
  const hash = document.createElement('div');
  hash.className = 'nbgrader-ExamSubmit-hash';
  // in lines of four groups of four characters: easier to copy, and to check (a short code as it is)
  const groups = (status.code_shown ?? status.grouped ?? status.hash ?? '').split(' ');
  for (let i = 0; i < groups.length; i += 4) {
    const line = document.createElement('div');
    line.textContent = groups.slice(i, i + 4).join(' ');
    hash.appendChild(line);
  }
  const which = document.createElement('p');
  which.className = 'nbgrader-ExamSubmit-which';
  const time = (status.modified || '').split(' ')[1] ?? status.modified;
  const name = NAMES[status.algorithm] ?? status.algorithm.toUpperCase();
  const algorithm = status.digits ? fill(texts.first, { n: String(status.digits), algorithm: name }) : name;
  // (the sentence starts with it)
  const kind = algorithm.charAt(0).toUpperCase() + algorithm.slice(1);
  which.textContent = fill(texts.which, { algorithm: kind, name: status.name, time });
  const upload = document.createElement('p');
  upload.textContent = fill(texts.upload, { name: status.name });
  node.append(copy, hash, which, upload);
  if (extra) {
    const p = document.createElement('p');
    p.textContent = extra;
    node.appendChild(p);
  }
  return new Widget({ node });
}

/** The button, and the state of one notebook. */
class SubmitButton extends Widget {
  private _panel: NotebookPanel;
  private _status: IStatus | null = null;
  private _busy = false;
  private _button: HTMLButtonElement;

  constructor(panel: NotebookPanel) {
    super();
    this._panel = panel;
    this.addClass('nbgrader-ExamSubmit');
    this._button = document.createElement('button');
    this._button.type = 'button';
    this._button.className = 'nbgrader-ExamSubmit-button';
    this._button.addEventListener('click', () => void this._onClick());
    this.node.appendChild(this._button);
    this._render();
    panel.model?.cells.changed.connect(() => this._applyLock(), this);
    void this._refresh();
  }

  private get _settings(): { algorithm: string; language: string } {
    const meta = (this._panel.model?.getMetadata(METADATA_KEY) as any) ?? {};
    return { algorithm: meta.algorithm ?? 'md5', language: meta.language ?? 'en' };
  }

  private get _texts(): { [key: string]: string } {
    return TEXTS[this._settings.language] ?? TEXTS.en;
  }

  private get _locked(): boolean {
    if (this._status) {
      return this._status.locked;
    }
    // without the server extension, a read-only file is taken as submitted
    return this._panel.context.contentsModel?.writable === false;
  }

  private _render(): void {
    const texts = this._texts;
    this._button.textContent = this._locked ? texts.submitted : texts.submit;
    this._button.title = texts.tooltip;
    this._button.disabled = this._busy;
    this._button.classList.toggle('nbgrader-mod-submitted', this._locked);
  }

  /** Show the cells as read-only while the notebook is locked (the file cannot be saved anyway). */
  private _applyLock(): void {
    const locked = this._locked;
    const panel = this._panel;
    if (panel.isDisposed || !panel.model) {
      return;
    }
    panel.content.widgets.forEach(cell => {
      cell.readOnly = locked;
    });
    panel.model.readOnly = locked;
    panel.node.classList.toggle('nbgrader-mod-examSubmitted', locked);
  }

  private async _refresh(): Promise<void> {
    try {
      this._status = await request(this._panel.context.path, 'status');
    } catch {
      this._status = null;
    }
    this._render();
    this._applyLock();
  }

  private async _onClick(): Promise<void> {
    if (this._busy) {
      return;
    }
    this._busy = true;
    this._render();
    try {
      if (this._locked) {
        await this._showSubmitted();
      } else {
        await this._submit();
      }
    } finally {
      this._busy = false;
      this._render();
    }
  }

  private async _submit(): Promise<void> {
    const texts = this._texts;
    const answer = await showDialog({
      title: texts.confirmTitle,
      body: texts.confirmBody,
      buttons: [Dialog.cancelButton({ label: texts.cancel }), Dialog.warnButton({ label: texts.submit })]
    });
    if (!answer.button.accept) {
      return;
    }
    const context = this._panel.context;
    try {
      await context.save();
    } catch (reason) {
      await showDialog({ title: texts.error, body: texts.saveFailed, buttons: [Dialog.okButton()] });
      return;
    }
    let status: IStatus;
    try {
      status = await request(context.path, 'submit');
    } catch (reason: any) {
      const body = reason?.status === 404 ? texts.noServer : `${reason?.message ?? reason}. ${texts.noServer}`;
      await showDialog({ title: texts.error, body, buttons: [Dialog.okButton()] });
      return;
    }
    this._status = status;
    // read the file again: JupyterLab learns that it is read-only, and stops saving it
    await context.revert();
    this._render();
    this._applyLock();
    await showDialog({
      title: texts.doneTitle,
      body: hashNode(status, texts),
      buttons: [Dialog.okButton({ label: texts.close })]
    });
  }

  private async _showSubmitted(): Promise<void> {
    const texts = this._texts;
    try {
      this._status = await request(this._panel.context.path, 'status');
    } catch (reason: any) {
      await showDialog({ title: texts.error, body: `${reason?.message ?? reason}`, buttons: [Dialog.okButton()] });
      return;
    }
    if (!this._status.locked) {
      this._render();
      this._applyLock();
      return;
    }
    const answer = await showDialog({
      title: texts.doneTitle,
      body: hashNode(this._status, texts),
      buttons: [
        Dialog.createButton({ label: texts.unlock, accept: false, displayType: 'warn', className: UNLOCK_CLASS }),
        Dialog.okButton({ label: texts.close })
      ]
    });
    // (Escape gives a cancel button of its own, without the class)
    if (!answer.button.className.includes(UNLOCK_CLASS)) {
      return;
    }
    const sure = await showDialog({
      title: texts.unlockTitle,
      body: texts.unlockBody,
      buttons: [Dialog.cancelButton({ label: texts.cancel }), Dialog.warnButton({ label: texts.unlock })]
    });
    if (!sure.button.accept) {
      return;
    }
    this._status = await request(this._panel.context.path, 'unlock');
    // read the file again: JupyterLab learns that it can save it again
    await this._panel.context.revert();
    this._render();
    this._applyLock();
    await showDialog({ title: texts.unlock, body: texts.unlocked, buttons: [Dialog.okButton()] });
  }
}

/**
 * The plugin: a Submit button in the toolbar of the notebooks of an exam.
 */
export const examSubmitExtension: JupyterFrontEndPlugin<void> = {
  id: EXAM_SUBMIT_PLUGIN_ID,
  autoStart: true,
  requires: [INotebookTracker],
  activate: (app: JupyterFrontEnd, tracker: INotebookTracker) => {
    tracker.widgetAdded.connect((_, panel) => {
      void panel.context.ready.then(() => {
        if (panel.isDisposed || !panel.model || !panel.model.getMetadata(METADATA_KEY)) {
          return;
        }
        const button = new SubmitButton(panel);
        // first: the toolbar moves the last items into its "..." menu when it is full (as it is once the file is
        // read-only, when JupyterLab adds a label of its own)
        panel.toolbar.insertItem(0, 'nbgrader-exam-submit', button);
        panel.disposed.connect(() => button.dispose());
      });
    });
    console.debug('JupyterLab extension exam-submit is activated!');
  }
};
