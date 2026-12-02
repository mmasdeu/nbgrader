import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { Dialog, ICommandPalette, MainAreaWidget, showDialog } from '@jupyterlab/apputils';
import { URLExt } from '@jupyterlab/coreutils';
import { INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';
import { ServerConnection } from '@jupyterlab/services';
import { Widget } from '@lumino/widgets';

export const PREVIEW_PLUGIN_ID = '@jupyter/nbgrader:preview-student-version';
export const PREVIEW_COMMAND = 'nbgrader:preview-student-version';

/**
 * The answer of the server to a request for a preview.
 */
export interface IPreviewResponse {
  success: boolean;
  /** The student version of the notebook, as a complete HTML page. */
  html?: string;
  /** Why the preview could not be made (e.g. a missing END SOLUTION). */
  error?: string;
}

/**
 * Shows a (static, read-only) HTML page.
 */
class PreviewWidget extends Widget {
  constructor(html: string) {
    super();
    this.addClass('nbgrader-PreviewWidget');
    const frame = document.createElement('iframe');
    // scripts (the bundled MathJax) may run, but without access to JupyterLab
    // (no allow-same-origin): the page has its own, opaque origin
    frame.setAttribute('sandbox', 'allow-scripts');
    frame.srcdoc = html;
    frame.style.width = '100%';
    frame.style.height = '100%';
    frame.style.border = 'none';
    this.node.style.height = '100%';
    this.node.appendChild(frame);
  }
}

/**
 * Ask the server for the student version of a notebook.
 */
export async function requestPreview(notebook: unknown): Promise<IPreviewResponse> {
  const settings = ServerConnection.makeSettings();
  const url = URLExt.join(settings.baseUrl, 'formgrader', 'api', 'preview_student_version');
  const response = await ServerConnection.makeRequest(
    url,
    { method: 'POST', body: JSON.stringify({ notebook }) },
    settings
  );
  if (!response.ok) {
    return { success: false, error: `${response.status} ${response.statusText}` };
  }
  return (await response.json()) as IPreviewResponse;
}

async function preview(app: JupyterFrontEnd, panel: NotebookPanel): Promise<void> {
  let result: IPreviewResponse;
  try {
    result = await requestPreview(panel.model!.toJSON());
  } catch (reason) {
    result = { success: false, error: String(reason) };
  }
  if (!result.success || result.html === undefined) {
    await showDialog({
      title: 'The student version cannot be generated',
      body: result.error ?? 'Unknown error',
      buttons: [Dialog.okButton()]
    });
    return;
  }
  const content = new PreviewWidget(result.html);
  const main = new MainAreaWidget({ content });
  main.id = `nbgrader-preview-${panel.id}`;
  main.title.label = `Student version: ${panel.title.label}`;
  main.title.closable = true;
  app.shell.add(main, 'main', { mode: 'split-right', ref: panel.id });
  app.shell.activateById(main.id);
}

/**
 * The "Preview as student" command: shows the notebook as
 * `nbgrader generate_assignment` would release it (solutions replaced, hidden
 * tests removed), without leaving the editor.
 */
export const previewExtension: JupyterFrontEndPlugin<void> = {
  id: PREVIEW_PLUGIN_ID,
  autoStart: true,
  requires: [INotebookTracker],
  optional: [ICommandPalette],
  activate: (app: JupyterFrontEnd, tracker: INotebookTracker, palette: ICommandPalette | null) => {
    app.commands.addCommand(PREVIEW_COMMAND, {
      label: 'Preview as Student',
      caption: 'Show the notebook as students will receive it',
      isEnabled: () => !!tracker.currentWidget,
      execute: async () => {
        const panel = tracker.currentWidget;
        if (panel) {
          await preview(app, panel);
        }
      }
    });
    palette?.addItem({ command: PREVIEW_COMMAND, category: 'Nbgrader' });
    app.contextMenu.addItem({
      command: PREVIEW_COMMAND,
      selector: '.jp-Notebook .jp-Cell',
      rank: 103
    });
    console.debug('JupyterLab extension preview-student-version is activated!');
  }
};
