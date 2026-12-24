/* CreatorStudio AI host-side ExtendScript adapter.
   Premiere Pro 23.x / CEP 11 compatibility.
   Project changes occur only after an explicit user action in the panel.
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

/* Opens a native multi-select dialog and imports selected source media
   into the active project's root bin. Does not place clips on a timeline. */
$._CreatorStudioAI.importMedia = function () {
    try {
        if (typeof app === "undefined" || !app.project) {
            return "ERROR\nNo active Premiere project is open.";
        }

        var project = app.project;
        var currentPath = "";
        try { currentPath = $._CreatorStudioAI._safeText(project.path); } catch (pathError) {}

        if (!currentPath || currentPath.toLowerCase().indexOf("auto-save") !== -1) {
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

        var importResult = project.importFiles(importPaths, false, project.rootItem, false);
        if (importResult === true || importResult === 0) {
            return "IMPORTED\n" + importPaths.length;
        }

        return "ERROR\nPremiere did not confirm the media import. Check the Project panel and try again.";
    } catch (error) {
        return "ERROR\n" + $._CreatorStudioAI._safeText(error);
    }
};

$._CreatorStudioAI._normalizePath = function (pathValue) {
    return $._CreatorStudioAI._safeText(pathValue)
        .replace(/\//g, "\\")
        .toLowerCase();
};

/* Resolve imported media without relying on ProjectItem.type being a string.
   Premiere versions/typings have exposed this enum inconsistently (string vs number).
   Prefer Premiere's native path search, then verify an exact normalized path; retain
   recursive traversal as a compatibility fallback. */
$._CreatorStudioAI._findProjectItem = function (bin, targetPath, depth) {
    if (!bin || depth > 20) {
        return null;
    }

    var normalizedTarget = $._CreatorStudioAI._normalizePath(targetPath);

    try {
        if (typeof bin.findItemsMatchingMediaPath === "function") {
            var matches = bin.findItemsMatchingMediaPath(targetPath, 1);
            if (matches && typeof matches.length === "number") {
                for (var m = 0; m < matches.length; m++) {
                    var matchedPath = "";
                    try {
                        if (matches[m] && typeof matches[m].getMediaPath === "function") {
                            matchedPath = matches[m].getMediaPath();
                        }
                    } catch (matchedPathError) {}
                    if (matchedPath &&
                        $._CreatorStudioAI._normalizePath(matchedPath) === normalizedTarget) {
                        return matches[m];
                    }
                }
            }
        }
    } catch (nativeSearchError) {}

    /* Fallback: inspect every project item. Do not gate getMediaPath() on type. */
    try {
        if (typeof bin.getMediaPath === "function") {
            var mediaPath = "";
            try { mediaPath = bin.getMediaPath(); } catch (mediaPathError) {}
            if (mediaPath &&
                $._CreatorStudioAI._normalizePath(mediaPath) === normalizedTarget) {
                return bin;
            }
        }
    } catch (itemError) {}

    try {
        var children = bin.children;
        var count = children ? children.numItems : 0;
        for (var i = 0; i < count; i++) {
            var found = $._CreatorStudioAI._findProjectItem(children[i], targetPath, depth + 1);
            if (found) {
                return found;
            }
        }
    } catch (childrenError) {}

    return null;
};

/* Uses Premiere's sequence timebase for a sub-frame verification tolerance. */
$._CreatorStudioAI._getFrameToleranceSeconds = function (sequence) {
    var tolerance = 0.05;
    try {
        var ticksPerFrame = Number(sequence && sequence.timebase);
        if (isFinite(ticksPerFrame) && ticksPerFrame > 0) {
            tolerance = (ticksPerFrame / 254016000000) * 0.75;
        }
    } catch (timebaseError) {}
    return tolerance;
};

/* Verifies that Premiere placed each generated clip at the expected
   contiguous timeline position and preserved each kept-range duration. */
$._CreatorStudioAI._verifyTrackTimeline = function (track, ranges, toleranceSeconds) {
    if (!track || !track.clips || typeof track.clips.numItems !== "number") {
        return { available: false, valid: false, reason: "Track clip collection is unavailable." };
    }
    if (track.clips.numItems !== ranges.length) {
        return {
            available: true,
            valid: false,
            reason: "Expected " + ranges.length + " clips but found " + track.clips.numItems + "."
        };
    }

    var expectedStart = 0;
    for (var i = 0; i < ranges.length; i++) {
        var clip = null;
        var actualStart = NaN;
        var actualEnd = NaN;
        try {
            clip = track.clips[i];
            actualStart = Number(clip.start.seconds);
            actualEnd = Number(clip.end.seconds);
        } catch (clipTimingError) {}
        if (!isFinite(actualStart) || !isFinite(actualEnd)) {
            return {
                available: false,
                valid: false,
                reason: "Premiere did not expose timing for clip " + (i + 1) + "."
            };
        }

        var expectedDuration =
            (Number(ranges[i].endTicks) - Number(ranges[i].startTicks)) / 254016000000;
        var expectedEnd = expectedStart + expectedDuration;
        if (Math.abs(actualStart - expectedStart) > toleranceSeconds ||
            Math.abs(actualEnd - expectedEnd) > toleranceSeconds) {
            return {
                available: true,
                valid: false,
                reason: "Clip " + (i + 1) + " is not at its expected timeline position or duration."
            };
        }
        expectedStart = expectedEnd;
    }
    return { available: true, valid: true, durationSeconds: expectedStart };
};

/* Premiere Pro 23.x Project.sequences collection lookup for safe retries. */
$._CreatorStudioAI._findSequenceByName = function (project, targetName) {
    try {
        var sequences = project.sequences;
        var count = sequences ? Number(sequences.numSequences) : 0;
        if (!isFinite(count) || count < 0) return null;
        for (var i = 0; i < count; i++) {
            var sequence = sequences[i];
            if (sequence && $._CreatorStudioAI._safeText(sequence.name) === targetName) return sequence;
        }
    } catch (lookupError) {}
    return null;
};

/* Finds generated subclips for this job without touching unrelated project items.
   Premiere 23.x exposes ProjectItem.children collections; this is read-only recovery inspection. */
$._CreatorStudioAI._findGeneratedSubclips = function (bin, namePrefix, depth, found) {
    if (!bin || depth > 20) return found;
    try {
        var itemName = $._CreatorStudioAI._safeText(bin.name);
        if (itemName.indexOf(namePrefix) === 0) found.push(itemName);
    } catch (nameError) {}
    try {
        var children = bin.children;
        var count = children ? Number(children.numItems) : 0;
        if (isFinite(count) && count > 0) {
            for (var i = 0; i < count; i++) {
                $._CreatorStudioAI._findGeneratedSubclips(children[i], namePrefix, depth + 1, found);
            }
        }
    } catch (childrenError) {}
    return found;
};

/* Read-only recovery inspection for a selected, fully reviewed job.
   This function never creates, moves, renames, or deletes Premiere project items. */
$._CreatorStudioAI.inspectRecovery = function (encodedPayload) {
    try {
        if (typeof app === "undefined" || !app.project) {
            return "ERROR\nNo active Premiere project is open.";
        }
        var project = app.project;
        var projectPath = "";
        try { projectPath = $._CreatorStudioAI._safeText(project.path); } catch (pathError) {}
        if (!projectPath || projectPath.toLowerCase().indexOf("auto-save") !== -1) {
            return "SAVE_COPY_FIRST";
        }
        var parts = String(encodedPayload || "").split("|");
        if (parts.length !== 5) return "ERROR\nInvalid recovery inspection payload.";
        var jobId = decodeURIComponent(parts[0]);
        var sequenceName = decodeURIComponent(parts[1]);
        var hasAudio = parts[2] === "1";
        var rangeText = decodeURIComponent(parts[3]);
        var expectedCount = Number(parts[4]);
        if (!/^[0-9a-fA-F-]{36}$/.test(jobId) || !sequenceName ||
            !isFinite(expectedCount) || expectedCount < 1 || expectedCount > 500 ||
            Math.floor(expectedCount) !== expectedCount) {
            return "ERROR\nInvalid job, sequence name, or expected segment count.";
        }
        var rangeParts = rangeText.split(";");
        if (rangeParts.length !== expectedCount) return "ERROR\nRecovery ranges do not match the expected segment count.";
        var ranges = [];
        var previousEnd = null;
        for (var r = 0; r < rangeParts.length; r++) {
            var pair = rangeParts[r].split(",");
            if (pair.length !== 2 || !/^\d+$/.test(pair[0]) || !/^\d+$/.test(pair[1]) ||
                Number(pair[1]) <= Number(pair[0]) ||
                (previousEnd !== null && Number(pair[0]) < previousEnd)) {
                return "ERROR\nRecovery manifest contains invalid or overlapping source ranges.";
            }
            ranges.push({ startTicks: pair[0], endTicks: pair[1] });
            previousEnd = Number(pair[1]);
        }
        var sequence = $._CreatorStudioAI._findSequenceByName(project, sequenceName);
        var prefix = "CSAI_" + jobId.substring(0, 8) + "_segment_";
        var generated = $._CreatorStudioAI._findGeneratedSubclips(project.rootItem, prefix, 0, []);
        var sequenceExists = sequence ? 1 : 0;
        var disposition = "CLEAN";
        var videoCheck = { available: false, valid: false, reason: "Video track verification unavailable." };
        var audioCheck = { available: true, valid: true, reason: "" };
        if (sequence) {
            var recoveryTolerance = $._CreatorStudioAI._getFrameToleranceSeconds(sequence);
            videoCheck = $._CreatorStudioAI._verifyTrackTimeline(
                sequence.videoTracks && sequence.videoTracks[0], ranges, recoveryTolerance
            );
            if (hasAudio) {
                audioCheck = $._CreatorStudioAI._verifyTrackTimeline(
                    sequence.audioTracks && sequence.audioTracks[0], ranges, recoveryTolerance
                );
            }
        }
        if (sequenceExists && generated.length !== expectedCount) {
            disposition = "SEQUENCE_ITEM_COUNT_MISMATCH";
        } else if (sequenceExists && (!videoCheck.available || !videoCheck.valid ||
            !audioCheck.available || !audioCheck.valid)) {
            disposition = "SEQUENCE_TIMELINE_MISMATCH";
        } else if (!sequenceExists && generated.length > 0) {
            disposition = "ORPHANED_SUBCLIPS";
        } else if (!sequenceExists) {
            disposition = "NO_PRIOR_BUILD";
        }
        var details = [];
        if (sequenceExists && (!videoCheck.available || !videoCheck.valid)) {
            details.push("Video: " + videoCheck.reason);
        }
        if (sequenceExists && hasAudio && (!audioCheck.available || !audioCheck.valid)) {
            details.push("Audio: " + audioCheck.reason);
        }
        var names = generated.slice(0, 20).join(", ");
        return "RECOVERY_REPORT\n" + disposition + "\n" + sequenceExists +
            "\n" + generated.length + "\n" + expectedCount + "\n" +
            $._CreatorStudioAI._safeText(sequence ? sequence.name : "") +
            "\n" + names + "\n" + details.join(" | ");
    } catch (error) {
        return "ERROR\n" + $._CreatorStudioAI._safeText(error);
    }
};

/* Builds a NEW sequence from frame-aligned kept ranges in a saved,
   fully-reviewed CreatorStudio AI approval manifest.
   Payload format is URL-encoded fields joined by |:
   job ID | source path | sequence name | has-audio flag | startTicks,endTicks;...
   It never modifies or removes existing timeline clips. */
$._CreatorStudioAI._buildApprovedSequenceInternal = function (encodedPayload) {
    var createdSubclips = [];
    try {
        if (typeof app === "undefined" || !app.project) {
            return "ERROR\nNo active Premiere project is open.";
        }

        var project = app.project;
        var projectPath = "";
        try { projectPath = $._CreatorStudioAI._safeText(project.path); } catch (projectPathError) {}
        if (!projectPath || projectPath.toLowerCase().indexOf("auto-save") !== -1) {
            return "SAVE_COPY_FIRST";
        }

        var parts = String(encodedPayload).split("|");
        if (parts.length !== 5) {
            return "ERROR\nInvalid approved-edit payload.";
        }

        var jobId = decodeURIComponent(parts[0]);
        var sourcePath = decodeURIComponent(parts[1]);
        var sequenceName = decodeURIComponent(parts[2]);
        var hasAudio = parts[3] === "1";
        var rangeText = decodeURIComponent(parts[4]);

        if (!/^[0-9a-fA-F-]{36}$/.test(jobId)) {
            return "ERROR\nInvalid transcription job ID.";
        }
        if (!sourcePath || !sequenceName) {
            return "ERROR\nSource path or sequence name is missing.";
        }

        var existingSequence = $._CreatorStudioAI._findSequenceByName(project, sequenceName);
        if (existingSequence) {
            return "EXISTING_SEQUENCE\n" + $._CreatorStudioAI._safeText(existingSequence.name) +
                "\nA sequence with this job's deterministic name already exists. No duplicate was created.";
        }

        var generatedPrefix = "CSAI_" + jobId.substring(0, 8) + "_segment_";
        var orphanedSubclips = $._CreatorStudioAI._findGeneratedSubclips(
            project.rootItem, generatedPrefix, 0, []
        );
        if (orphanedSubclips.length) {
            return "RECOVERY_REQUIRED\n" + orphanedSubclips.length +
                "\nGenerated subclips from an earlier incomplete attempt already exist. No new items were created. " +
                "Inspect the Project panel items beginning " + generatedPrefix +
                ", remove only confirmed unwanted duplicates manually, then retry.";
        }

        var sourceFile = new File(sourcePath);
        if (!sourceFile.exists) {
            return "ERROR\nThe backend source-media file does not exist: " + sourcePath;
        }
        sourcePath = sourceFile.fsName;

        var rangeParts = rangeText.split(";");
        if (!rangeParts.length || rangeParts.length > 500) {
            return "ERROR\nInvalid timeline segment count.";
        }

        var ranges = [];
        var previousEndTicks = null;
        for (var r = 0; r < rangeParts.length; r++) {
            var pair = rangeParts[r].split(",");
            if (pair.length !== 2 || !/^\d+$/.test(pair[0]) || !/^\d+$/.test(pair[1])) {
                return "ERROR\nInvalid frame-aligned source range.";
            }
            var startTicks = pair[0];
            var endTicks = pair[1];
            if (Number(endTicks) <= Number(startTicks)) {
                return "ERROR\nA kept source range has zero or negative duration.";
            }
            if (previousEndTicks !== null && Number(startTicks) < Number(previousEndTicks)) {
                return "ERROR\nKept source ranges overlap or are not in chronological order.";
            }
            previousEndTicks = endTicks;
            ranges.push({ startTicks: startTicks, endTicks: endTicks });
        }

        var projectItem = $._CreatorStudioAI._findProjectItem(project.rootItem, sourcePath, 0);
        if (!projectItem) {
            var imported = project.importFiles([sourcePath], true, project.rootItem, false);
            if (imported !== true && imported !== 0) {
                return "ERROR\nPremiere could not import the approved source media.";
            }
            projectItem = $._CreatorStudioAI._findProjectItem(project.rootItem, sourcePath, 0);
        }

        if (!projectItem) {
            return "ERROR\nPremiere imported the source but the Project item could not be located.";
        }

        if (typeof projectItem.createSubClip !== "function") {
            return "ERROR\nThis Premiere installation does not expose ProjectItem.createSubClip().";
        }
        if (typeof project.createNewSequenceFromClips !== "function") {
            return "ERROR\nThis Premiere installation does not expose Project.createNewSequenceFromClips().";
        }

        for (var s = 0; s < ranges.length; s++) {
            var clipName = "CSAI_" + jobId.substring(0, 8) + "_segment_" + ("000" + (s + 1)).slice(-3);
            var subclip = projectItem.createSubClip(
                clipName,
                ranges[s].startTicks,
                ranges[s].endTicks,
                1,
                1,
                hasAudio ? 1 : 0
            );
            if (!subclip) {
                if (createdSubclips.length) {
                    return "FAILED_PARTIAL\n" + createdSubclips.length +
                        "\nPremiere stopped at source segment " + (s + 1) +
                        ". Generated subclips may remain in the Project panel. They were not deleted; inspect the CSAI_" +
                        jobId.substring(0, 8) + "_segment_ items before retrying.";
                }
                return "ERROR\nPremiere could not create approved source segment " + (s + 1) + ". No generated subclips were confirmed.";
            }
            createdSubclips.push(subclip);
        }

        var sequence = project.createNewSequenceFromClips(
            sequenceName,
            createdSubclips,
            project.rootItem
        );
        if (!sequence) {
            return "FAILED_PARTIAL\n" + createdSubclips.length +
                "\nPremiere created the approved subclips but did not return a sequence. They may remain in the Project panel; original sequences and source media were not changed. Inspect the CSAI_" +
                jobId.substring(0, 8) + "_segment_ items before retrying.";
        }

        try {
            if (sequence.sequenceID) {
                project.openSequence(sequence.sequenceID);
            }
        } catch (openError) {}

        try {
            project.save();
        } catch (saveError) {
            return "CREATED_SAVE_WARNING\n" + $._CreatorStudioAI._safeText(sequence.name) +
                "\n" + createdSubclips.length +
                "\nPremiere created the sequence, but automatic project save failed. Use File > Save.";
        }

        var verifyVideoCount = -1;
        var verifyAudioCount = hasAudio ? -1 : 0;
        try {
            if (sequence.videoTracks && sequence.videoTracks[0] &&
                sequence.videoTracks[0].clips) {
                verifyVideoCount = sequence.videoTracks[0].clips.numItems;
            }
        } catch (verifyVideoError) {}
        if (hasAudio) {
            try {
                if (sequence.audioTracks && sequence.audioTracks[0] &&
                    sequence.audioTracks[0].clips) {
                    verifyAudioCount = sequence.audioTracks[0].clips.numItems;
                }
            } catch (verifyAudioError) {}
        }

        var activeSequenceVerified = false;
        try {
            var activeSequence = project.activeSequence;
            var activeSequenceId = activeSequence
                ? $._CreatorStudioAI._safeText(activeSequence.sequenceID)
                : "";
            var createdSequenceId = $._CreatorStudioAI._safeText(sequence.sequenceID);
            activeSequenceVerified = !!(
                activeSequence &&
                activeSequenceId &&
                createdSequenceId &&
                activeSequenceId === createdSequenceId
            );
        } catch (activeSequenceError) {}

        var verificationProblems = [];
        var frameToleranceSeconds = $._CreatorStudioAI._getFrameToleranceSeconds(sequence);

        var videoTimelineCheck = $._CreatorStudioAI._verifyTrackTimeline(
            sequence.videoTracks && sequence.videoTracks[0],
            ranges,
            frameToleranceSeconds
        );
        if (!videoTimelineCheck.available || !videoTimelineCheck.valid) {
            verificationProblems.push("Video timeline verification: " + videoTimelineCheck.reason);
        }

        if (hasAudio) {
            var audioTimelineCheck = $._CreatorStudioAI._verifyTrackTimeline(
                sequence.audioTracks && sequence.audioTracks[0],
                ranges,
                frameToleranceSeconds
            );
            if (!audioTimelineCheck.available || !audioTimelineCheck.valid) {
                verificationProblems.push("Audio timeline verification: " + audioTimelineCheck.reason);
            }
        }

        if (!activeSequenceVerified) {
            verificationProblems.push("Premiere did not confirm that the new sequence is active.");
        }
        if (verifyVideoCount < 0) {
            verificationProblems.push("Premiere did not expose the first video track clip count.");
        } else if (verifyVideoCount !== ranges.length) {
            verificationProblems.push("Expected " + ranges.length +
                " video clips but Premiere reports " + verifyVideoCount + ".");
        }
        if (hasAudio && verifyAudioCount < 0) {
            verificationProblems.push("Premiere did not expose the first audio track clip count.");
        } else if (hasAudio && verifyAudioCount !== ranges.length) {
            verificationProblems.push("Expected " + ranges.length +
                " audio clips but Premiere reports " + verifyAudioCount + ".");
        }
        if (verificationProblems.length) {
            return "CREATED_VERIFY_WARNING\n" + $._CreatorStudioAI._safeText(sequence.name) +
                "\n" + ranges.length +
                "\n" + verificationProblems.join(" ");
        }

        return "BUILT\n" + $._CreatorStudioAI._safeText(sequence.name) +
            "\n" + createdSubclips.length +
            "\nvideo=" + verifyVideoCount + ";audio=" + verifyAudioCount;
    } catch (error) {
        return "ERROR\n" + $._CreatorStudioAI._safeText(error);
    }
};

/* Prevent overlapping/re-entrant timeline build requests in the host runtime. */
$._CreatorStudioAI._timelineBuildInProgress = false;
$._CreatorStudioAI.buildApprovedSequence = function (encodedPayload) {
    if ($._CreatorStudioAI._timelineBuildInProgress) {
        return "BUILD_BUSY\nA timeline build is already running in Premiere.";
    }
    $._CreatorStudioAI._timelineBuildInProgress = true;
    try {
        return $._CreatorStudioAI._buildApprovedSequenceInternal(encodedPayload);
    } finally {
        $._CreatorStudioAI._timelineBuildInProgress = false;
    }
};


/* Phase 2A: non-destructive diagnostic sequence export through Media Encoder.
   This host adapter queues one exact captured sequence and records terminal events.
   It never changes sequence in/out points, tracks, clips, or project save state. */
$._CreatorStudioAI._diagnosticExport = {
    jobId: "",
    state: "IDLE",
    sequenceId: "",
    sequenceName: "",
    projectPath: "",
    presetPath: "",
    outputPath: "",
    message: "",
    updatedAt: ""
};

$._CreatorStudioAI._diagnosticEvent = function (eventName, jobId, detail) {
    var state = $._CreatorStudioAI._diagnosticExport;
    if (!state.jobId || String(jobId) !== String(state.jobId)) return;
    state.state = eventName;
    state.message = $._CreatorStudioAI._safeText(detail || eventName);
    state.updatedAt = (new Date()).toUTCString();
};

$._CreatorStudioAI._onDiagnosticQueued = function (jobId) {
    $._CreatorStudioAI._diagnosticEvent("QUEUED", jobId, "Media Encoder accepted the diagnostic job.");
};
$._CreatorStudioAI._onDiagnosticProgress = function (jobId, progress) {
    $._CreatorStudioAI._diagnosticEvent("IN_PROGRESS", jobId, "Media Encoder progress: " + $._CreatorStudioAI._safeText(progress));
};
$._CreatorStudioAI._onDiagnosticComplete = function (jobId, outputPath) {
    $._CreatorStudioAI._diagnosticEvent("COMPLETED_EVENT", jobId,
        "Media Encoder reported completion. Output must still be independently verified.");
    if (outputPath) $._CreatorStudioAI._diagnosticExport.outputPath = $._CreatorStudioAI._safeText(outputPath);
};
$._CreatorStudioAI._onDiagnosticError = function (jobId, errorMessage) {
    $._CreatorStudioAI._diagnosticEvent("FAILED", jobId, errorMessage || "Media Encoder reported an error.");
};
$._CreatorStudioAI._onDiagnosticCancelled = function (jobId) {
    $._CreatorStudioAI._diagnosticEvent("CANCELLED", jobId, "Media Encoder cancelled the diagnostic job.");
};

$._CreatorStudioAI.getDiagnosticExportStatus = function () {
    var s = $._CreatorStudioAI._diagnosticExport;
    return [
        "DIAGNOSTIC_STATUS", s.state, s.jobId, s.sequenceId, s.sequenceName,
        s.projectPath, s.presetPath, s.outputPath, s.updatedAt, s.message
    ].join("\n");
};

$._CreatorStudioAI.startDiagnosticExport = function () {
    try {
        if (typeof app === "undefined" || !app.project) return "ERROR\nNo active Premiere project is open.";
        var project = app.project;
        var projectPath = "";
        try { projectPath = $._CreatorStudioAI._safeText(project.path); } catch (pathError) {}
        if (!projectPath || projectPath.toLowerCase().indexOf("auto-save") !== -1) {
            return "SAVE_COPY_FIRST";
        }
        var sequence = project.activeSequence;
        if (!sequence) return "ERROR\nActivate the exact sequence you want to inspect, then try again.";
        if (!app.encoder || typeof app.encoder.encodeSequence !== "function" ||
            typeof app.encoder.bind !== "function" || typeof app.encoder.startBatch !== "function") {
            return "ERROR\nThis Premiere installation does not expose the required Media Encoder API.";
        }
        var preset = File.openDialog("Select an existing Adobe Media Encoder preset (.epr)", "*.epr", false);
        if (!preset) return "CANCELLED";
        preset = new File(preset.fsName);
        if (!preset.exists || !/\.epr$/i.test(preset.name)) return "ERROR\nThe selected preset is not a readable .epr file.";
        var parent = Folder.selectDialog("Choose a parent folder for diagnostic output");
        if (!parent) return "CANCELLED";
        var diagnostics = new Folder(parent.fsName + "/CreatorStudioAI_Diagnostics");
        if (!diagnostics.exists && !diagnostics.create()) return "ERROR\nCould not create the diagnostics folder.";
        var extension = "";
        try { extension = sequence.getExportFileExtension(preset.fsName); } catch (extensionError) {}
        extension = $._CreatorStudioAI._safeText(extension).replace(/^\./, "");
        if (!extension || !/^[a-z0-9]{2,8}$/i.test(extension)) {
            return "ERROR\nPremiere could not determine the output extension from this preset.";
        }
        var runId = (new Date().getTime()) + "_" + Math.floor(Math.random() * 1000000);
        var safeName = $._CreatorStudioAI._safeText(sequence.name).replace(/[^a-z0-9_-]+/gi, "_").substring(0, 48);
        var output = new File(diagnostics.fsName + "/" + (safeName || "sequence") + "_" + runId + "." + extension);
        if (output.exists) return "ERROR\nRefusing to overwrite an existing diagnostic output.";
        var sequenceId = "";
        try { sequenceId = $._CreatorStudioAI._safeText(sequence.sequenceID); } catch (idError) {}
        if (!sequenceId) return "ERROR\nPremiere did not expose a stable sequence ID; export was not queued.";

        var state = $._CreatorStudioAI._diagnosticExport;
        state.jobId = "";
        state.state = "PREPARING";
        state.sequenceId = sequenceId;
        state.sequenceName = $._CreatorStudioAI._safeText(sequence.name);
        state.projectPath = projectPath;
        state.presetPath = preset.fsName;
        state.outputPath = output.fsName;
        state.message = "Preparing Media Encoder.";
        state.updatedAt = (new Date()).toUTCString();

        if (!$._CreatorStudioAI._diagnosticEventsBound) {
            app.encoder.bind("onEncoderJobQueued", $._CreatorStudioAI._onDiagnosticQueued);
            app.encoder.bind("onEncoderJobProgress", $._CreatorStudioAI._onDiagnosticProgress);
            app.encoder.bind("onEncoderJobComplete", $._CreatorStudioAI._onDiagnosticComplete);
            app.encoder.bind("onEncoderJobError", $._CreatorStudioAI._onDiagnosticError);
            app.encoder.bind("onEncoderJobCanceled", $._CreatorStudioAI._onDiagnosticCancelled);
            $._CreatorStudioAI._diagnosticEventsBound = true;
        }
        var launchResult = app.encoder.launchEncoder();
        if (launchResult !== 0 && launchResult !== undefined) {
            state.state = "FAILED";
            state.message = "Media Encoder could not be launched (code " + launchResult + ").";
            return "ERROR\n" + state.message;
        }
        var queueId = app.encoder.encodeSequence(
            sequence, output.fsName, preset.fsName, app.encoder.ENCODE_ENTIRE, 0
        );
        if (!queueId || String(queueId) === "0") {
            state.state = "FAILED";
            state.message = "Media Encoder did not accept the diagnostic job.";
            return "ERROR\n" + state.message;
        }
        state.jobId = String(queueId);
        state.state = "QUEUED";
        state.message = "Job queued. Completion will be reported separately.";
        state.updatedAt = (new Date()).toUTCString();
        app.encoder.startBatch();
        return "DIAGNOSTIC_QUEUED\n" + state.jobId + "\n" + state.sequenceId +
            "\n" + state.sequenceName + "\n" + state.outputPath;
    } catch (error) {
        return "ERROR\n" + $._CreatorStudioAI._safeText(error);
    }
};
