var Submission = Backbone.Model.extend({
    idAttribute: 'student',
    urlRoot: base_url + "/formgrader/api/submission/" + assignment_id
});

var Submissions = Backbone.Collection.extend({
    model: Submission,
    url: base_url + "/formgrader/api/submissions/" + assignment_id
});

var SubmissionUI = Backbone.View.extend({

    events: {},

    initialize: function () {
        this.$student_name = this.$el.find(".student-name");
        this.$student_id = this.$el.find(".student-id");
        this.$timestamp = this.$el.find(".timestamp");
        this.$status = this.$el.find(".status");
        this.$score = this.$el.find(".score");
        this.$autograde = this.$el.find(".autograde");
        this.$generate_feedback = this.$el.find(".generate-feedback");
        this.$release_feedback = this.$el.find(".release-feedback");

        this.listenTo(this.model, "sync", this.render);

        this.render();
    },

    clear: function () {
        this.$student_name.empty();
        this.$student_id.empty();
        this.$timestamp.empty();
        this.$status.empty();
        this.$score.empty();
        this.$autograde.empty();
        this.$generate_feedback.empty();
        this.$release_feedback.empty();
    },

    render: function () {
        this.clear();

        var student = this.model.get("student");
        var assignment = this.model.get("name");

        // student name
        var last_name = this.model.get("last_name");
        var first_name = this.model.get("first_name");
        if (last_name === null) last_name = "None";
        if (first_name === null) first_name = "None";
        var name = last_name + ", " + first_name;
        this.$student_name.attr("data-order", name);
        if (this.model.get("autograded")) {
            this.$student_name.append($("<a/>")
                .attr("href", base_url + "/formgrader/manage_students/" + student + "/" + assignment)
                .text(name));
        } else {
            this.$student_name.text(name);
        }

        // student id
        this.$student_id.attr("data-order", student);
        this.$student_id.text(student);

        // timestamp
        var timestamp = this.model.get("timestamp");
        var display_timestamp = this.model.get("display_timestamp");
        if (timestamp === null) {
            timestamp = "None";
            display_timestamp = "None";
        }
        this.$timestamp.attr("data-order", timestamp);
        this.$timestamp.text(display_timestamp);

        // status
        if (!this.model.get("autograded")) {
            this.$status.attr("data-order", 0);
            this.$status.append($("<span/>")
                .addClass("label label-warning")
                .text("needs autograding"));
        } else if (this.model.get("needs_manual_grade")) {
            this.$status.attr("data-order", 1);
            this.$status.append($("<span/>")
                .addClass("label label-info")
                .text("needs manual grading"));
        } else {
            this.$status.attr("data-order", 2);
            this.$status.append($("<span/>")
                .addClass("label label-success")
                .text("graded"));
        }

        // score
        if (this.model.get("autograded")) {
            var score = roundToPrecision(this.model.get("score"), 2);
            var max_score = roundToPrecision(this.model.get("max_score"), 2);
            renderScore(this.$score, this.model);
        } else {
            this.$score.attr("data-order", 0.0);
        }

        // autograde
        this.$autograde.append($("<a/>")
            .attr("href", "#")
            .click(_.bind(this.autograde, this))
            .append($("<span/>")
                .addClass("glyphicon glyphicon-flash")
                .attr("aria-hidden", "true")));

        // generate feedback
        this.$generate_feedback.append($("<a/>")
            .attr("href", "#")
            .click(_.bind(this.generate_feedback, this))
            .append($("<span/>")
                .addClass("glyphicon glyphicon-comment")
                .attr("aria-hidden", "true")));

        // release feedback
        this.$release_feedback.append($("<a/>")
            .attr("href", "#")
            .click(_.bind(this.release_feedback, this))
            .append($("<span/>")
                .addClass("glyphicon glyphicon-envelope")
                .attr("aria-hidden", "true")));
    },

    autograde: function () {
        this.clear();
        this.$student_name.text("Please wait...");
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        $.post(base_url + "/formgrader/api/submission/" + assignment + "/" + student + "/autograde")
            .done(_.bind(this.autograde_success, this))
            .fail(_.bind(this.autograde_failure, this));
    },

    autograde_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully autograded '" + assignment + "' for student '" + student + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error autograding '" + assignment + "' for student '" + student + "':",
                response["log"],
                response["error"]);
        }
    },

    autograde_failure: function (response) {
        this.model.fetch();
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        createModal(
            "error-modal",
            "Error",
            "There was an error autograding '" + assignment + "' for student '" + student + "'.");
    },

    generate_feedback: function () {
        this.clear();
        this.$student_name.text("Please wait...");
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        $.post(base_url + "/formgrader/api/assignment/" + assignment + "/" + student + "/generate_feedback")
            .done(_.bind(this.generate_feedback_success, this))
            .fail(_.bind(this.generate_feedback_failure, this));
    },

    generate_feedback_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully generated feedback for '" + assignment + "' for student '" + student + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error generating feedback for '" + assignment + "' for student '" + student + "':",
                response["log"],
                response["error"]);
        }
    },

    generate_feedback_failure: function (response) {
        this.model.fetch();
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        createModal(
            "error-modal",
            "Error",
            "There was an error generating feedback for '" + assignment + "' for student '" + student + "'.");
    },

    release_feedback: function () {
        this.clear();
        this.$student_name.text("Please wait...");
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        $.post(base_url + "/formgrader/api/assignment/" + assignment + "/" + student + "/release_feedback")
            .done(_.bind(this.release_feedback_success, this))
            .fail(_.bind(this.release_feedback_failure, this));
    },

    release_feedback_success: function (response) {
        this.model.fetch();
        response = JSON.parse(response);
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        if (response["success"]) {
            createLogModal(
                "success-modal",
                "Success",
                "Successfully released feedback for '" + assignment + "' for student '" + student + "'.",
                response["log"]);

        } else {
            createLogModal(
                "error-modal",
                "Error",
                "There was an error releasing feedback for '" + assignment + "' for student '" + student + "':",
                response["log"],
                response["error"]);
        }
    },

    release_feedback_failure: function (response) {
        this.model.fetch();
        var student = this.model.get("student");
        var assignment = this.model.get("name");
        createModal(
            "error-modal",
            "Error",
            "There was an error releasing feedback for '" + assignment + "' for student '" + student + "'.");
    },

});

var insertRow = function (table) {
    var row = $("<tr/>");
    row.append($("<td/>").addClass("student-name"));
    row.append($("<td/>").addClass("text-center student-id"));
    row.append($("<td/>").addClass("text-center timestamp"));
    row.append($("<td/>").addClass("text-center status"));
    row.append($("<td/>").addClass("text-center score"));
    row.append($("<td/>").addClass("text-center autograde"));
    row.append($("<td/>").addClass("text-center generate-feedback"));
    row.append($("<td/>").addClass("text-center release-feedback"));
    table.append(row)
    return row;
};

var loadSubmissions = function () {
    var tbl = $("#main-table");

    models = new Submissions();
    views = [];
    models.loaded = false;
    models.fetch({
        success: function () {
            tbl.empty();
            models.each(function (model) {
                var view = new SubmissionUI({
                    "model": model,
                    "el": insertRow(tbl)
                });
                views.push(view);
            });
            insertDataTable(tbl.parent());
            models.loaded = true;
            updateAutogradeAll();
        }
    });
};

// Autograde the submissions that have not been autograded, one after the other (each is a request of its own, so
// that the server answers in between and nothing times out), showing the progress.
var autogradeAll = function () {
    var assignment = models.length > 0 ? models.at(0).get("name") : "";
    var pending = models.filter(function (model) { return !model.get("autograded"); });
    var button = $("#autograde-all");
    var progress = $("#autograde-progress");
    if (pending.length === 0) {
        progress.text("Everything is autograded already.");
        return;
    }
    var failures = [];
    var done = 0;
    var refreshes = [];
    button.addClass("disabled");
    var finish = function () {
        // wait until the rows have been refreshed, so that the count is right
        progress.text("Updating...");
        $.when.apply($, refreshes).always(function () { show(); });
    };
    var show = function () {
        button.removeClass("disabled");
        progress.text("");
        updateAutogradeAll();
        var ok = done - failures.length;
        if (failures.length === 0) {
            createModal("success-modal", "Success",
                "Autograded " + ok + " submission" + (ok === 1 ? "" : "s") + " of '" + assignment + "'.");
        } else {
            var body = $("<div/>").append($("<p/>").text(
                "Autograded " + ok + " of " + done + " submissions of '" + assignment + "'. These failed:"));
            var list = $("<ul/>");
            _.each(failures, function (failure) {
                list.append($("<li/>").append($("<b/>").text(failure.student + ": "))
                    .append($("<span/>").text(failure.message)));
            });
            body.append(list);
            createModal("error-modal", "Error", body);
        }
    };
    var next = function (index) {
        if (index >= pending.length) {
            finish();
            return;
        }
        var model = pending[index];
        var student = model.get("student");
        progress.text("Autograding " + (index + 1) + " of " + pending.length + ": " + student + "...");
        $.post(base_url + "/formgrader/api/submission/" + assignment + "/" + student + "/autograde")
            .done(function (response) {
                response = typeof response === "string" ? JSON.parse(response) : response;
                done += 1;
                if (!response["success"]) {
                    // the last line of the log or of the traceback tells what went wrong
                    var text = (response["error"] || response["log"] || "").trim().split("\n");
                    failures.push({student: student, message: text[text.length - 1] || "error"});
                }
                refreshes.push(model.fetch());
            })
            .fail(function (xhr) {
                done += 1;
                failures.push({student: student, message: xhr.statusText || "the request failed"});
            })
            .always(function () { next(index + 1); });
    };
    next(0);
};

var updateAutogradeAll = function () {
    var pending = models.filter(function (model) { return !model.get("autograded"); }).length;
    $("#autograde-all").text(pending > 0 ? "Autograde all (" + pending + ")" : "Autograde all");
};

// The hashes of the submitted notebooks, to compare with the codes that the students of an exam copied on paper
// (the Submit button, see nbgrader/exam_submit.py). A code typed in the box finds its submission.
var HASH_NAMES = {md5: "MD5", sha1: "SHA-1", sha256: "SHA-256"};

var showHashes = function () {
    var clean = function (text) { return text.toLowerCase().replace(/[\s:-]/g, ""); };
    $.get(base_url + "/formgrader/api/assignment/" + encodeURIComponent(assignment_id) + "/hashes")
        .done(function (response) {
            response = typeof response === "string" ? JSON.parse(response) : response;
            var rows = response.hashes;
            var body = $("<div/>");
            if (rows.length === 0) {
                body.append($("<p/>").text("There are no submissions yet."));
                createModal("hashes-modal", "Codes of the submissions", body);
                return;
            }
            var length = response.digits || rows[0].hash.length;
            body.append($("<p/>").text(
                "The code of each submitted notebook: " +
                (response.digits ? "the first " + response.digits + " characters of its " : "its ") +
                HASH_NAMES[response.algorithm] + " (in bold; the rest of the hash in grey). Type a code from a " +
                "paper (case and spaces do not matter) to find its submission."));
            var input = $("<input/>").attr("type", "text").addClass("form-control hashes-search")
                .attr("placeholder", "code copied on the paper");
            var result = $("<p/>").addClass("hashes-result");
            body.append(input).append(result);
            var table = $("<table/>").addClass("table table-condensed hashes-table");
            table.append($("<thead/>").append($("<tr/>")
                .append($("<th/>").text("Student"))
                .append($("<th/>").text("ID"))
                .append($("<th/>").text("Notebook"))
                .append($("<th/>").text("Code (" + HASH_NAMES[response.algorithm] + ")"))));
            var tbody = $("<tbody/>");
            rows.forEach(function (row) {
                var name = [row.last_name, row.first_name].filter(Boolean).join(", ");
                tbody.append($("<tr/>").attr("data-hash", row.hash)
                    .append($("<td/>").text(name || "-"))
                    .append($("<td/>").text(row.student))
                    .append($("<td/>").text(row.notebook))
                    .append($("<td/>").append($("<code/>")
                        .append($("<b/>").text(row.code))
                        .append($("<span/>").addClass("text-muted").text(row.hash.slice(row.code.length))))));
            });
            table.append(tbody);
            body.append(table);
            body.append($("<a/>").attr("href", base_url + "/formgrader/api/assignment/" +
                encodeURIComponent(assignment_id) + "/hashes?format=csv").text("Download as CSV"));
            input.on("input", function () {
                var code = clean(input.val());
                tbody.find("tr").removeClass("success danger");
                if (code.length < 4) {
                    result.text("");
                    return;
                }
                var found = tbody.find("tr").filter(function () {
                    return $(this).attr("data-hash").indexOf(code) === 0;
                });
                found.addClass("success");
                if (found.length === 0) {
                    result.removeClass("text-success").addClass("text-danger")
                        .text("No submitted notebook has this code.");
                } else if (found.length === 1 && code.length >= length) {
                    result.removeClass("text-danger").addClass("text-success")
                        .text("It matches: " + found.find("td").eq(0).text() + " (" + found.find("td").eq(1).text() +
                              "), " + found.find("td").eq(2).text() + ".");
                } else {
                    result.removeClass("text-danger text-success")
                        .text(found.length + " notebook(s) start with this code: type more of it.");
                }
            });
            var modal = createModal("hashes-modal", "Codes of the submissions", body);
            modal.on("shown.bs.modal", function () { input.focus(); });
        })
        .fail(function (xhr) {
            createModal("error-modal", "Error", "The codes could not be computed: " + (xhr.statusText || "error"));
        });
};

var models = undefined;
var views = [];
$(window).on('load', function () {
    $("#submission-hashes").click(function (event) {
        event.preventDefault();
        showHashes();
    });
    $("#autograde-all").click(function (event) {
        event.preventDefault();
        if (!$(this).hasClass("disabled")) {
            autogradeAll();
        }
    });
    loadSubmissions();
});
