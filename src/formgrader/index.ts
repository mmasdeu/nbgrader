import { JupyterFrontEnd } from '@jupyterlab/application';

import { IFrame } from '@jupyterlab/apputils';

export class FormgraderWidget extends IFrame {

    app: JupyterFrontEnd;

    constructor(app: JupyterFrontEnd, url:string) {
      super();
      this.referrerPolicy = 'strict-origin-when-cross-origin';
      // allow-downloads: "Moodle: download", the exported grades and feedback, the CSV of codes are downloads,
      // which a sandboxed frame silently drops without it; allow-popups: links that open a new tab
      this.sandbox = ['allow-scripts', 'allow-same-origin', 'allow-forms', 'allow-downloads', 'allow-popups'];

      this.node.id = "formgrader-iframe"
      this.app = app;

      this.url = url;

      var this_widget = this;

      window.addEventListener('message', function (event) {
        this_widget.on_message(event);
      });

    }

    private on_message(event:MessageEvent){
      var contentWindow = this.node.querySelector('iframe').contentWindow;
      if (contentWindow === event.source){
        var data = JSON.parse(event.data);
        this.app.commands.execute(data.command, data.arguments);
      }
    }
};
