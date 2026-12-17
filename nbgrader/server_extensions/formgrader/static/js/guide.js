// The guide of the "Manage Assignments" page: how the students get the assignments (the distribution
// method: Moodle, the nbgrader exchange, or by hand), and the steps of the workflow, with what is done
// and what comes next. The method is read from and written to /formgrader/api/distribution.
var nbgGuide = (function () {
    var state = null;          // what /formgrader/api/distribution says
    var assignments = null;    // the Backbone collection, once loaded
    var chooserOpen = false;
    var HIDDEN_KEY = "nbgrader-guide-hidden";
    var MESSAGES_KEY = "nbgrader-guide-messages";

    var METHOD_NAMES = {
        moodle: "Moodle",
        exchange: "the nbgrader exchange",
        manual: "by hand"
    };

    var el = function (tag, className, text) {
        var node = $("<" + tag + "/>");
        if (className) { node.addClass(className); }
        if (text !== undefined) { node.text(text); }
        return node;
    };

    var storage = function (kind) {
        try { return window[kind]; } catch (e) { return null; }
    };
    var isHidden = function () {
        var s = storage("localStorage");
        try { return s !== null && s.getItem(HIDDEN_KEY) === "1"; } catch (e) { return false; }
    };
    var setHidden = function (hidden) {
        var s = storage("localStorage");
        try { if (s) { if (hidden) { s.setItem(HIDDEN_KEY, "1"); } else { s.removeItem(HIDDEN_KEY); } } } catch (e) {}
        render();
    };

    // ------------------------------------------------------------------ what has been done
    var list = function () { return assignments ? assignments.models : []; };
    var any = function (test) { return _.some(list(), function (m) { return test(m); }); };
    var atLeast = function (stage) {
        var index = ASSIGNMENT_STAGES.indexOf(stage);
        return any(function (m) { return ASSIGNMENT_STAGES.indexOf(m.get("stage")) >= index; });
    };

    // the first assignment with something to do, and what
    var nextAction = function () {
        for (var i = 0; i < views.length; i++) {
            var view = views[i];
            var step = NEXT_STEPS[view.model.get("next_step")];
            if (step !== undefined) {
                return {view: view, step: step};
            }
        }
        return null;
    };

    var runAction = function (action) {
        if (action.step.method !== undefined) {
            action.view[action.step.method]();
        } else {
            window.location = base_url + "/formgrader/" + action.step.page + "/" + action.view.model.get("name");
        }
    };

    // ------------------------------------------------------------------ the steps
    var steps = function () {
        var method = state ? state.method : null;
        var text = {
            moodle: {
                handout: "Download for Moodle gives the student version: upload it to the assignment in Moodle.",
                collect: "In Moodle, download all the submissions (not in folders) and the grading worksheet, then click Import from Moodle.",
                giveback: "Export to Moodle generates the feedback and gives the grades worksheet and the feedback zip: download them and upload both to Moodle."
            },
            exchange: {
                handout: "Release (the cloud icon) puts the assignment in the students' Assignment List in JupyterLab.",
                collect: "When the students have submitted, Collect brings their submissions in.",
                giveback: "Generate feedback, then Release feedback: the students fetch it from their Assignment List."
            },
            manual: {
                handout: "Give the students the files of release/<assignment>/ (the Preview icon opens that folder), then click Mark as handed out.",
                collect: "Put each student's notebooks in submitted/<student id>/<assignment>/ (or use nbgrader zip_collect).",
                giveback: "Generate feedback writes it to feedback/<student id>/<assignment>/; nbgrader export writes the grades to a CSV file."
            }
        }[method] || {
            handout: "How depends on step 1.",
            collect: "How depends on step 1.",
            giveback: "How depends on step 1."
        };
        return [
            {key: "method", title: "Choose how students get their assignments", done: method !== null},
            {key: "create", title: "Create an assignment", done: list().length > 0,
             text: "Click “Add new assignment…” below the table. Use letters, numbers, - and _ in the name."},
            {key: "write", title: "Write it and generate the student version", done: atLeast("generated"),
             text: "Click the name of the assignment to open its folder; + notebook adds a notebook from a template. " +
                   "In the notebook, the Create assignment button of the toolbar marks the cells. Then press Generate (the cap icon). " +
                   "For an exam handed in on paper, tick Exam in the pencil dialog of the assignment before generating: " +
                   "the students' notebooks get a Submit button that locks them and shows a code to copy on paper."},
            {key: "handout", title: "Hand it out", done: atLeast("released") || atLeast("collected"), text: text.handout},
            {key: "collect", title: "Collect the submissions", done: atLeast("collected"), text: text.collect},
            {key: "grade", title: "Grade", done: atLeast("graded"),
             text: "Click the number of submissions: Autograde all grades them all; then grade by hand, in Manual Grading, what needs it."},
            {key: "giveback", title: "Give the grades and feedback back",
             done: method === "moodle" ? any(function (m) { return m.get("given_back") && m.get("next_step") === null; })
                                       : atLeast("feedback"),
             text: text.giveback}
        ];
    };

    // ------------------------------------------------------------------ choosing the method
    var post = function (data, button, error) {
        button.prop("disabled", true);
        $.ajax({
            type: "POST",
            url: base_url + "/formgrader/api/distribution",
            contentType: "application/json",
            data: JSON.stringify(data)
        }).done(function (response) {
            response = typeof response === "string" ? JSON.parse(response) : response;
            var s = storage("sessionStorage");
            try { if (s && response.messages && response.messages.length) { s.setItem(MESSAGES_KEY, JSON.stringify(response.messages)); } } catch (e) {}
            // the columns, the buttons and the next steps depend on the method
            window.location.reload();
        }).fail(function (xhr) {
            button.prop("disabled", false);
            error.text(xhr.statusText || "The choice could not be saved.").show();
        });
    };

    var option = function (method, title, description, buildForm) {
        var card = el("div", "nbg-option").attr("data-method", method);
        if (state.method === method) { card.addClass("nbg-current"); }
        card.append(el("h4", "", title));
        card.append(el("p", "", description));
        var error = el("p", "nbg-error").hide();
        var form = el("div", "nbg-option-form");
        var button = el("button", "btn btn-primary btn-sm nbg-choose").attr("type", "button");
        var read = buildForm(form, button);
        button.click(function () { post(read(), button, error); });
        card.append(form).append(button).append(error);
        return card;
    };

    var field = function (form, label, input) {
        var row = el("label", "nbg-field");
        row.append(el("span", "", label)).append(input);
        form.append(row);
        return input;
    };

    var chooser = function () {
        var box = el("div", "nbg-chooser");
        box.append(el("p", "nbg-lead",
            "nbgrader prepares the student version and grades the submissions; the files get to the students and back in one of these ways. " +
            "The choice is written in " + (state.config_exists ? "" : "a new ") + "nbgrader_config.py of the course, and can be changed at any time."));
        var cards = el("div", "nbg-options");

        cards.append(option("moodle", "Moodle (Campus Virtual)",
            "You upload the notebook to Moodle, download the submissions and the grading worksheet from it, and upload the grades and the feedback.",
            function (form, button) {
                button.text("Use Moodle");
                var course = $("<input/>").attr("type", "text").addClass("form-control input-sm")
                    .val(state.exchange.course_id || state.course_folder);
                field(form, "Course name", course);
                var language = $("<select/>").addClass("form-control input-sm");
                _.each(state.languages, function (name, code) { language.append($("<option/>").val(code).text(name)); });
                field(form, "Language of the notebooks' header", language);
                var header = null;
                if (!state.config_exists) {
                    form.append(el("p", "nbg-small", "A new course: this writes the configuration, the header of the " +
                        "notebooks (name, last name and NIU), what students get instead of the solutions, and a guide (README.md)."));
                } else if (!state.moodle_header) {
                    header = $("<input/>").attr("type", "checkbox").prop("checked", true);
                    var label = el("label", "nbg-check");
                    label.append(header).append(" Add the header of the notebooks (name, last name and NIU), and a guide. " +
                        "Nothing that exists is replaced.");
                    form.append(label);
                } else {
                    form.append(el("p", "nbg-ok", "The notebooks have the header (name, last name and NIU)."));
                }
                return function () {
                    return {method: "moodle", course_id: course.val(), language: language.val(),
                            header: header ? header.prop("checked") : false};
                };
            }));

        cards.append(option("exchange", "nbgrader exchange (JupyterHub)",
            "Everybody uses the same server: students fetch and submit from the Assignment List of JupyterLab, and you release and collect here.",
            function (form, button) {
                button.text("Use the exchange");
                var ex = state.exchange;
                if (ex.windows) {
                    form.append(el("p", "nbg-error", ex.problem));
                    button.prop("disabled", true);
                    return function () { return {method: "exchange"}; };
                }
                if (ex.usable) {
                    form.append(el("p", "nbg-ok", "Works: folder " + ex.root + ", course “" + ex.course_id + "”."));
                    return function () { return {method: "exchange"}; };
                }
                form.append(el("p", "nbg-warn", ex.problem));
                var course = $("<input/>").attr("type", "text").addClass("form-control input-sm")
                    .val(ex.course_id || state.course_folder);
                var root = $("<input/>").attr("type", "text").addClass("form-control input-sm").val(ex.root);
                var create = $("<input/>").attr("type", "checkbox").prop("checked", true);
                field(form, "Course id", course);
                field(form, "Exchange folder", root);
                var label = el("label", "nbg-check");
                label.append(create).append(" Create the folder if it is missing (writable by everybody)");
                form.append(label);
                return function () {
                    return {method: "exchange", course_id: course.val(), exchange_root: root.val(),
                            create_folder: create.prop("checked")};
                };
            }));

        cards.append(option("manual", "By hand",
            "You hand out the files of release/ yourself (e-mail, a shared drive…) and put the submissions in submitted/. Nothing to set up.",
            function (form, button) {
                button.text("Hand out files myself");
                return function () { return {method: "manual"}; };
            }));

        box.append(cards);
        if (state.method !== null) {
            var cancel = el("a", "nbg-link", "Keep " + METHOD_NAMES[state.method]).attr("href", "#");
            cancel.click(function (event) { event.preventDefault(); chooserOpen = false; render(); });
            box.append(cancel);
        }
        return box;
    };

    var methodSummary = function () {
        var box = el("div", "nbg-method");
        var line = el("p");
        line.append("Students get their assignments ").append(el("b", "", METHOD_NAMES[state.method])).append(".");
        if (state.source === "detected") {
            line.append(el("span", "nbg-small", " (detected from the configuration)"));
        }
        var change = el("a", "nbg-link", "Change").attr("href", "#");
        change.click(function (event) { event.preventDefault(); chooserOpen = true; render(); });
        line.append(" ").append(change);
        box.append(line);
        if (state.method === "moodle" && !state.moodle_header) {
            var missing = el("div", "nbg-alert").attr("id", "warning-moodle-header");
            missing.append(el("b", "", "The notebooks have no header. "));
            missing.append(document.createTextNode("With it, each notebook starts with a cell where students write " +
                "their name, last name and NIU, so that every notebook says whose it is. "));
            var add = el("a", "nbg-link", "Add it").attr("href", "#");
            add.click(function (event) { event.preventDefault(); chooserOpen = true; render(); });
            missing.append(add);
            box.append(missing);
        }
        if (state.method === "exchange" && !state.exchange.usable) {
            var warning = el("div", "nbg-alert").attr("id", "warning-exchange");
            warning.append(el("b", "", "The exchange does not work yet. "));
            warning.append(document.createTextNode(state.exchange.problem + " Release and collect are not available until it is fixed. "));
            var fix = el("a", "nbg-link", "Fix it").attr("href", "#");
            fix.click(function (event) { event.preventDefault(); chooserOpen = true; render(); });
            warning.append(fix);
            box.append(warning);
        }
        return box;
    };

    // ------------------------------------------------------------------ the page
    var render = function () {
        var root = $("#setup-guide");
        if (state === null) {
            return;
        }
        $("body").toggleClass("nbg-exchange", state.method === "exchange");
        root.empty();

        // messages of the last choice
        var s = storage("sessionStorage");
        try {
            var saved = s ? s.getItem(MESSAGES_KEY) : null;
            if (saved) {
                _.each(JSON.parse(saved), function (message) { root.append(el("div", "nbg-alert nbg-info", message)); });
                s.removeItem(MESSAGES_KEY);
            }
        } catch (e) {}

        var all = steps();
        var current = _.findIndex(all, function (step) { return !step.done; });
        var action = assignments ? nextAction() : null;
        var needsChoice = state.method === null || chooserOpen;
        var hidden = isHidden() && !needsChoice;

        var head = el("div", "nbg-head");
        head.append(el("h3", "", hidden ? "Guide" : "Getting started"));
        var progress = _.filter(all, function (step) { return step.done; }).length;
        head.append(el("span", "nbg-progress", progress + " of " + all.length + " steps"));
        if (action) {
            var next = el("div", "nbg-next");
            next.append(el("span", "nbg-next-label", "Next:"));
            next.append(el("span", "nbg-next-what", action.view.model.get("name") + " → " + action.step.label));
            var go = el("button", "btn btn-primary btn-xs", action.step.label).attr("type", "button");
            go.click(function () { runAction(action); });
            next.append(go);
            head.append(next);
        }
        if (!needsChoice) {
            var toggle = el("a", "nbg-link nbg-toggle", hidden ? "Show the guide" : "Hide the guide").attr("href", "#");
            toggle.click(function (event) { event.preventDefault(); setHidden(!hidden); });
            head.append(toggle);
        }
        root.append(head);
        if (hidden) {
            return;
        }

        var ol = el("ol", "nbg-steps");
        _.each(all, function (step, i) {
            var li = el("li", "nbg-step").attr("data-step", step.key);
            if (step.done) { li.addClass("nbg-done"); }
            if (i === current) { li.addClass("nbg-current"); }
            var marker = el("span", "nbg-marker", step.done ? "✓" : String(i + 1)).attr("aria-hidden", "true");
            var body = el("div", "nbg-body");
            body.append(el("div", "nbg-title", step.title + (step.done ? " (done)" : "")));
            if (step.key === "method") {
                body.append(needsChoice ? chooser() : methodSummary());
            } else {
                body.append(el("p", "nbg-text", step.text));
                if (step.key === "create" && !step.done) {
                    var add = el("button", "btn btn-primary btn-sm", "Add new assignment…").attr("type", "button");
                    add.click(function () { createAssignmentModal(); });
                    body.append(add);
                }
            }
            li.append(marker).append(body);
            ol.append(li);
        });
        root.append(ol);
    };

    var load = function () {
        $.getJSON(base_url + "/formgrader/api/distribution")
            .done(function (response) { state = response; render(); })
            .fail(function () {
                $("#setup-guide").empty().append(el("div", "nbg-alert", "The guide could not be loaded."));
            });
    };

    $(window).on("load", load);

    return {
        // called by manage_assignments.js once the assignments are loaded
        assignmentsLoaded: function (collection) {
            assignments = collection;
            collection.on("change add remove sync", function () { render(); });
            render();
        },
        render: render
    };
})();
