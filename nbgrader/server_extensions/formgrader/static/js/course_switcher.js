// The course switcher of the formgrader pages (left column): the course that the formgrader shows, and the
// other courses it can open: those found in the folder of Jupyter, the ones opened recently, or any folder
// (/formgrader/api/courses, nbgrader/courses.py). Opening one goes through /formgrader?path=..., which
// makes it the course of the formgrader (for every tab).
var courseSwitcher = (function () {
    var state = null;

    var courseUrl = function (path) {
        return base_url + "/formgrader" + (path === state.root ? "" : "?path=" + encodeURIComponent(path));
    };

    var where = function (course) {
        return course.relative ? course.relative + "/" : "the folder of Jupyter";
    };

    var list = function (title, items) {
        var box = $("<div/>").addClass("course-switcher-group");
        box.append($("<h5/>").text(title));
        var ul = $("<ul/>").addClass("list-unstyled");
        _.each(items, function (course) {
            var li = $("<li/>");
            if (course.path === state.current.path) {
                li.append($("<b/>").text(course.name)).append(" ")
                    .append($("<span/>").addClass("label label-default").text("current"));
            } else {
                li.append($("<a/>").attr("href", courseUrl(course.path)).text(course.name));
            }
            li.append(" ").append($("<small/>").addClass("text-muted").text(where(course)));
            ul.append(li);
        });
        box.append(ul);
        return box;
    };

    var openModal = function () {
        var body = $("<div/>").addClass("course-switcher-modal");
        var found = state.found.slice();
        if (state.current.is_course && !_.some(found, function (c) { return c.path === state.current.path; })) {
            found.unshift(state.current);
        }
        if (found.length) {
            body.append(list("Courses in the folder of Jupyter (" + state.root + ")", found));
        }
        if (state.recent.length) {
            body.append(list("Opened recently", state.recent));
        }
        var other = $("<div/>").addClass("course-switcher-group");
        other.append($("<h5/>").text("Another folder"));
        var input = $("<input/>").attr({type: "text", placeholder: "a folder, relative to the folder of Jupyter"})
            .addClass("form-control input-sm");
        var go = $("<button/>").attr("type", "button").addClass("btn btn-primary btn-sm").text("Open");
        var message = $("<p/>").addClass("text-danger").hide();
        other.append($("<div/>").addClass("input-group")
            .append(input).append($("<span/>").addClass("input-group-btn").append(go)));
        other.append($("<p/>").addClass("help-block").text(
            "A folder that is not a course yet opens with the Getting started guide, which sets it up."));
        other.append(message);
        body.append(other);
        body.append($("<p/>").addClass("text-muted small").text(
            "The formgrader shows one course at a time: switching changes it in every tab where it is open."));
        var open = function () {
            go.prop("disabled", true);
            $.ajax({type: "POST", url: base_url + "/formgrader/api/courses", contentType: "application/json",
                    data: JSON.stringify({path: input.val()})})
                .done(function (course) {
                    course = typeof course === "string" ? JSON.parse(course) : course;
                    window.location = courseUrl(course.path);
                })
                .fail(function (xhr) {
                    go.prop("disabled", false);
                    message.text(xhr.statusText || "The folder cannot be opened.").show();
                });
        };
        go.click(open);
        input.keydown(function (event) { if (event.which === 13) { event.preventDefault(); open(); } });
        createModal("course-switcher-modal", "Switch course", body);
    };

    var render = function () {
        var box = $("#course-switcher").empty();
        if (state === null) { return; }
        var current = state.current;
        box.append($("<div/>").addClass("course-switcher-label").text("Course"));
        if (current.is_course) {
            box.append($("<div/>").addClass("course-switcher-name").text(current.name));
            box.append($("<div/>").addClass("course-switcher-where").text(where(current)));
        } else {
            box.append($("<div/>").addClass("course-switcher-name text-muted").text("not set up yet"));
            box.append($("<div/>").addClass("course-switcher-where").text(where(current)));
        }
        var others = state.found.length + state.recent.length - (current.is_course ? 1 : 0);
        box.append($("<a/>").attr("href", "#").addClass("btn btn-default btn-xs course-switcher-button")
            .text(others > 0 ? "Switch course (" + others + ")" : "Switch course")
            .click(function (event) { event.preventDefault(); openModal(); }));
    };

    $(window).on("load", function () {
        if (!$("#course-switcher").length) { return; }
        $.get(base_url + "/formgrader/api/courses").done(function (response) {
            state = typeof response === "string" ? JSON.parse(response) : response;
            render();
        });
    });

    return {state: function () { return state; }};
})();
