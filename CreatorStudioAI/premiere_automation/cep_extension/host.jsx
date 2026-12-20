/* CreatorStudio AI host-side ExtendScript adapter.
   Premiere Pro 23.x / CEP 11 compatibility.
   All project-changing operations require an explicit panel action.
   ExtendScript does not provide JSON.stringify() by default. */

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

        var isAutoSave = projectPath.toLowerCase().indexOf("auto-save") !== -1;

        return [
            "OK",
            projectName,
            projectPath,
            activeSequence,
            premiereVersion,
            isAutoSave ? "1" : "0"
        ].join("\n");
    } catch (error) {
        return "ERROR\n" + $._CreatorStudioAI._safeText(error);
    }
};

/* Opens a native multi-select file dialog and imports selected media to
   the active project's root bin. It never places clips on a sequence. */
$._CreatorStudioAI.importMedia = function () {
    try {
        if (typeof app === "undefined" || !app.project) {
            return "ERROR\nNo active Premiere project is open.";
        }

        var project = app.project;
        var currentPath = "";
        try { currentPath = $._CreatorStudioAI._safeText(project.path); } catch (pathError) {}

        if (currentPath.toLowerCase().indexOf("auto-save") !== -1) {
            return "SAVE_COPY_FIRST";
        }

        var selected = File.openDialog(
            "Select source media to import into the active Premiere project",
            undefined,
            true
        );

        if (selected === null || typeof selected === "undefined") {
            return "CANCELLED";
        }

        var selectedFiles = (selected instanceof Array) ? selected : [selected];
        var importPaths = [];
        var allowedMedia = /\.(mp4|mov|mxf|avi|mkv|webm|mp3|wav|m4a|aac|aif|aiff|flac|jpg|jpeg|png|tif|tiff|gif|psd|bmp)$/i;

        for (var i = 0; i < selectedFiles.length; i++) {
            try {
                var selectedFile = new File(selectedFiles[i].fsName);
                if (selectedFile.exists && allowedMedia.test(selectedFile.name)) {
                    importPaths.push(selectedFile.fsName);
                }
            } catch (fileError) {}
        }

        if (importPaths.length === 0) {
            return "NO_SUPPORTED_FILES";
        }

        var importResult = project.importFiles(
            importPaths,
            false,
            project.rootItem,
            false
        );

        if (importResult === true || importResult === 0) {
            return "IMPORTED\n" + importPaths.length;
        }

        return "ERROR\nPremiere did not confirm the media import. Check the Project panel and try again.";
    } catch (error) {
        return "ERROR\n" + $._CreatorStudioAI._safeText(error);
    }
};
