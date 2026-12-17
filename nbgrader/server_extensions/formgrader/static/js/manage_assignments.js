var getDefaultDuedate = function () {
    var now = new Date();
    now.setDate(now.getDate() + 1);
    var year = now.getFullYear();
    var month = String(now.getMonth() + 1).padStart(2, '0');
    var day = String(now.getDate()).padStart(2, '0');
    return year + '-' + month + '-' + day + 'T00:00';
};

// A <select> with the time zones to choose from; the one of the server is the
// first (and the default).
var createTimezoneSelect = function (className) {
    var supported = (typeof Intl.supportedValuesOf === "function") ? Intl.supportedValuesOf("timeZone") : [];
    var select = $("<select/>").addClass(className);
    timezoneChoices(default_timezone_name || "UTC", supported).forEach(function (name) {
        select.append($("<option/>").val(name).text(name));
    });
    select.val(default_timezone_name || "UTC");
    return select;
};

// A row for a table of a dialog, which shows the due date as it will be saved,
// and keeps it up to date.
var createDuedateConfirmation = function (duedateInput, timezoneSelect) {
    var text = $("<small/>").addClass("duedate-confirmation text-muted");
    var update = function () {
        text.text(describeDuedate(duedateInput.val(), timezoneSelect.val()));
    };
    duedateInput.on("input change focus", update);
    timezoneSelect.on("change", update);
    update();
    return $("<tr/>").append($("<td/>").attr("colspan", 2).append(text));
};

var Assignment = Backbone.Model.extend({
    idAttribute: 'name',
    urlRoot: base_url + "/formgrader/api/assignment"
});

var Assignments = Backbone.Collection.extend({
    model: Assignment,
    url: base_url + "/formgrader/api/assignments"
});

// The stages of an assignment, in order (see nbgrader.apps.api.ASSIGNMENT_STAGES)
var ASSIGNMENT_STAGES = ["draft", "generated", "released", "collected", "autograded", "graded", "feedback"];

// What the "next step" button does: call a method of the view, or go to a page
var NEXT_STEPS = {
    generate: {label: "Generate", method: "assign"},
    release: {label: "Release", method: "release"},
    collect: {label: "Collect submissions", method: "collect"},
    autograde: {label: "Autograde submissions", page: "manage_submissions"},
    grade: {label: "Grade manually", page: "manage_submissions"},
    generate_feedback: {label: "Generate feedback", method: "generate_feedback"},
    release_feedback: {label: "Release feedback", method: "release_feedback"},
    moodle_download: {label: "Download for Moodle", method: "moodleDownload"},
    mark_handed_out: {label: "Mark as handed out", method: "markHandedOut"},
    moodle_import: {label: "Import from Moodle", method: "moodleImport"},
    moodle_export: {label: "Export to Moodle", method: "moodleExport"}
};

var AssignmentUI = Backbone.View.extend({

    events: {},

    initialize: function (options) {
        this.$modal = undefined;
        this.$modal_duedate = undefined;
        this.$modal_timezone = undefined;
        this.$modal_save = undefined;

        this.$name = this.$el.find(".name");
        this.$duedate = this.$el.find(".duedate");
        this.$status = this.$el.find(".status");
        this.$edit = this.$el.find(".edit");
        this.$assign = this.$el.find(".assign");
        this.$preview = this.$el.find(".preview");
        this.$release = this.$el.find(".release");
        this.$collect = this.$el.find(".collect");
        this.$num_submissions = this.$el.find(".num-submissions");
        this.$generate_feedback = this.$el.find(".generate-feedback");
        this.$release_feedback = this.$el.find(".release-feedback");
        this.$next_step = this.$el.find(".next-step");

        this.listenTo(this.model, "change", this.render);
        this.listenTo(this.model, "request", this.animateSaving);
        this.listenTo(this.model, "sync", this.closeModal);

        this.render();
    },

    openModal: function () {
        var body = $("<table/>").addClass("table table-striped form-table");
        var tablebody = $("<tbody/>");
        body.append(tablebody);
        var name = $("<tr/>");
        tablebody.append(name);
        name.append($("<td/>").addClass("align-middle").text("Name"));
        name.append($("<td/>").append($("<input/>")
            .addClass("modal-name")
            .attr("type", "text")
            .attr("disabled", "disabled")));

        var duedate = $("<tr/>");
        tablebody.append(duedate);
        duedate.append($("<td/>").addClass("align-middle").text("Due date (optional)"));
        duedate.append($("<td/>").append($("<input/>").addClass("modal-duedate").attr("type", "datetime-local")));

        var timezone = $("<tr/>");
        tablebody.append(timezone);
        timezone.append($("<td/>").addClass("align-middle").text("Time zone"));
        timezone.append($("<td/>").append(createTimezoneSelect("modal-timezone")));
        tablebody.append(createDuedateConfirmation(duedate.find("input.modal-duedate"), timezone.find("select")));

        // an exam handed in on paper (see nbgrader/exam_submit.py)
        var exam = $("<tr/>");
        tablebody.append(exam);
        exam.append($("<td/>").addClass("align-middle").text("Exam"));
        exam.append($("<td/>").append($("<label/>").addClass("modal-exam-label")
            .append($("<input/>").attr("type", "checkbox").addClass("modal-exam"))
            .append(" Submit button: the students lock the notebook and copy its code (a hash) on paper")
            .append($("<br/>"))
            .append($("<small/>").addClass("text-muted").text(
                "Generate the assignment again after changing this. Students without nbgrader get a cell that " +
                "does the same. Check the codes in the list of submissions."))));

        var examOptions = $("<tr/>").addClass("modal-exam-options");
        tablebody.append(examOptions);
        examOptions.append($("<td/>").addClass("align-middle").text("Code"));
        var hashSelect = $("<select/>").addClass("modal-exam-algorithm form-control input-sm")
            .css({display: "inline-block", width: "auto"})
            .append($("<option/>").val("md5").text("MD5"))
            .append($("<option/>").val("sha1").text("SHA-1"))
            .append($("<option/>").val("sha256").text("SHA-256"));
        var digitsInput = $("<input/>").attr({type: "number", min: 4, max: 32, step: 1})
            .addClass("modal-exam-digits form-control input-sm").css({display: "inline-block", width: "6em"});
        var digitsNote = $("<small/>").addClass("text-muted modal-exam-note");
        examOptions.append($("<td/>")
            .append("the first ").append(digitsInput).append(" characters of the ").append(hashSelect)
            .append($("<br/>")).append(digitsNote));

        var footer = $("<div/>");
        footer.append($("<button/>")
            .addClass("btn btn-primary save")
            .attr("type", "button")
            .text("Save"));
        footer.append($("<button/>")
            .addClass("btn btn-danger")
            .attr("type", "button")
            .attr("data-dismiss", "modal")
            .text("Cancel"));

        this.$modal = createModal("edit-assignment-modal", "Editing " + this.model.get("name"), body, footer);
        this.$modal.find("input.modal-name").val(this.model.get("name"));
        this.$modal_duedate = this.$modal.find("input.modal-duedate");
        this.$modal_duedate.val(this.model.get("duedate_notimezone"));
        if (!this.model.get("duedate_notimezone")) {
            this.$modal_duedate.one('focus', function () {
                if (!$(this).val()) {
                    $(this).val(getDefaultDuedate());
                }
            });
        }
        // the date is shown in the time zone of the server (see NbGraderAPI.get_assignment)
        this.$modal_exam = this.$modal.find("input.modal-exam");
        this.$modal_exam.prop("checked", !!this.model.get("exam_submit"));
        // the hash and the number of characters the students copy (0 from the server: the whole hash)
        this.$modal_exam_algorithm = this.$modal.find("select.modal-exam-algorithm");
        this.$modal_exam_digits = this.$modal.find("input.modal-exam-digits");
        var lengths = {md5: 32, sha1: 40, sha256: 64};
        var algorithm = this.model.get("exam_algorithm") || "md5";
        var digits = this.model.get("exam_submit") ? this.model.get("exam_digits") : 5;
        this.$modal_exam_algorithm.val(algorithm);
        this.$modal_exam_digits.val(digits ? digits : lengths[algorithm]);
        var self = this;
        var syncExam = function () {
            var on = self.$modal_exam.prop("checked");
            var length = lengths[self.$modal_exam_algorithm.val()];
            self.$modal.find("tr.modal-exam-options").toggle(on);
            self.$modal_exam_digits.attr("max", length);
            var n = parseInt(self.$modal_exam_digits.val(), 10);
            if (n > length) {
                self.$modal_exam_digits.val(length);
                n = length;
            }
            self.$modal.find(".modal-exam-note").text(n >= length ?
                "The whole hash: " + length + " characters." :
                "The whole hash has " + length + " characters. Fewer are easier to copy but easier to forge: " +
                "with 5, someone who can compute hashes can make a different file with the same code in seconds, " +
                "so a short code catches changes by mistake, not on purpose.");
        };
        this.$modal_exam.change(syncExam);
        this.$modal_exam_algorithm.change(syncExam);
        this.$modal_exam_digits.on("input change", syncExam);
        syncExam();
        this.$modal_timezone = this.$modal.find("select.modal-timezone");
        this.$modal_timezone.trigger("change");
        this.$modal_save = this.$modal.find("button.save");
        this.$modal_save.click(_.bind(this.save, this));
    },

    // where the assignment is in its workflow, and the next thing to do
    renderNextStep: function () {
        var stage = this.model.get("stage");
        if (stage === undefined || stage === null) {
            return;
        }
        this.$next_step.attr("data-order", ASSIGNMENT_STAGES.indexOf(stage));
        this.$next_step.append($("<span/>").addClass("label label-default stage").text(stage));
        // new notebooks can be added until the assignment is released
        if (stage === "draft" || stage === "generated") {
            this.$next_step.append(" ").append($("<a/>")
                .addClass("btn btn-xs btn-default add-notebook")
                .attr("href", "#")
                .attr("title", "Add a new notebook to this assignment")
                .text("+ notebook")
                .click(_.bind(function (event) {
                    event.preventDefault();
                    this.addNotebook();
                }, this)));
        }
        var next = NEXT_STEPS[this.model.get("next_step")];
        if (next === undefined) {
            return;
        }
        var button = $("<a/>")
            .addClass("btn btn-xs btn-primary next-step-button")
            .attr("href", "#")
            .attr("title", "Next step: " + next.label)
            .text(next.label);
        if (next.method !== undefined) {
            button.click(_.bind(function (event) {
                event.preventDefault();
                this[next.method]();
            }, this));
        } else {
            button.attr("href", base_url + "/formgrader/" + next.page + "/" + this.model.get("name"));
        }
        this.$next_step.append(" ").append(button);
    },

    // the buttons to work with Moodle (FormgradeExtension.moodle): download the generated assignment, import the
    // submissions, export the grades
    renderMoodle: function () {
        if (typeof moodle_enabled === "undefined" || !moodle_enabled || !this.model.get("generated")) {
            return;
        }
        var next = NEXT_STEPS[this.model.get("next_step")];
        var nextMethod = next === undefined ? null : next.method;
        var make = _.bind(function (label, title, method) {
            return $("<a/>")
                .addClass("btn btn-xs btn-default moodle-button")
                .attr("href", "#")
                .attr("title", title)
                .text(label)
                .click(_.bind(function (event) {
                    event.preventDefault();
                    this[method]();
                }, this));
        }, this);
        var group = $("<div/>").addClass("moodle-buttons");
        if (nextMethod !== "moodleDownload") {
            group.append(make("Moodle: download", "Download the student version, to upload it to Moodle", "moodleDownload"));
        }
        if (nextMethod !== "moodleImport") {
            group.append(" ").append(make("Moodle: import", "Import the submissions from the zip and the worksheet downloaded from Moodle", "moodleImport"));
        }
        if (this.model.get("num_submissions") > 0 && nextMethod !== "moodleExport") {
            group.append(" ").append(make("Moodle: export", "Write the grades and the feedback, to upload them to Moodle", "moodleExport"));
        }
        this.$next_step.append(group);
    },

    moodleUrl: function (what) {
        return base_url + "/formgrader/api/moodle/" + encodeURIComponent(this.model.get("name")) + "/" + what;
    },

    // the download is also recorded as handing the assignment out (nbgrader/progress.py): the row and the
    // guide move on to importing the submissions
    moodleDownload: function () {
        window.location = this.moodleUrl("release");
        this.refreshSoon();
    },

    refreshSoon: function () {
        var model = this.model;
        window.setTimeout(function () { model.fetch(); }, 1500);
    },

    // handing out by hand: nbgrader cannot see it, the instructor says so
    markHandedOut: function () {
        var model = this.model;
        $.ajax({
            type: "POST",
            url: base_url + "/formgrader/api/assignment/" + encodeURIComponent(model.get("name")) + "/progress",
            contentType: "application/json",
            data: JSON.stringify({event: "handed_out"})
        }).done(function () { model.fetch(); })
          .fail(function (xhr) { createModal("error-modal", "Error", xhr.statusText || "It could not be recorded."); });
    },

    // choose the zip and the worksheet that were downloaded from Moodle, and collect the submissions
    moodleImport: function () {
        var assignment = this.model.get("name");
        var body = $("<div/>");
        body.append($("<p/>").text(
            "In the assignment of Moodle, download the submissions (\"Download all submissions\", with the option " +
            "to download them in folders switched off) and the grading worksheet, and choose both here."));
        var table = $("<table/>").addClass("table table-condensed");
        var tablebody = $("<tbody/>");
        table.append(tablebody);
        body.append(table);
        var row = function (label, control) {
            return $("<tr/>")
                .append($("<td/>").addClass("align-middle").text(label))
                .append($("<td/>").append(control));
        };
        tablebody.append(row("Zip of the submissions", $("<input/>").addClass("moodle-zip form-control")
            .attr("type", "file").attr("accept", ".zip")));
        tablebody.append(row("Grading worksheet (CSV)", $("<input/>").addClass("moodle-csv form-control")
            .attr("type", "file").attr("accept", ".csv")));
        tablebody.append(row("Time of the submissions", $("<select/>").addClass("moodle-timestamps form-control")
            .append($("<option/>").val("none").text("Not used: nothing is late"))
            .append($("<option/>").val("sheet").text("From the worksheet (late penalties)"))));
        tablebody.append(row("Time zone of the worksheet", $("<input/>").addClass("moodle-timezone form-control")
            .attr("type", "text").val(default_timezone_name || "Europe/Madrid")));
        var error = $("<p/>").addClass("moodle-error text-danger").hide();
        body.append(error);

        var footer = $("<div/>");
        footer.append($("<button/>").addClass("btn btn-primary save").attr("type", "button").text("Import"));
        footer.append($("<button/>").addClass("btn btn-danger").attr("type", "button")
            .attr("data-dismiss", "modal").text("Cancel"));
        var modal = createModal("moodle-import-modal", "Import the submissions of '" + assignment + "' from Moodle", body, footer);
        var button = modal.find("button.save");
        var url = this.moodleUrl("import");
        var self = this;
        button.click(function () {
            var zip = modal.find("input.moodle-zip")[0].files[0];
            var csv = modal.find("input.moodle-csv")[0].files[0];
            if (!zip || !csv) {
                error.text("Choose the zip and the worksheet.").show();
                return;
            }
            var data = new FormData();
            data.append("zip", zip);
            data.append("csv", csv);
            data.append("timestamps", modal.find("select.moodle-timestamps").val());
            data.append("timezone", modal.find("input.moodle-timezone").val());
            error.hide();
            button.prop("disabled", true).text("Please wait...");
            $.ajax({type: "POST", url: url, data: data, processData: false, contentType: false})
                .done(function (response) {
                    response = typeof response === "string" ? JSON.parse(response) : response;
                    modal.one("hidden.bs.modal", function () {
                        self.model.fetch();
                        if (response["success"]) {
                            createLogModal("success-modal", "Success",
                                "Collected the submissions of '" + assignment + "' from Moodle. " +
                                "The next step is to autograde them.", response["log"]);
                        } else {
                            createLogModal("error-modal", "Error",
                                "The submissions of '" + assignment + "' could not be collected:",
                                response["log"], response["error"]);
                        }
                    });
                    modal.modal("hide");
                })
                .fail(function (xhr) {
                    button.prop("disabled", false).text("Import");
                    error.text(xhr.statusText || "The files could not be imported.").show();
                });
        });
    },

    // write the grades and the feedback for Moodle, and offer them for download
    moodleExport: function () {
        var assignment = this.model.get("name");
        var self = this;
        this.clear();
        this.$name.text("Please wait...");
        $.post(this.moodleUrl("export"))
            .done(function (response) {
                response = typeof response === "string" ? JSON.parse(response) : response;
                self.render();
                if (!response["success"]) {
                    createLogModal("error-modal", "Error",
                        "The grades of '" + assignment + "' could not be exported:",
                        response["log"], response["error"]);
                    return;
                }
                var modal = createLogModal("success-modal", "Success",
                    "The grades and the feedback of '" + assignment + "' are ready. Upload the worksheet as " +
                    "\"Upload grading worksheet\" and the zip as \"Upload multiple feedback files in a zip\":",
                    response["log"]);
                var list = $("<ul/>").addClass("moodle-downloads");
                _.each(response["files"], function (file) {
                    // downloading them is recorded as giving the grades back (nbgrader/progress.py)
                    list.append($("<li/>").append($("<a/>")
                        .attr("href", self.moodleUrl("download/" + file.kind))
                        .text(file.name + " (" + Math.max(1, Math.round(file.size / 1024)) + " KB)")
                        .click(function () { self.refreshSoon(); })));
                });
                modal.find(".modal-body").prepend(list);
            })
            .fail(function () {
                self.render();
                createModal("error-modal", "Error", "The grades could not be exported.");
            });
    },

    // create a new notebook in the source folder of the assignment. This is a
    // dialog of our own: the formgrader runs in a sandboxed iframe of JupyterLab
    // where window.prompt and window.confirm are silently ignored.
    addNotebook: function () {
        var assignment = this.model.get("name");

        var body = $("<div/>");
        var table = $("<table/>").addClass("table table-condensed");
        var tablebody = $("<tbody/>");
        table.append(tablebody);
        body.append(table);

        var namerow = $("<tr/>");
        namerow.append($("<td/>").addClass("align-middle").text("Name"));
        namerow.append($("<td/>").append($("<input/>")
            .addClass("modal-notebook-name form-control")
            .attr("type", "text")
            .attr("placeholder", "letters, numbers, - and _")
            .val("problem1")));
        tablebody.append(namerow);

        // the templates and the kernels come from the server (nbgrader.starter.TEMPLATE_CHOICES)
        var template_select = $("<select/>").addClass("modal-notebook-template form-control")
            .append($("<option/>").val("starter").text("Example (one cell of each kind)"));
        var templaterow = $("<tr/>");
        templaterow.append($("<td/>").addClass("align-middle").text("Start from"));
        templaterow.append($("<td/>").append(template_select));
        tablebody.append(templaterow);

        var kernel_select = $("<select/>").addClass("modal-notebook-kernel form-control")
            .append($("<option/>").val("").text("Python 3"));
        var kernel_note = $("<small/>").addClass("form-text text-muted modal-notebook-kernel-note");
        var kernelrow = $("<tr/>");
        kernelrow.append($("<td/>").addClass("align-middle").text("Kernel"));
        kernelrow.append($("<td/>").append(kernel_select).append(kernel_note));
        tablebody.append(kernelrow);

        var templates = {};
        var chosen_kernel = "";
        var sync_kernel = function () {
            var template = templates[template_select.val()];
            var fixed = template ? template.kernel : null;
            if (fixed === null || fixed === undefined) {
                kernel_select.prop("disabled", false).val(chosen_kernel);
                kernel_note.text("");
            } else {
                kernel_select.prop("disabled", true);
                if (fixed && kernel_select.find("option[value='" + fixed + "']").length) {
                    kernel_select.val(fixed);
                }
                kernel_note.text(fixed ? "This template is written for this kernel." :
                                 "The kernel of the template file.");
            }
        };
        template_select.change(sync_kernel);
        kernel_select.change(function () {
            if (!kernel_select.prop("disabled")) {
                chosen_kernel = kernel_select.val();
            }
        });
        $.get(base_url + "/formgrader/api/notebook_templates").done(function (response) {
            response = typeof response === "string" ? JSON.parse(response) : response;
            template_select.empty();
            var groups = {};
            response.templates.forEach(function (t) {
                templates[t.name] = t;
                if (!groups[t.group]) {
                    groups[t.group] = $("<optgroup/>").attr("label", t.group);
                    template_select.append(groups[t.group]);
                }
                groups[t.group].append($("<option/>").val(t.name).text(t.label));
            });
            kernel_select.empty();
            response.kernels.forEach(function (k) {
                kernel_select.append($("<option/>").val(k.name)
                    .text(k.display_name + (k.installed ? "" : " (not installed here)")));
            });
            chosen_kernel = response.default_kernel;
            sync_kernel();
        });

        var error = $("<p/>").addClass("modal-notebook-error text-danger").hide();
        body.append(error);

        var footer = $("<div/>");
        footer.append($("<button/>")
            .addClass("btn btn-primary save")
            .attr("type", "button")
            .text("Create"));
        footer.append($("<button/>")
            .addClass("btn btn-danger")
            .attr("type", "button")
            .attr("data-dismiss", "modal")
            .text("Cancel"));

        var modal = createModal("add-notebook-modal", "Add a notebook to " + assignment, body, footer);
        var name_input = modal.find("input.modal-notebook-name");
        var create = modal.find("button.save");
        modal.on("shown.bs.modal", function () {
            name_input.focus().select();
        });

        var fail = function (message) {
            error.text(message).show();
            create.prop("disabled", false);
        };
        var submit = function () {
            var name = name_input.val().trim();
            if (name === "") {
                fail("Please give the notebook a name.");
                return;
            }
            error.hide();
            create.prop("disabled", true);
            $.ajax({
                type: "POST",
                url: base_url + "/formgrader/api/assignment/" + encodeURIComponent(assignment) + "/notebook",
                contentType: "application/json",
                data: JSON.stringify({
                    "name": name,
                    "template": template_select.val(),
                    "kernel": kernel_select.prop("disabled") ? "" : kernel_select.val()
                })
            }).done(function (response) {
                response = typeof response === "string" ? JSON.parse(response) : response;
                modal.one("hidden.bs.modal", function () {
                    var link = $("<a/>").text("Open it")
                        .map(linkTo("notebook", url_prefix + "/" + response["path"]));
                    var done = $("<p/>").text("Created " + response["path"] + ". ").append(link);
                    createModal("success-modal", "Notebook created", done);
                });
                modal.modal("hide");
            }).fail(function (xhr) {
                // the server explains what is wrong in the reason phrase
                fail(xhr.statusText || "The notebook could not be created.");
            });
        };
        create.click(submit);
        name_input.keydown(function (event) {
            if (event.which === 13) {
                event.preventDefault();
                submit();
            }
        });
    },

    // text for the icon buttons, which have none
    addTooltips: function () {
        var tips = [
            [this.$edit, "a", "Edit the assignment metadata (due date)"],
            [this.$assign, "a", "Generate the student version"],
            [this.$preview, "a", "Preview the student version"],
            [this.$release, "a:has(.glyphicon-cloud-upload)", "Release to students"],
            [this.$release, "a:has(.glyphicon-remove)", "Unrelease (remove from the exchange)"],
            [this.$collect, "a", "Collect the submissions"],
            [this.$generate_feedback, "a", "Generate feedback"],
            [this.$release_feedback, "a", "Release feedback to students"]
        ];
        _.each(tips, function (tip) {
            tip[0].find(tip[1]).attr("title", tip[2]);
        });
    },

    clear: function () {
        this.$name.empty();
        this.$duedate.empty();
        this.$status.empty();
        this.$edit.empty();
        this.$assign.empty();
        this.$preview.empty();
        this.$release.empty();
        this.$collect.empty();
        this.$num_submissions.empty();
        this.$generate_feedback.empty();
        this.$release_feedback.empty();
        this.$next_step.empty();
    },

    render: function () {
        this.clear();
        this.renderNextStep();
        this.renderMoodle();
        this.addTooltips();

        // assignment name
        var name = this.model.get("name")
        this.$name.attr("data-order", name);

        this.$name.append($("<a/>")
            .text(name)
            .map(linkTo("directory", url_prefix + "/" + this.model.get("source_path")))
        );

        // duedate
        var duedate = this.model.get("duedate");
        var display_duedate = this.model.get("display_duedate");
        if (duedate === null) {
            duedate = "None";
            display_duedate = "None";
        }
        this.$duedate.attr("data-order", duedate);
        this.$duedate.text(display_duedate);

        // status
        var status = this.model.get("status");
        if (status === "draft") {
            this.$status.attr("data-order", "draft");
            this.$status.append($("<span/>").addClass("label label-info").text("draft"));
        } else if (status === "released") {
            this.$status.attr("data-order", "released");
            this.$status.append($("<span/>").addClass("label label-success").text("released"));
        }
        if (this.model.get("exam_submit")) {
            this.$status.append(" ").append($("<span/>").addClass("label label-warning exam-label")
                .attr("title", "Exam: the students' notebooks have the Submit button (lock and copy the code on paper)")
                .text("exam"));
            this.$status.find(".exam-label").attr("title",
                "Exam: the students' notebooks have the Submit button; they copy " +
                (this.model.get("exam_digits") ? "the first " + this.model.get("exam_digits") + " characters of the " : "the ") +
                ({md5: "MD5", sha1: "SHA-1", sha256: "SHA-256"}[this.model.get("exam_algorithm")] || "MD5") +
                " of the file on paper");
        }

        // edit metadata
        this.$edit.append($("<a/>")
            .attr("href", "#")
            .click(_.bind(this.openModal, this))
            .append($("<span/>")
                .addClass("glyphicon glyphicon-pencil")
                .attr("aria-hidden", "true")
            )
        );

        // generate student version
        this.$assign.append($("<a/>")
            .attr("href", "#")
            .click(_.bind(this.assign, this))
            .append($("<span/>")
                .addClass("glyphicon glyphicon-education")
                .attr("aria-hidden", "true")
            )
        );

        // preview student version
        var release_path = this.model.get("release_path");
        if (release_path) {
            this.$preview.append($("<a/>")
                .map(linkTo("directory", url_prefix + "/" + release_path))
                .append($("<span/>")
                    .addClass("glyphicon glyphicon-search")
                    .attr("aria-hidden", "true")
                )
            );
        }

        // release
        var releaseable = this.model.get("releaseable");
        if (release_path && releaseable) {
            if (status === "draft") {
                this.$release.append($("<a/>")
                    .attr("href", "#")
                    .click(_.bind(this.release, this))
                    .append($("<span/>")
                        .addClass("glyphicon glyphicon-cloud-upload")
                        .attr("aria-hidden", "true")
                    )
                );
            } else {
                this.$release.append($("<a/>")
                    .attr("href", "#")
                    .click(_.bind(this.unrelease, this))
                    .append($("<span/>")
                        .addClass("glyphicon glyphicon-remove")
                        .attr("aria-hidden", "true")
                    )
                );
            }
        }

        // collect
        if (release_path && releaseable) {
            if (status === "released") {
                this.$collect.append($("<a/>")
                    .attr("href", "#")
                    .click(_.bind(this.collect, this))
                    .append($("<span/>")
                        .addClass("glyphicon glyphicon-cloud-download")
                        .attr("aria-hidden", "true")
                    )
                );
            }
        }

        // number of submissions
        var num_submissions = this.model.get("num_submissions");
        this.$num_submissions.attr("data-order", num_submissions);
        if (num_submissions === 0) {
            this.$num_submissions.text(0);
        } else {
            this.$num_submissions.append($("<a/>")
                .attr("href", base_url + "/formgrader/manage_submissions/" + this.model.get("name"))
                .text(num_submissions)
            );
        }

        // generate feedback
        if (num_submissions > 0) {
            this.$generate_feedback.append($("<a/>")
                .attr("href", "#")
                .click(_.bind(this.generate_feedback, this))
                .append($("<span/>")
                    .addClass("glyphicon glyphicon-comment")
                    .attr("aria-hidden", "true")
                )
            );
        }

        //  feedback
        if (num_submissions > 0) {
            this.$release_feedback.append($("<a/>")
                .attr("href", "#")
                .click(_.bind(this.release_feedback, this))
                .append($("<span/>")
                    .addClass("glyphicon glyphicon-envelope")
                    .attr("aria-hidden", "true")
                )
            );
        }

    },

    assign: function () {
        this.clear();
        this.$name.text("Please wait...");
        $.post(base_url + "/formgrader/api/assignment/" + this.model.get("name") + "/assign")
            .done(_.bind(this.assign_success, this))
            .fail(_.bind(this.assign_failure, this));
    },

    assign_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully created the student version of '" + this.model.get("name") + "':",
                response["log"],
                undefined,
                response["summary"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error creating the student version of '" + this.model.get("name") + "':",
                response["log"],
                response["error"]);
        }
    },

    assign_failure: function (response) {
        this.model.fetch();
        createModal(
            "error-modal",
            "Error",
            "There was an error creating the student version of '" + this.model.get("name") + "'.");
    },

    unrelease: function () {
        this.clear();
        this.$name.text("Please wait...");
        $.post(base_url + "/formgrader/api/assignment/" + this.model.get("name") + "/unrelease")
            .done(_.bind(this.unrelease_success, this))
            .fail(_.bind(this.unrelease_failure, this));
    },

    unrelease_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully unreleased '" + this.model.get("name") + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error unreleasing '" + this.model.get("name") + "':",
                response["log"],
                response["error"]);
        }
    },

    unrelease_failure: function () {
        this.model.fetch();
        createModal(
            "error-modal",
            "Error",
            "There was an error unreleasing '" + this.model.get("name") + "'.");
    },

    release: function () {
        this.clear();
        this.$name.text("Please wait...");
        $.post(base_url + "/formgrader/api/assignment/" + this.model.get("name") + "/release")
            .done(_.bind(this.release_success, this))
            .fail(_.bind(this.release_failure, this));
    },

    release_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully released '" + this.model.get("name") + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error releasing '" + this.model.get("name") + "':",
                response["log"],
                response["error"]);
        }
    },

    release_failure: function () {
        this.model.fetch();
        createModal(
            "error-modal",
            "Error",
            "There was an error releasing '" + this.model.get("name") + "'.");
    },

    collect: function () {
        this.clear();
        this.$name.text("Please wait...");
        $.post(base_url + "/formgrader/api/assignment/" + this.model.get("name") + "/collect")
            .done(_.bind(this.collect_success, this))
            .fail(_.bind(this.collect_failure, this));
    },

    collect_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully collected submissions of '" + this.model.get("name") + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error collecting '" + this.model.get("name") + "':",
                response["log"],
                response["error"]);
        }
    },

    collect_failure: function () {
        this.model.fetch();
        createModal(
            "error-modal",
            "Error",
            "There was an error collecting submissions of '" + this.model.get("name") + "'.");
    },

    save: function () {
        var duedate = this.$modal_duedate.val();
        var timezone = this.$modal_timezone.val();
        if (duedate === "") {
            duedate = null;
            timezone = null;
        }
        var lengths = {md5: 32, sha1: 40, sha256: 64};
        var algorithm = this.$modal_exam_algorithm.val();
        var digits = parseInt(this.$modal_exam_digits.val(), 10);
        if (isNaN(digits) || digits >= lengths[algorithm]) {
            digits = 0;   // the whole hash
        } else if (digits < 4) {
            digits = 4;
        }
        this.model.save({"duedate_notimezone": duedate, "duedate_timezone": timezone,
                         "exam_submit": this.$modal_exam.prop("checked"),
                         "exam_algorithm": algorithm, "exam_digits": digits});
    },

    animateSaving: function () {
        if (this.$modal_save) {
            this.$modal_save.text("Saving...");
        }
    },

    generate_feedback: function () {
        this.clear();
        this.$name.text("Please wait...");
        $.post(base_url + "/formgrader/api/assignment/" + this.model.get("name") + "/generate_feedback")
            .done(_.bind(this.generate_feedback_success, this))
            .fail(_.bind(this.generate_feedback_failure, this));
    },

    generate_feedback_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully generated feedback of '" + this.model.get("name") + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error generating feedback of '" + this.model.get("name") + "':",
                response["log"],
                response["error"]);
        }
    },

    generate_feedback_failure: function () {
        this.model.fetch();
        createModal(
            "error-modal",
            "Error",
            "There was an error generating feedback of '" + this.model.get("name") + "'.");
    },

    release_feedback: function () {
        this.clear();
        this.$name.text("Please wait...");
        $.post(base_url + "/formgrader/api/assignment/" + this.model.get("name") + "/release_feedback")
            .done(_.bind(this.release_feedback_success, this))
            .fail(_.bind(this.release_feedback_failure, this));
    },

    release_feedback_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully released feedback of '" + this.model.get("name") + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error releasing feedback of '" + this.model.get("name") + "':",
                response["log"],
                response["error"]);
        }
    },

    release_feedback_failure: function () {
        this.model.fetch();
        createModal(
            "error-modal",
            "Error",
            "There was an error releasing feedback of '" + this.model.get("name") + "'.");
    },

    closeModal: function () {
        if (this.$modal) {
            this.$modal.modal('hide')
            this.$modal = undefined;
            this.$modal_duedate = undefined;
            this.$modal_timezone = undefined;
            this.$modal_exam = undefined;
            this.$modal_exam_algorithm = undefined;
            this.$modal_exam_digits = undefined;
            this.$modal_save = undefined;
        }

        this.render();
    },
});

var insertRow = function (table) {
    var row = $("<tr/>");
    row.append($("<td/>").addClass("name"));
    row.append($("<td/>").addClass("text-center duedate"));
    row.append($("<td/>").addClass("text-center status"));
    row.append($("<td/>").addClass("text-center edit"));
    row.append($("<td/>").addClass("text-center assign"));
    row.append($("<td/>").addClass("text-center preview"));
    row.append($("<td/>").addClass("text-center release col-exchange"));
    row.append($("<td/>").addClass("text-center collect col-exchange"));
    row.append($("<td/>").addClass("text-center num-submissions"));
    row.append($("<td/>").addClass("text-center generate-feedback"));
    row.append($("<td/>").addClass("text-center release-feedback col-exchange"));
    row.append($("<td/>").addClass("text-center next-step"));
    table.append(row)
    return row;
};

var createAssignmentModal = function () {
    var modal;
    var showError = function (message) {
        var err = $("#create-error");
        err.text(message);
        err.show();
    };

    var createAssignment = function () {
        var name = modal.find(".name").val().trim();
        var duedate = modal.find(".duedate").val();
        var timezone = modal.find(".timezone").val();
        if (duedate === "") {
            duedate = null;
            timezone = null;
        }
        if (timezone == "") {
            timezone = null;
        }
        if (name === "") {
            showError("Please enter a name for the assignment.");
            return;
        }
        if (!/^[A-Za-z0-9_-]+$/.test(name)) {
            showError("Assignment names may only contain letters, numbers, hyphens and underscores.");
            return;
        }
        if (models.get(name) !== undefined) {
            showError("An assignment named '" + name + "' already exists.");
            return;
        }
        $("#create-error").hide();

        var model = new Assignment({
            "name": name,
            "duedate_notimezone": duedate,
            "duedate_timezone": timezone,
        }, {
            "collection": models
        });

        // POST only creates: it fails instead of changing an existing assignment
        model.save(null, {
            type: "POST",
            success: function () {
                models.add(model);
                var tbl = $("#main-table");
                var row = insertRow(tbl);
                var view = new AssignmentUI({
                    "model": model,
                    "el": row
                });
                views.push(view);
                tbl.parent().DataTable().row.add(row).draw();
                modal.modal('hide');
            },
            error: function (model, xhr) {
                showError(xhr.statusText || "The assignment could not be created.");
            }
        });
    };

    var body = $("<p/>")
    body.append($("<p id='create-error' class='alert alert-danger' style='display: none'/>"));
    var table = $("<table/>").addClass("table table-striped form-table");
    var tablebody = $("<tbody/>");
    body.append(table.append(tablebody));
    var name = $("<tr/>");
    tablebody.append(name);
    name.append($("<td/>").addClass("align-middle").text("Name"));
    name.append($("<td/>").append($("<input/>").addClass("name").attr("type", "text").attr("size", "31")));

    var duedate = $("<tr/>");
    tablebody.append(duedate);
    duedate.append($("<td/>").addClass("align-middle").text("Due date (optional)"));
    duedate.append($("<td/>").append($("<input/>").addClass("duedate").attr("type", "datetime-local")));

    var timezone = $("<tr/>");
    tablebody.append(timezone);
    timezone.append($("<td/>").addClass("align-middle").text("Time zone"));
    timezone.append($("<td/>").append(createTimezoneSelect("timezone")));
    tablebody.append(createDuedateConfirmation(duedate.find("input.duedate"), timezone.find("select")));

    var footer = $("<div/>");
    footer.append($("<button/>")
        .addClass("btn btn-primary save")
        .attr("type", "button")
        .click(createAssignment)
        .text("Save"));
    footer.append($("<button/>")
        .addClass("btn btn-danger")
        .attr("type", "button")
        .attr("data-dismiss", "modal")
        .text("Cancel"));

    modal = createModal("add-assignment-modal", "Add New Assignment", body, footer);

    // Default to tomorrow-at-midnight on first interaction
    modal.find(".duedate").one('focus', function () {
        if (!$(this).val()) {
            $(this).val(getDefaultDuedate());
        }
    });
    // the time zone of the server is already selected
};

var loadAssignments = function () {
    var tbl = $("#main-table");

    models = new Assignments();
    views = [];
    models.loaded = false;
    models.fetch({
        success: function () {
            tbl.empty();
            models.each(function (model) {
                var view = new AssignmentUI({
                    "model": model,
                    "el": insertRow(tbl)
                });
                views.push(view);
            });
            insertDataTable(tbl.parent());
            models.loaded = true;
            if (typeof nbgGuide !== "undefined") {
                nbgGuide.assignmentsLoaded(models);
            }
        }
    });
};

var models = undefined;
var views = [];

$(window).on('load', function () {
    loadAssignments();
});
