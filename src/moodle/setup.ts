import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { Dialog, ICommandPalette, showDialog } from '@jupyterlab/apputils';
import { URLExt } from '@jupyterlab/coreutils';
import { ServerConnection } from '@jupyterlab/services';
import { Widget } from '@lumino/widgets';

export const MOODLE_SETUP_PLUGIN_ID = '@jupyter/nbgrader:moodle-setup';
export const MOODLE_SETUP_COMMAND = 'nbgrader:moodle-setup';

/** What is in the folder of the course (`GET /formgrader/api/moodle_setup`). */
export interface ICourseInfo {
  root: string;
  course_id: string;
  config_exists: boolean;
  header_exists: boolean;
  moodle_configured: boolean;
  languages: { [code: string]: string };
}

/** What the dialog asked for. */
export interface ISetupRequest {
  language: string;
  course_id: string;
  force: boolean;
}

const URL_PATH = ['formgrader', 'api', 'moodle_setup'];

async function request(init?: RequestInit): Promise<Response> {
  const settings = ServerConnection.makeSettings();
  return ServerConnection.makeRequest(URLExt.join(settings.baseUrl, ...URL_PATH), init ?? {}, settings);
}

/** The folder of the course and what it has already. */
export async function getCourseInfo(): Promise<ICourseInfo> {
  const response = await request();
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as ICourseInfo;
}

/** Set up the folder of the course; returns the files written, or throws the reason it was refused. */
export async function setUpCourse(options: ISetupRequest): Promise<string[]> {
  const response = await request({ method: 'POST', body: JSON.stringify(options) });
  if (!response.ok) {
    throw new Error(response.statusText || `${response.status}`);
  }
  return ((await response.json()) as { files: string[] }).files;
}

function element<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  text = '',
  className = ''
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

/** The form of the dialog; `read` gives what was chosen. */
export function buildForm(
  info: ICourseInfo,
  message = '',
  previous?: ISetupRequest
): { node: HTMLElement; read: () => ISetupRequest } {
  const node = element('div', '', 'nbgrader-MoodleSetup');
  const where = element('p');
  where.append('The course is the folder where JupyterLab was started, which is where nbgrader looks for its configuration: ');
  where.append(element('code', info.root));
  where.append('.');
  node.append(where);
  node.append(
    element(
      'p',
      'This writes nbgrader_config.py (with the settings of the UAB and the Moodle buttons of the formgrader), ' +
        'source/header.ipynb (the name, last name and NIU of the student, added to every assignment), the folder ' +
        'imports/ and a README.md with the steps. Nothing is deleted.'
    )
  );

  const force = element('input');
  force.type = 'checkbox';
  force.checked = previous?.force ?? false;
  if (info.config_exists || info.header_exists) {
    const existing = [info.config_exists ? 'nbgrader_config.py' : '', info.header_exists ? 'source/header.ipynb' : '']
      .filter(name => name !== '')
      .join(' and ');
    node.append(
      element(
        'p',
        `${existing} exist${info.config_exists && info.header_exists ? '' : 's'} already: nothing is changed ` +
          'unless you tick the box below.',
        'nbgrader-MoodleSetup-warning'
      )
    );
    const label = element('label');
    label.append(force, ' Replace the configuration and the header (the notebooks and everything else are kept)');
    node.append(label);
  }

  const form = element('div', '', 'nbgrader-MoodleSetup-form');
  const language = element('select');
  for (const [code, name] of Object.entries(info.languages)) {
    const option = element('option', name);
    option.value = code;
    language.append(option);
  }
  const course = element('input');
  course.type = 'text';
  course.value = previous?.course_id ?? info.course_id;
  course.maxLength = 64;
  const row = (label: string, control: HTMLElement) => {
    form.append(element('label', label), control);
  };
  if (previous && previous.language in info.languages) {
    language.value = previous.language;
  }
  row('Language of the header and the guide', language);
  row('Name of the course', course);
  node.append(form);

  if (message) {
    node.append(element('p', message, 'nbgrader-MoodleSetup-error'));
  }
  return {
    node,
    read: () => ({ language: language.value, course_id: course.value.trim(), force: force.checked })
  };
}

/**
 * Ask what to do, and set the course up. Returns the files written, or null if it was cancelled.
 */
export async function runSetup(info: ICourseInfo): Promise<string[] | null> {
  let message = '';
  // what was typed is kept when the setup is refused, so that it can be corrected
  let previous: ISetupRequest | undefined;
  for (;;) {
    const form = buildForm(info, message, previous);
    const result = await showDialog({
      title: 'Set up the course for Moodle',
      body: new Widget({ node: form.node }),
      buttons: [Dialog.cancelButton(), Dialog.okButton({ label: 'Set up' })]
    });
    if (!result.button.accept) {
      return null;
    }
    previous = form.read();
    try {
      return await setUpCourse(previous);
    } catch (reason) {
      // ask again, with the reason
      message = reason instanceof Error ? reason.message : String(reason);
    }
  }
}

/**
 * The command "Set up the course for Moodle…": the same as `nbgrader moodle_init`, from the Nbgrader menu.
 */
export const moodleSetupExtension: JupyterFrontEndPlugin<void> = {
  id: MOODLE_SETUP_PLUGIN_ID,
  autoStart: true,
  optional: [ICommandPalette],
  activate: (app: JupyterFrontEnd, palette: ICommandPalette | null) => {
    app.commands.addCommand(MOODLE_SETUP_COMMAND, {
      label: 'Set Up the Course for Moodle…',
      caption: 'Write the configuration, the header and the guide of a course that uses Moodle (the Campus Virtual)',
      execute: async () => {
        let info: ICourseInfo;
        try {
          info = await getCourseInfo();
        } catch (reason) {
          await showDialog({
            title: 'The course cannot be set up',
            body: `nbgrader did not answer (${reason}). Is the nbgrader server extension enabled?`,
            buttons: [Dialog.okButton()]
          });
          return;
        }
        const files = await runSetup(info);
        if (files === null) {
          return;
        }
        const body = element('div');
        body.append(element('p', 'The course is ready. Written:'));
        const list = element('ul');
        files.forEach(name => list.append(element('li', name)));
        body.append(list);
        body.append(
          element(
            'p',
            'Open the formgrader (menu Nbgrader): the buttons "Moodle: download / import / export" are in the ' +
              'Next Step column of each assignment. README.md explains the steps.'
          )
        );
        const open = Dialog.createButton({ label: 'Open the formgrader' });
        const result = await showDialog({
          title: 'Set up the course for Moodle',
          body: new Widget({ node: body }),
          buttons: [Dialog.cancelButton({ label: 'Close' }), open]
        });
        if (result.button.accept && app.commands.hasCommand('nbgrader:open-formgrader')) {
          await app.commands.execute('nbgrader:open-formgrader');
        }
      }
    });
    palette?.addItem({ command: MOODLE_SETUP_COMMAND, category: 'nbgrader' });
    console.debug('JupyterLab extension moodle-setup is activated!');
  }
};
