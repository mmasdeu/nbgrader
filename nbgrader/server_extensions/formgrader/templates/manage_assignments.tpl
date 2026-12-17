{%- extends 'base.tpl' -%}

{%- block head -%}
<script>
var url_prefix = "{{ url_prefix }}";
var default_timezone = "{{ default_timezone }}";
var default_timezone_name = "{{ default_timezone_name }}";
var moodle_enabled = {{ "true" if moodle else "false" }};
</script>

<script src="{{ base_url }}/formgrader/static/js/duedate.js"></script>
<script src="{{ base_url }}/formgrader/static/js/manage_assignments.js"></script>
<script src="{{ base_url }}/formgrader/static/js/guide.js"></script>
<script src="{{ base_url }}/formgrader/static/js/course_settings.js"></script>
<link rel="stylesheet" href="{{ base_url }}/formgrader/static/css/guide.css">
{%- endblock -%}

{%- block title -%}
Manage Assignments
{%- endblock -%}

{%- block sidebar -%}
<li role="presentation" class="active"><a href="{{ base_url }}/formgrader/manage_assignments">Manage Assignments</a></li>
<li role="presentation"><a href="{{ base_url }}/formgrader/gradebook">Manual Grading</a></li>
<li role="presentation"><a href="{{ base_url }}/formgrader/manage_students">Manage Students</a></li>
{%- endblock -%}

{%- block breadcrumbs -%}
<ol class="breadcrumb">
  <li class="active">Assignments</li>
</ol>
{%- endblock -%}

{%- block messages -%}
<!-- the guide: how the students get the assignments, and the steps of the workflow (guide.js) -->
<div id="setup-guide" class="nbg-guide" aria-live="polite">
  <p class="nbg-guide-loading">Loading…</p>
</div>
<!-- the settings of the course, each one explained (course_settings.js) -->
<p class="nbg-settings-row">
  <a href="#" id="course-settings" class="btn btn-default btn-sm" title="The settings of nbgrader_config.py, each one explained">
    <span class="glyphicon glyphicon-cog" aria-hidden="true"></span> Course settings
  </a>
</p>
{%- endblock -%}

{%- block table_header -%}
<tr>
  <th>Name</th>
  <th class="text-center">Due Date</th>
  <th class="text-center">Status</th>
  <th class="text-center no-sort">Edit</th>
  <th class="text-center no-sort">Generate</th>
  <th class="text-center no-sort">Preview</th>
  <th class="text-center no-sort col-exchange">Release</th>
  <th class="text-center no-sort col-exchange">Collect</th>
  <th class="text-center"># Submissions</th>
  <th class="text-center no-sort">Generate Feedback</th>
  <th class="text-center no-sort col-exchange">Release Feedback</th>
  <th class="text-center">Next Step</th>
</tr>
{%- endblock -%}

{%- block table_body -%}
<tr><td colspan="12">Loading, please wait...</td></tr>
{%- endblock -%}

{%- block table_footer -%}
<tr>
  <td colspan="12">
    <span class="glyphicon glyphicon-plus" aria-hidden="true"></span>
    <a href="#" onClick="createAssignmentModal();">Add new assignment...</a>
  </td>
</tr>
{%- endblock -%}
