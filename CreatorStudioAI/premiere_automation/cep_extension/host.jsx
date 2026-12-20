/* CreatorStudio AI host-side ExtendScript adapter.
   Premiere Pro 23.x / CEP 11 compatibility test only.
   Read-only: this file does not edit projects or timelines.
   ExtendScript does not provide JSON.stringify() by default, so the bridge
   returns a compact newline-delimited response instead. */

if (!$._CreatorStudioAI) {
    $._CreatorStudioAI = {};
}

$._CreatorStudioAI._safeText = function (value) {
    if (value === null || typeof value === "undefined") {
        return "";
    }
    try {
        return String(value).replace(/[\r\n]/g, " ");
    } catch (textError) {
        return "";
    }
};

$._CreatorStudioAI.getStatus = function () {
    try {
        if (typeof app === "undefined") {
            return "ERROR\nPremiere application object is unavailable.";
        }

        var project = app.project;
        if (!project) {
            return "NO_PROJECT";
        }

        var projectName = "";
        var projectPath = "";
        var activeSequence = "";
        var premiereVersion = "";

        try { projectName = $._CreatorStudioAI._safeText(project.name); } catch (nameError) {}
        try { projectPath = $._CreatorStudioAI._safeText(project.path); } catch (pathError) {}
        try {
            if (project.activeSequence) {
                activeSequence = $._CreatorStudioAI._safeText(project.activeSequence.name);
            }
        } catch (sequenceError) {}
        try { premiereVersion = $._CreatorStudioAI._safeText(app.version); } catch (versionError) {}

        return [
            "OK",
            projectName,
            projectPath,
            activeSequence,
            premiereVersion
        ].join("\n");
    } catch (error) {
        return "ERROR\n" + $._CreatorStudioAI._safeText(error);
    }
};
