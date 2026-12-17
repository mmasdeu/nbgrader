import { JupyterFrontEnd } from '@jupyterlab/application';

import { Widget } from '@lumino/widgets';

import {
  PageConfig
} from '@jupyterlab/coreutils';

import {
  requestAPI,
  CourseList,
  AssignmentList
} from './assignmentlist';
import { LocalAssignments } from './local';

export class AssignmentListWidget extends Widget {

  app: JupyterFrontEnd;

  constructor(app: JupyterFrontEnd) {
    super();
    this.app = app;

    var assignment_html = ([
      '<div id="assignments" class="tab-pane">',
      '  <div id="assignments_toolbar" class="row list_toolbar">',
      '    <div class="col-sm-8 no-padding">',
      '      <span id="assignments_list_info" class="toolbar_info">Released, downloaded, and submitted assignments for course:</span>',
      '      <span id="local_assignments_info" class="toolbar_info" hidden>Assignments in this folder</span>',
      '      <div class="btn-group btn-group-xs" id="course_list_group">',
      '        <button type="button" class="btn btn-default" id="course_list_default">Loading, please wait...</button>',
      '        <button type="button" class="btn btn-default dropdown-toggle" id="course_list_dropdown" data-toggle="dropdown" aria-haspopup="true" aria-expanded="false" disabled="disabled">',
      '          <span class="caret"></span>',
      '          <span class="sr-only">Toggle Dropdown</span>',
      '        </button>',
      '        <ul class="dropdown-menu" id="course_list">',
      '        </ul>',
      '      </div>',
      '    </div>',
      '    <div class="col-sm-4 no-padding tree-buttons">',
      '      <span id="assignments_buttons" class="pull-right toolbar_buttons">',
      '      <button id="refresh_assignments_list" title="Refresh assignments list" class="btn btn-default btn-xs"><i class="fa fa-refresh"></i></button>',
      '      </span>',
      '    </div>',
      '  </div>',
      '  <div class="alert alert-danger version_error">',
      '  </div>',
      '  <div id="local_assignments" hidden></div>',
      '  <div class="panel-group" id="exchange_assignments">',
      '    <div class="panel panel-default">',
      '      <div class="panel-heading">',
      '        Released assignments',
      '      </div>',
      '      <div class="panel-body">',
      '        <div id="released_assignments_list" class="list_container">',
      '          <div id="released_assignments_list_placeholder" class="list_placeholder">',
      '            <div> There are no assignments to fetch. </div>',
      '          </div>',
      '          <div id="released_assignments_list_loading" class="list_loading">',
      '            <div> Loading, please wait... </div>',
      '          </div>',
      '          <div id="released_assignments_list_error" class="list_error">',
      '            <div></div>',
      '          </div>',
      '        </div>',
      '      </div>',
      '    </div>',
      '    <div class="panel panel-default">',
      '      <div class="panel-heading">',
      '        Downloaded assignments',
      '      </div>',
      '      <div class="panel-body">',
      '        <div id="fetched_assignments_list" class="list_container" role="tablist" aria-multiselectable="true">',
      '          <div id="fetched_assignments_list_placeholder" class="list_placeholder">',
      '            <div> There are no downloaded assignments. </div>',
      '          </div>',
      '          <div id="fetched_assignments_list_loading" class="list_loading">',
      '            <div> Loading, please wait... </div>',
      '          </div>',
      '          <div id="fetched_assignments_list_error" class="list_error">',
      '            <div></div>',
      '          </div>',
      '        </div>',
      '      </div>',
      '    </div>',
      '    <div class="panel panel-default">',
      '      <div class="panel-heading">',
      '        Submitted assignments',
      '      </div>',
      '      <div class="panel-body">',
      '        <div id="submitted_assignments_list" class="list_container">',
      '          <div id="submitted_assignments_list_placeholder" class="list_placeholder">',
      '            <div> There are no submitted assignments. </div>',
      '          </div>',
      '          <div id="submitted_assignments_list_loading" class="list_loading">',
      '            <div> Loading, please wait... </div>',
      '          </div>',
      '          <div id="submitted_assignments_list_error" class="list_error">',
      '            <div></div>',
      '          </div>',
      '        </div>',
      '      </div>',
      '    </div>',
      '  </div>   ',
      '  <p class="nbgrader-LocalAssignments-note"><a href="#" id="assignments_view_toggle" hidden></a></p>',
      '</div>'
  ].join('\n'));

    this.node.innerHTML = assignment_html;
    this.node.style.overflowY = 'auto';

    let base_url = PageConfig.getBaseUrl();
    let options = new Map();
    options.set('base_url',base_url);
    var assignment_l = new AssignmentList(this,
      'released_assignments_list',
      'fetched_assignments_list',
      'submitted_assignments_list',
      options,
      this.app);

    // without the exchange (Moodle, or files handed out by hand): the assignments of the folder
    const local = new LocalAssignments(this.node.querySelector('#local_assignments') as HTMLElement, this.app);
    const show = (id: string, visible: boolean) => {
      (this.node.querySelector('#' + id) as HTMLElement).hidden = !visible;
    };
    // which view: the configuration of the course of this folder decides (Moodle or by hand: the folder); without
    // it, the exchange if it has courses; the link at the bottom switches to the other one
    let exchangeFound = false;
    let chosen: 'exchange' | 'local' | null = null;
    const render = (view: 'exchange' | 'local', note?: string) => {
      const exchange = view === 'exchange';
      show('exchange_assignments', exchange);
      show('assignments_list_info', exchange);
      show('course_list_group', exchange);
      show('local_assignments', !exchange);
      show('local_assignments_info', !exchange);
      const toggle = this.node.querySelector('#assignments_view_toggle') as HTMLAnchorElement;
      toggle.hidden = exchange ? false : !exchangeFound;
      toggle.textContent = exchange
        ? 'Show the assignments in this folder (from Moodle, or handed out by hand) instead'
        : 'Show the nbgrader exchange instead';
      toggle.onclick = event => {
        event.preventDefault();
        chosen = exchange ? 'local' : 'exchange';
        render(chosen);
      };
      if (!exchange) {
        void local.load(note);
      }
    };
    const onCourses = async (found: boolean, error?: string) => {
      exchangeFound = found;
      if (chosen !== null) {
        render(chosen);
        return;
      }
      const method = await local.distribution();
      if (!found || method === 'moodle' || method === 'manual') {
        render('local', !found && error ? `(The nbgrader exchange could not be read: ${error})` : undefined);
      } else {
        render('exchange');
      }
    };

    new CourseList(this,
      'course_list',
      'course_list_default',
      'course_list_dropdown',
      'refresh_assignments_list',
      assignment_l,
      options,
      onCourses
    );

    this.checkNbGraderVersion();

  }

  checkNbGraderVersion() {
    var warning = this.node.getElementsByClassName('version_error')[0] as HTMLDivElement;
    warning.hidden=false;
    requestAPI<any>('nbgrader_version?version='+"0.9.6")
    .then(response => {
        if (!response['success']) {
          warning.innerText = response['message'];
          warning.style.display = 'block'
        }
    })
    .catch(reason => {
        console.error(
          `Error on GET /assignment_list/nbgrader_version.\n${reason}`
        );
    });
  }

}
