/*
 * Helpers for the due dates of the assignments: time zone choices and a
 * readable confirmation of the date that has been entered.
 *
 * Plain functions with no dependency on the page, so that they can be tested
 * with Node.
 */

var NUMERIC_TZ = /^([+-])(\d{2})(\d{2})$/;

// The offset (in minutes east of UTC) of a time zone at a given instant (ms).
// The zone is an IANA name or a UTC offset like "+0200".
var timezoneOffsetMinutes = function (instant, timezone) {
    var numeric = NUMERIC_TZ.exec(timezone);
    if (numeric) {
        return (numeric[1] === "-" ? -1 : 1) * (parseInt(numeric[2], 10) * 60 + parseInt(numeric[3], 10));
    }
    var parts = {};
    new Intl.DateTimeFormat("en-US", {
        timeZone: timezone, hourCycle: "h23",
        year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", second: "2-digit"
    }).formatToParts(new Date(instant)).forEach(function (part) {
        parts[part.type] = part.value;
    });
    var asUtc = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute, +parts.second);
    return (asUtc - Math.floor(instant / 1000) * 1000) / 60000;
};

// The instant (ms since the epoch) of a "YYYY-MM-DDTHH:MM" wall-clock time in a
// time zone, or null if it is not a valid date.
var localToInstant = function (local, timezone) {
    var m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(local || "");
    if (!m) {
        return null;
    }
    var guess = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
    var offset = timezoneOffsetMinutes(guess, timezone);
    var instant = guess - offset * 60000;
    // near a change of summer time the offset at that instant may differ
    var offset2 = timezoneOffsetMinutes(instant, timezone);
    if (offset2 !== offset) {
        instant = guess - offset2 * 60000;
    }
    return instant;
};

// "in 3 days", "in 5 hours", "2 days ago", ...
var describeDistance = function (instant, now) {
    var minutes = Math.round((instant - now) / 60000);
    var abs = Math.abs(minutes);
    var text;
    if (abs < 90) {
        text = abs + (abs === 1 ? " minute" : " minutes");
    } else if (abs < 36 * 60) {
        var hours = Math.round(abs / 60);
        text = hours + (hours === 1 ? " hour" : " hours");
    } else {
        var days = Math.round(abs / 1440);
        text = days + " days";
    }
    return minutes >= 0 ? "in " + text : text + " ago";
};

// A readable confirmation of an entered due date, such as
// "Due Mon, 8 Dec 2026, 23:59 CET (in 7 days)".
var describeDuedate = function (local, timezone, now) {
    if (!local) {
        return "No due date: submissions will never be late.";
    }
    try {
        var instant = localToInstant(local, timezone);
        if (instant === null) {
            return "";
        }
        var tz = NUMERIC_TZ.test(timezone) ? "UTC" : timezone;
        var shift = NUMERIC_TZ.test(timezone) ? timezoneOffsetMinutes(instant, timezone) * 60000 : 0;
        var text = new Intl.DateTimeFormat("en-GB", {
            timeZone: tz, weekday: "short", day: "numeric", month: "short", year: "numeric",
            hour: "2-digit", minute: "2-digit", hourCycle: "h23",
            timeZoneName: NUMERIC_TZ.test(timezone) ? undefined : "short"
        }).format(new Date(instant + shift));
        if (NUMERIC_TZ.test(timezone)) {
            text += " UTC" + timezone.slice(0, 3) + ":" + timezone.slice(3);
        }
        return "Due " + text + " (" + describeDistance(instant, now === undefined ? Date.now() : now) + ")";
    } catch (e) {
        return "Unknown time zone: " + timezone;
    }
};

// The time zones to choose from: the one of the server first, then UTC, then all
// the others (from Intl.supportedValuesOf, if the browser has it).
var timezoneChoices = function (serverTimezone, supported) {
    var choices = [];
    var add = function (name) {
        if (name && choices.indexOf(name) === -1) {
            choices.push(name);
        }
    };
    add(serverTimezone);
    add("UTC");
    (supported || []).slice().sort().forEach(add);
    return choices;
};

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        timezoneOffsetMinutes: timezoneOffsetMinutes,
        localToInstant: localToInstant,
        describeDistance: describeDistance,
        describeDuedate: describeDuedate,
        timezoneChoices: timezoneChoices
    };
}
