var createModal = function (id, title, body, footer) {
    var modal = $("<div/>")
        .addClass("modal")
        .addClass("fade")
        .attr("id", id)
        .attr("role", "dialog")

    var dialog = $("<div/>").addClass("modal-dialog");
    modal.append(dialog);

    var content = $("<div/>").addClass("modal-content");
    dialog.append(content);

    var header = $("<div/>").addClass("modal-header");
    content.append(header);
    header.append($("<button/>")
        .addClass("close")
        .attr("data-dismiss", "modal")
        .attr("aria-label", "Close")
        .append($("<span/>")
            .attr("aria-hidden", "true")
            .html("&times;")));
    header.append($("<h4/>")
        .addClass("modal-title")
        .text(title));

    content.append($("<div/>").addClass("modal-body").append(body));

    if (!footer) {
        footer = $("<div/>");
        footer.append($("<button/>")
            .addClass("btn btn-primary close")
            .attr("type", "button")
            .attr("data-dismiss", "modal")
            .text("OK"));
    }
    content.append($("<div/>").addClass("modal-footer").append(footer));

    // remove the modal on close
    modal.on("hidden.bs.modal", function () {
        modal.remove();
    });

    $("body").append(modal);
    modal.modal();
    return modal;
};

// Show the score of a submission in a table cell: "score / max", or, when the
// submission is late and has a penalty, "final / max" with a label that says
// how much was subtracted (the model has "score", "late_submission_penalty" and
// "final_score", see NbGraderAPI).
var renderScore = function ($cell, model) {
    var score = roundToPrecision(model.get("score"), 2);
    var max_score = roundToPrecision(model.get("max_score"), 2);
    var penalty = roundToPrecision(model.get("late_submission_penalty") || 0, 2);
    var final_score = penalty > 0 ? roundToPrecision(model.get("final_score"), 2) : score;
    $cell.attr("data-order", max_score === 0 ? 0.0 : final_score / max_score);
    $cell.text(final_score + " / " + max_score);
    if (penalty > 0) {
        $cell.append(" ").append($("<span/>")
            .addClass("label label-warning late-penalty")
            .attr("title", score + " \u2212 " + penalty + " (late) = " + final_score)
            .text("late \u2212" + penalty));
    }
};

var roundPoints = function (x) {
    return Math.round(x * 100) / 100;
};

// A table summarising the graded content of an assignment (see
// NbGraderAPI.get_assignment_summary): one row per notebook, and a total.
var createSummaryTable = function (summary) {
    var table = $("<table/>").addClass("table table-condensed table-striped summary-table");
    var head = $("<tr/>");
    ["Notebook", "Tests / manual cells", "Tasks", "Hidden tests", "Autograded", "Manual", "Tasks pts", "Total"]
        .forEach(function (title) { head.append($("<th/>").text(title)); });
    table.append($("<thead/>").append(head));
    var body = $("<tbody/>");
    var addRow = function (name, n, bold) {
        var row = $("<tr/>");
        [name, n.grade_cells, n.task_cells, n.hidden_test_regions, roundPoints(n.code_points),
         roundPoints(n.written_points), roundPoints(n.task_points), roundPoints(n.max_score)]
            .forEach(function (value) {
                var cell = $("<td/>").text(value);
                row.append(bold ? cell.css("font-weight", "bold") : cell);
            });
        body.append(row);
    };
    summary.notebooks.forEach(function (n) { addRow(n.name, n, false); });
    if (summary.notebooks.length > 1) {
        addRow("Total", summary.total, true);
    }
    return table.append(body);
};

var createLogModal = function (id, title, message, log, error, summary) {
    var body = $("<div>");
    body.append($("<p/>").text(message));

    if (summary && summary.notebooks && summary.notebooks.length > 0) {
        body.append(createSummaryTable(summary));
    }

    if (log) {
        var log_panel = $("<div/>").addClass("panel panel-warning");
        log_panel.append($("<div/>").addClass("panel-heading").text("Log Output"));
        log_panel.append($("<div/>")
            .addClass("panel-body")
            .append($("<pre/>").text(log)));
        body.append(log_panel);
    }

    if (error) {
        var err_panel = $("<div/>").addClass("panel panel-danger");
        err_panel.append($("<div/>").addClass("panel-heading").text("Traceback"));
        err_panel.append($("<div/>")
            .addClass("panel-body")
            .append($("<pre/>").text(error)));
        body.append(err_panel);
    }

    return createModal(id, title, body);
};

var roundToPrecision = function (num, precision) {
    var factor = Math.pow(10, precision);
    return Math.round(num * factor) / factor;
};

var insertDataTable = function (tbl) {
    tbl.DataTable({
        info: false,
        paging: false,
        saveState: true,
        columnDefs: [{
            "targets": "no-sort",
            "orderable": false
        }]
    });
};

var linkTo = function (type, path) {
    /*
     * Connect a link in the appropriate manner for the context.
     * - If we're in the outermost frame, assume notebook and use an href.
     * - If we're in an iframe, assume lab and send a message.
     */
    if (window === window.top) {
        var prefix = {
            notebook: "/notebooks/",
            file: "/edit/",
            directory: "/tree/"
        }[type];

        return (_, el) => {
            return $(el)
                .attr("href", prefix + path)
                .attr("target", "_blank")[0];
        };
    } else {
        var command = {
            notebook: "docmanager:open",
            file: "docmanager:open",
            directory: "filebrowser:go-to-path",
        }[type];

        return (_, el) => {
            return $(el)
                .attr("href", "#")
                .click(() => {
                    window.parent.postMessage(
                        JSON.stringify({
                            "command": command,
                            "arguments": {"path": path}
                        }),
                        "*"
                    );
                })[0];
        }
    }
}
