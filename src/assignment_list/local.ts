/**
 * The Assignment List without the nbgrader exchange: the assignments that the
 * student has in their folder (downloaded from Moodle, or handed out by hand),
 * from `GET /assignments/local` (nbgrader/local_assignments.py).
 */
import { JupyterFrontEnd } from '@jupyterlab/application';
import { PageConfig, URLExt } from '@jupyterlab/coreutils';

import { validate } from '../common/validate';
import { requestAPI } from './assignmentlist';

interface ILocalAssignment {
  path: string;
  name: string;
  folder: string;
  modified: string;
  exam: boolean;
  locked: boolean;
  code?: string;
  algorithm?: string;
}

interface ILocalList {
  root: string;
  is_course: boolean;
  assignments: ILocalAssignment[];
  truncated: boolean;
  /** How the course of this folder hands out the assignments, if its configuration says so. */
  distribution: string;
}

const NAMES: { [algorithm: string]: string } = { md5: 'MD5', sha1: 'SHA-1', sha256: 'SHA-256' };

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    node.textContent = text;
  }
  return node;
}

export class LocalAssignments {
  constructor(container: HTMLElement, app: JupyterFrontEnd) {
    this._container = container;
    this._app = app;
  }

  /** How the course of this folder hands out the assignments ('' if its configuration does not say). */
  async distribution(): Promise<string> {
    try {
      return (await this._fetch()).distribution;
    } catch {
      return '';
    }
  }

  /** Show the list; `note` says why the exchange is not used (if there is something to say). */
  async load(note?: string): Promise<void> {
    const box = this._container;
    box.textContent = '';
    box.append(el('p', 'list_loading', 'Loading, please wait...'));
    let data: ILocalList;
    try {
      data = await this._fetch();
    } catch (reason) {
      box.textContent = '';
      box.append(el('div', 'alert alert-danger', `The assignments could not be listed: ${reason}`));
      return;
    }
    box.textContent = '';
    this._render(data, note);
  }

  private _fetch(): Promise<ILocalList> {
    return requestAPI<ILocalList>('assignments/local');
  }

  private _render(data: ILocalList, note?: string): void {
    const box = this._container;
    const intro = el('div', 'nbgrader-LocalAssignments-intro');
    intro.append(
      el(
        'p',
        '',
        'The assignments in this folder and its subfolders: the notebooks you downloaded from Moodle (or got by ' +
          'hand), not through the nbgrader exchange. Open one to work on it, and Validate checks it. When you are done, Download gives ' +
          'you the file to upload to Moodle. In an exam with a Submit button, submit it from the notebook first: ' +
          'then you upload the file as it is.'
      )
    );
    if (note) {
      intro.append(el('p', 'nbgrader-LocalAssignments-note', note));
    }
    box.append(intro);

    const panel = el('div', 'panel panel-default');
    const count = data.assignments.length;
    panel.append(el('div', 'panel-heading', count === 1 ? '1 assignment' : `${count} assignments`));
    const body = el('div', 'panel-body');
    const list = el('div', 'list_container');
    body.append(list);
    panel.append(body);
    box.append(panel);

    if (data.assignments.length === 0) {
      list.append(
        el(
          'div',
          'list_placeholder',
          'No assignments found. Download the notebook of the assignment from Moodle, put it in this folder ' +
            '(drag it into the file browser), and refresh.'
        )
      );
    }
    let folder: string | null = null;
    for (const item of data.assignments) {
      if (item.folder !== folder) {
        folder = item.folder;
        list.append(el('div', 'nbgrader-LocalAssignments-folder', folder ? `${folder}/` : '(this folder)'));
      }
      list.append(this._row(item));
    }
    if (data.truncated) {
      list.append(el('p', 'nbgrader-LocalAssignments-note', 'There are many folders: not all of them were searched.'));
    }
  }

  private _row(item: ILocalAssignment): HTMLElement {
    const row = el('div', 'list_item nbgrader-LocalAssignments-row');
    const name = el('span', 'nbgrader-LocalAssignments-name');
    const open = el('a', '', item.name);
    open.href = '#';
    open.title = `Open ${item.path}`;
    open.onclick = event => {
      event.preventDefault();
      void this._app.commands.execute('docmanager:open', { path: item.path });
    };
    name.append(open);
    if (item.exam) {
      name.append(' ', el('span', 'nbgrader-LocalAssignments-badge', 'exam'));
    }
    row.append(name);

    const state = el('span', 'nbgrader-LocalAssignments-state');
    if (item.locked && item.code) {
      const name = NAMES[item.algorithm ?? 'md5'] ?? 'code';
      state.append(el('span', 'nbgrader-LocalAssignments-submitted', 'Submitted ✓ '));
      const code = el('code', '', item.code);
      code.title = `The code to copy on paper (${name})`;
      state.append(code);
    } else if (item.locked) {
      state.append(el('span', 'nbgrader-LocalAssignments-submitted', 'Locked (read-only)'));
    } else {
      state.textContent = `Saved ${item.modified}`;
    }
    row.append(state);

    const actions = el('span', 'nbgrader-LocalAssignments-actions');
    const check = el('button', 'btn btn-default btn-xs', 'Validate');
    check.onclick = async () => {
      check.textContent = 'Validating...';
      check.disabled = true;
      try {
        const reply = await requestAPI<any>('assignments/validate', {
          body: JSON.stringify({ path: item.path }),
          method: 'POST'
        });
        const ok = validate(reply);
        check.classList.remove('btn-default', 'btn-success', 'btn-danger');
        check.classList.add(ok ? 'btn-success' : 'btn-danger');
      } catch (reason) {
        console.error('Validate failed', reason);
      }
      check.textContent = 'Validate';
      check.disabled = false;
    };
    const download = el('a', 'btn btn-default btn-xs', 'Download');
    download.href =
      URLExt.join(PageConfig.getBaseUrl(), 'files', URLExt.encodeParts(item.path)) + '?download=1';
    download.title = 'Download the file, to upload it to Moodle';
    download.setAttribute('download', item.name);
    actions.append(check, ' ', download);
    row.append(actions);
    return row;
  }

  private _container: HTMLElement;
  private _app: JupyterFrontEnd;
}
