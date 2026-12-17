// The "Course settings" dialog of the Manage Assignments page: every option set in the configuration of the
// course, with its value and what it does (from /formgrader/api/course_settings).
var showCourseSettings = function () {
    $.get(base_url + "/formgrader/api/course_settings").done(function (response) {
        response = typeof response === "string" ? JSON.parse(response) : response;
        var body = $("<div/>").addClass("nbg-settings");
        var intro = $("<p/>");
        if (response.files.length) {
            intro.append("Read from ");
            _.each(response.files, function (file, i) {
                if (i > 0) { intro.append(i === response.files.length - 1 ? " and " : ", "); }
                intro.append($("<code/>").text(file));
            });
            intro.append(". To change a setting, edit that file (or use this page: the settings marked ")
                .append($("<span/>").addClass("label label-info").text("set here"))
                .append(" were chosen in the Getting started guide or the dialog of an assignment, and are in a block at the end of nbgrader_config.py).");
        } else {
            intro.text("There is no nbgrader_config.py: nbgrader uses its defaults. The Getting started guide writes one when you choose how students get the assignments.");
        }
        body.append(intro);
        if (response.sections.length === 0 && response.files.length) {
            body.append($("<p/>").text("The configuration sets nothing: nbgrader uses its defaults."));
        }
        _.each(response.sections, function (section) {
            var box = $("<div/>").addClass("nbg-settings-section");
            box.append($("<h4/>").text(section.title)
                .append(" ").append($("<small/>").text(section.title === section.name ? "" : section.name)));
            if (section.about) {
                box.append($("<p/>").addClass("nbg-settings-about").text(section.about));
            }
            var table = $("<table/>").addClass("table table-condensed nbg-settings-table")
                .append($("<colgroup/>")
                    .append($("<col/>").addClass("nbg-col-name"))
                    .append($("<col/>").addClass("nbg-col-value"))
                    .append($("<col/>").addClass("nbg-col-help")));
            _.each(section.options, function (option) {
                var name = $("<td/>").addClass("nbg-settings-name").append($("<code/>").text(option.name));
                if (option.set_here) {
                    name.append(" ").append($("<span/>").addClass("label label-info").text("set here"));
                }
                var value = $("<td/>").addClass("nbg-settings-value").append($("<code/>").text(option.value));
                var help = $("<td/>").addClass("nbg-settings-help").text(option.help);
                if (option.default !== null && option.default !== option.value) {
                    var short = option.default.length <= 40;
                    help.append($("<br/>")).append($("<small/>").addClass("text-muted")
                        .text(short ? "Default: " + option.default : "Default: (long, hover to see it)")
                        .attr("title", short ? null : option.default));
                }
                var row = $("<tr/>").append(name).append(value).append(help);
                if (!option.known) { row.addClass("warning"); }
                table.append(row);
            });
            box.append(table);
            body.append(box);
        });
        var modal = createModal("course-settings-modal", "Course settings", body);
        modal.find(".modal-dialog").addClass("modal-lg");
    }).fail(function (xhr) {
        createModal("error-modal", "Error", "The settings could not be read: " + (xhr.statusText || "error"));
    });
};

$(window).on("load", function () {
    $("#course-settings").click(function (event) {
        event.preventDefault();
        showCourseSettings();
    });
});
