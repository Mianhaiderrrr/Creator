(function () {
  "use strict";

  var API_BASE = "http://127.0.0.1:8000";
  var backendReady = false;
  var backendStatus = document.getElementById("backendStatus");
  var openStudioButton = document.getElementById("openStudioButton");
  var connectButton = document.getElementById("connectButton");
  var importButton = document.getElementById("importButton");
  var refreshJobsButton = document.getElementById("refreshJobsButton");
  var buildButton = document.getElementById("buildButton");
  var inspectRecoveryButton = document.getElementById("inspectRecoveryButton");
  var approvedJobSelect = document.getElementById("approvedJobSelect");
  var dot = document.getElementById("statusDot");
  var title = document.getElementById("statusTitle");
  var message = document.getElementById("statusMessage");
  var card = document.getElementById("projectCard");
  var safetyNote = document.getElementById("projectSafety");
  var importMessage = document.getElementById("importMessage");
  var planMessage = document.getElementById("planMessage");
  var historyMessage = document.getElementById("executionHistory");
  var qualityReport = document.getElementById("timelineQualityReport");
  var diagnosticExportButton = document.getElementById("diagnosticExportButton");
  var diagnosticStatusButton = document.getElementById("diagnosticStatusButton");
  var diagnosticExportStatus = document.getElementById("diagnosticExportStatus");

  var premiereConnected = false;
  var projectIsAutoSave = false;
  var approvedJobs = [];
  var buildInProgress = false;

  function showFailure(reason) {
    premiereConnected = false;
    dot.className = "dot bad";
    title.textContent = "Connection failed";
    message.textContent = String(reason || "Premiere did not return a response.");
    card.className = "project-card hidden";
    importButton.disabled = true;
    if (diagnosticExportButton) diagnosticExportButton.disabled = true;
    if (diagnosticStatusButton) diagnosticStatusButton.disabled = true;
    updateBuildState();
  }

  function selectedJob() {
    var id = approvedJobSelect.value;
    for (var i = 0; i < approvedJobs.length; i++) {
      if (approvedJobs[i].job_id === id) return approvedJobs[i];
    }
    return null;
  }

  function recordExecution(job, runId, status, fields) {
    if (!job || !runId) return;
    fields = fields || {};
    fetch(API_BASE + "/premiere/execution-history", {
      method: "POST", cache: "no-store", credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_id: job.job_id, run_id: runId, status: status,
        sequence_name: fields.sequence_name || "",
        created_segments: fields.created_segments || 0,
        track_summary: fields.track_summary || "",
        message: fields.message || ""
      })
    }).then(function (response) {
      if (!response.ok) throw new Error("History write returned " + response.status);
      loadExecutionHistory(job.job_id);
    }).catch(function (error) {
      if (historyMessage) historyMessage.textContent =
        "Could not save execution history: " + String(error.message || error);
    });
  }

  function loadExecutionHistory(jobId) {
    if (!historyMessage) return;
    if (!jobId) {
      historyMessage.textContent = "Select an approved job to view its Premiere execution history.";
      return;
    }
    fetch(API_BASE + "/premiere/execution-history/" + encodeURIComponent(jobId), {
      method: "GET", cache: "no-store", credentials: "omit"
    }).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok) throw new Error(data.detail || ("Backend returned " + response.status));
        return data;
      });
    }).then(function (data) {
      var events = Array.isArray(data.events) ? data.events.slice().reverse() : [];
      historyMessage.textContent = events.length ? events.slice(0, 8).map(function (event) {
        return (event.recorded_at ? new Date(event.recorded_at).toLocaleString() : "Time unavailable") +
          " — " + event.status + (event.sequence_name ? " — " + event.sequence_name : "") +
          (event.message ? " — " + event.message : "");
      }).join("\n") : "No Premiere execution attempts have been recorded for this job.";
    }).catch(function (error) {
      historyMessage.textContent = "Execution history unavailable: " + String(error.message || error);
    });
  }

  function classifyExecution(raw) {
    if (raw && raw.indexOf("BUILT\n") === 0) return "SUCCESS_TRACKS_VERIFIED";
    if (raw && (raw.indexOf("CREATED_VERIFY_WARNING\n") === 0 || raw.indexOf("CREATED_SAVE_WARNING\n") === 0)) return "CREATED_VERIFY_WARNING";
    if (raw && raw.indexOf("EXISTING_SEQUENCE\n") === 0) return "EXISTING_SEQUENCE";
    if (raw && raw.indexOf("FAILED_PARTIAL\n") === 0) return "FAILED_PARTIAL";
    if (raw && raw.indexOf("RECOVERY_REQUIRED\n") === 0) return "RECOVERY_REQUIRED";
    if (raw && (raw.indexOf("BUILD_BUSY\n") === 0 || raw.indexOf("ERROR\n") === 0)) return "FAILED";
    return "UNEXPECTED";
  }

  function updateBuildState() {
    var job = selectedJob();
    buildButton.disabled = !(
      backendReady &&
      premiereConnected &&
      !projectIsAutoSave &&
      !buildInProgress &&
      job &&
      job.pending_count === 0
    );
    if (inspectRecoveryButton) {
      inspectRecoveryButton.disabled = !(
        backendReady && premiereConnected && !projectIsAutoSave && !buildInProgress && job && job.pending_count === 0
      );
    }
  }

  function renderSelectedJob() {
    var job = selectedJob();
    if (!job) {
      planMessage.textContent = approvedJobs.length
        ? "Select an approved job."
        : "No saved editing decisions found. Generate a plan, review every suggestion, and save the decisions in CreatorStudio AI.";
      loadExecutionHistory("");
      if (qualityReport) qualityReport.textContent = "Select an approved job, then run the timeline quality check.";
      updateBuildState();
      return;
    }

    if (job.pending_count > 0) {
      planMessage.textContent = job.source_filename + ": " +
        job.approved_count + " approved cuts; " +
        job.reviewed_count + "/" + job.total_suggestions +
        " reviewed. " + job.pending_count +
        " suggestions still need a decision in CreatorStudio AI.";
    } else {
      planMessage.textContent = job.source_filename + ": " +
        job.approved_count + " approved cuts; all " +
        job.total_suggestions + " suggestions reviewed. Ready to build a new sequence.";
    }
    loadExecutionHistory(job.job_id);
    if (qualityReport) qualityReport.textContent = "Run the timeline quality check to inspect the selected job in the active Premiere project.";
    updateBuildState();
  }

  function refreshApprovedJobs() {
    refreshJobsButton.disabled = true;
    refreshJobsButton.textContent = "Refreshing…";
    planMessage.textContent = "Checking the local CreatorStudio AI backend…";

    fetch(API_BASE + "/premiere/approved-jobs", {
      method: "GET",
      cache: "no-store",
      credentials: "omit"
    }).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok) throw new Error(data.detail || ("Backend returned " + response.status));
        return data;
      });
    }).then(function (data) {
      approvedJobs = Array.isArray(data.jobs) ? data.jobs : [];
      while (approvedJobSelect.options.length > 1) {
        approvedJobSelect.remove(1);
      }

      approvedJobs.forEach(function (job) {
        var option = document.createElement("option");
        option.value = job.job_id;
        option.textContent = job.job_id.substring(0, 8) + " | " +
          job.source_filename + " | " +
          job.approved_count + " approved | " +
          job.reviewed_count + "/" + job.total_suggestions + " reviewed";
        approvedJobSelect.appendChild(option);
      });

      if (approvedJobs.length) {
        approvedJobSelect.value = approvedJobs[0].job_id;
      } else {
        approvedJobSelect.value = "";
      }
      renderSelectedJob();
    }).catch(function (error) {
      approvedJobs = [];
      while (approvedJobSelect.options.length > 1) {
        approvedJobSelect.remove(1);
      }
      approvedJobSelect.value = "";
      planMessage.textContent = "CreatorStudio AI backend unavailable: " +
        (error && error.message ? error.message : String(error)) +
        ". Start the local backend and refresh.";
      updateBuildState();
    }).finally(function () {
      refreshJobsButton.disabled = false;
      refreshJobsButton.textContent = "Refresh Approved Plans";
    });
  }

  function showConnected(raw) {
    if (raw === "NO_PROJECT") {
      premiereConnected = true;
      projectIsAutoSave = false;
      dot.className = "dot ok";
      title.textContent = "Connected to Premiere Pro";
      message.textContent = "ExtendScript is responding, but no active project is open. Open or create a project and connect again.";
      document.getElementById("projectName").textContent = "No active project";
      document.getElementById("projectPath").textContent = "Open or create a project in Premiere.";
      document.getElementById("sequenceName").textContent = "No active sequence";
      document.getElementById("premiereVersion").textContent = "";
      safetyNote.textContent = "Open and save a normal working project before using media or timeline actions.";
      card.className = "project-card";
      importButton.disabled = true;
      updateBuildState();
      return;
    }

    if (raw.indexOf("ERROR\n") === 0) {
      showFailure(raw.substring(6));
      return;
    }

    if (raw.indexOf("OK\n") !== 0) {
      showFailure("Unexpected host response: " + raw);
      return;
    }

    var fields = raw.substring(3).split(/\r?\n/);
    projectIsAutoSave = fields[4] === "1";
    premiereConnected = true;
    if (diagnosticExportButton) diagnosticExportButton.disabled = projectIsAutoSave || !fields[1];
    if (diagnosticStatusButton) diagnosticStatusButton.disabled = false;

    dot.className = "dot ok";
    title.textContent = "Connected to Premiere Pro";
    message.textContent = "Premiere project access verified.";
    document.getElementById("projectName").textContent = fields[0] || "Untitled / not saved";
    document.getElementById("projectPath").textContent = fields[1] || "Project path not available";
    document.getElementById("sequenceName").textContent = fields[2] ? "Sequence: " + fields[2] : "No active sequence";
    document.getElementById("premiereVersion").textContent = "Premiere version: " + (fields[3] || "Unknown");
    card.className = "project-card";

    if (projectIsAutoSave || !fields[1]) {
      safetyNote.textContent = "Save a normal working project with File > Save As. Project import and timeline building are disabled for Auto-Save or unsaved projects.";
      importButton.disabled = true;
    } else {
      safetyNote.textContent = "Working project verified. Media can be imported, and only fully reviewed, saved AI decisions can be used to create a separate sequence.";
      importButton.disabled = !backendReady;
      if (backendReady) refreshApprovedJobs();
    }
    updateBuildState();
  }

  function connect() {
    connectButton.disabled = true;
    connectButton.textContent = "Checking Premiere…";
    title.textContent = "Testing ExtendScript";
    message.textContent = "Running a harmless host-runtime check.";

    window.CreatorStudioCEP.evalScript("1+1", function (ping) {
      if (ping !== "2") {
        connectButton.disabled = false;
        connectButton.textContent = "Connect to Premiere";
        showFailure("The basic ExtendScript test failed (" + String(ping) + "). Check that Premiere is fully open and try again.");
        return;
      }

      title.textContent = "Reading Premiere project";
      message.textContent = "Checking the active project and its save location.";

      var script = "(typeof $._CreatorStudioAI !== 'undefined' && typeof $._CreatorStudioAI.getStatus === 'function') ? $._CreatorStudioAI.getStatus() : 'HOST_SCRIPT_NOT_LOADED'";
      window.CreatorStudioCEP.evalScript(script, function (raw) {
        connectButton.disabled = false;
        connectButton.textContent = "Connect to Premiere";

        if (!raw || raw === "EvalScript error.") {
          showFailure("Basic ExtendScript works, but the CreatorStudio AI host script failed. Verify the extension files and restart Premiere.");
          return;
        }
        if (raw === "HOST_SCRIPT_NOT_LOADED") {
          showFailure("Premiere can execute ExtendScript, but host.jsx was not loaded. Check the CEP manifest and restart Premiere.");
          return;
        }
        showConnected(raw);
      });
    });
  }

  function importMedia() {
    importButton.disabled = true;
    importButton.textContent = "Choose media…";
    importMessage.textContent = "Premiere will open a native file picker. Choose source media to add to the Project panel.";

    var script = "(typeof $._CreatorStudioAI !== 'undefined' && typeof $._CreatorStudioAI.importMedia === 'function') ? $._CreatorStudioAI.importMedia() : 'IMPORT_SCRIPT_NOT_LOADED'";
    window.CreatorStudioCEP.evalScript(script, function (raw) {
      importButton.textContent = "Import Media to Project";
      importButton.disabled = projectIsAutoSave || !premiereConnected || !backendReady;

      if (raw === "CANCELLED") {
        importMessage.textContent = "Import cancelled. No media was added.";
        return;
      }
      if (raw === "SAVE_COPY_FIRST") {
        importMessage.textContent = "Save a normal working copy with File > Save As before importing.";
        importButton.disabled = true;
        return;
      }
      if (raw === "NO_SUPPORTED_FILES") {
        importMessage.textContent = "No supported media files were selected. Choose video, audio, or image media.";
        return;
      }
      if (raw === "IMPORT_SCRIPT_NOT_LOADED" || raw === "EvalScript error.") {
        importMessage.textContent = "The import action could not run. Restart Premiere and reconnect.";
        return;
      }
      if (raw.indexOf("IMPORTED\n") === 0) {
        var count = parseInt(raw.substring(9), 10) || 0;
        importMessage.textContent = "Premiere accepted " + count + " media file(s). Nothing was placed on the timeline.";
        return;
      }
      if (raw.indexOf("ERROR\n") === 0) {
        importMessage.textContent = raw.substring(6);
        return;
      }
      importMessage.textContent = "Unexpected response from Premiere: " + String(raw);
    });
  }

  function inspectPremiereRecovery() {
    var job = selectedJob();
    if (!job || !premiereConnected || projectIsAutoSave || buildInProgress) return;
    if (job.pending_count !== 0) {
      renderSelectedJob();
      return;
    }
    buildInProgress = true;
    updateBuildState();
    inspectRecoveryButton.textContent = "Inspecting…";
    planMessage.textContent = "Checking this job's existing Premiere sequence and generated Project panel items. No project changes will be made.";
    if (qualityReport) qualityReport.textContent = "Inspecting sequence structure, clip count, ordering, gaps, durations, and exposed audio/video track timing…";
    fetch(API_BASE + "/premiere/jobs/" + encodeURIComponent(job.job_id) + "/manifest", {
      method: "GET", cache: "no-store", credentials: "omit"
    }).then(function (response) {
      return response.json().then(function (manifest) {
        if (!response.ok) throw new Error(manifest.detail || ("Backend returned " + response.status));
        return manifest;
      });
    }).then(function (manifest) {
      if (!manifest || manifest.job_id !== job.job_id ||
          !Array.isArray(manifest.kept_ranges) ||
          manifest.kept_ranges.length < 1 || manifest.kept_ranges.length > 500 ||
          typeof manifest.sequence_name !== "string" || !manifest.sequence_name) {
        throw new Error("The approved manifest is incomplete or belongs to another job.");
      }
      var inspectionSequenceName = manifest.sequence_name + " - CSAI-" + job.job_id.substring(0, 8);
      var inspectionRanges = manifest.kept_ranges.map(function (range) {
        if (!range || !/^\d+$/.test(String(range.start_ticks)) ||
            !/^\d+$/.test(String(range.end_ticks))) {
          throw new Error("The approved manifest contains invalid Premiere tick ranges.");
        }
        return String(range.start_ticks) + "," + String(range.end_ticks);
      }).join(";");
      var payload = [
        encodeURIComponent(job.job_id),
        encodeURIComponent(inspectionSequenceName),
        manifest.has_audio ? "1" : "0",
        encodeURIComponent(inspectionRanges),
        String(manifest.kept_ranges.length)
      ].join("|");
      var script = "$._CreatorStudioAI.inspectRecovery(" + JSON.stringify(payload) + ")";
      window.CreatorStudioCEP.evalScript(script, function (raw) {
        try {
        var parts = String(raw || "").split(/\r?\n/);
        var runId = "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
          var r = Math.random() * 16 | 0;
          return (c === "x" ? r : (r & 3 | 8)).toString(16);
        });
        if (raw && raw.indexOf("RECOVERY_REPORT\n") === 0) {
          var disposition = parts[1] || "UNKNOWN";
          var sequenceExists = parts[2] === "1";
          var foundCount = parseInt(parts[3], 10) || 0;
          var expectedCount = parseInt(parts[4], 10) || 0;
          var sequenceName = parts[5] || "";
          var names = parts[6] || "";
          var verificationDetails = parts[7] || "";
          var needsRecovery = disposition === "ORPHANED_SUBCLIPS" ||
            disposition === "SEQUENCE_ITEM_COUNT_MISMATCH" ||
            disposition === "SEQUENCE_TIMELINE_MISMATCH";
          var explanation = disposition === "ORPHANED_SUBCLIPS"
            ? "Generated subclips exist but the expected sequence was not found. Inspect the listed Project panel items manually; nothing was changed."
            : disposition === "SEQUENCE_ITEM_COUNT_MISMATCH"
              ? "A matching sequence exists, but generated subclip count differs from the manifest. Inspect manually; nothing was changed."
              : disposition === "SEQUENCE_TIMELINE_MISMATCH"
                ? "The sequence exists, but its video/audio track layout or timing does not match the approved manifest. Inspect it manually; nothing was changed."
                : disposition === "NO_PRIOR_BUILD"
                  ? "No matching sequence or generated subclips were found."
                  : "The matching sequence, generated subclip count, and exposed timeline track timing were verified. No recovery action is indicated.";
          planMessage.textContent = "Timeline quality inspection: " + disposition +
            ". Sequence: " + (sequenceExists ? sequenceName : "not found") +
            ". Generated subclips: " + foundCount + " (expected " + expectedCount + "). " +
            explanation + (names ? " Items: " + names : "") +
            (verificationDetails ? " Details: " + verificationDetails : "");
          if (qualityReport) {
            var reportLines = [
              disposition === "CLEAN" ? "RESULT: PASS — structural checks completed" :
                needsRecovery ? "RESULT: ATTENTION — manual inspection required" :
                  disposition === "NO_PRIOR_BUILD" ? "RESULT: NOT BUILT — no matching sequence found" :
                    "RESULT: REVIEW — " + disposition,
              "Sequence: " + (sequenceExists ? sequenceName : "not found"),
              "Generated project items: " + foundCount + " / " + expectedCount,
              "Video track: " + (disposition === "CLEAN" ? "clip count, order, positions and durations verified" : "see disposition/details above"),
              "Audio track: " + (manifest.has_audio ? (disposition === "CLEAN" ? "clip count, order, positions and durations verified" : "see disposition/details above") : "not expected for this source"),
              "Gaps / overlaps: " + (disposition === "CLEAN" ? "none detected in checked track timing" : "not confirmed — review required"),
              "Source file integrity: not independently hashed or verified by this check",
              "Project save state: not independently re-verified by this read-only check",
              "Recovery action: " + (needsRecovery ? "required; no project items were changed" : "none indicated")
            ];
            if (verificationDetails) reportLines.push("Details: " + verificationDetails);
            if (names) reportLines.push("Generated items: " + names);
            qualityReport.textContent = reportLines.join("\n");
          }
          recordExecution(job, runId, needsRecovery ? "RECOVERY_REQUIRED" : "RECOVERY_INSPECTED", {
            sequence_name: sequenceExists ? sequenceName : "",
            created_segments: 0,
            message: (disposition + ": found " + foundCount + " of " + expectedCount + " expected generated subclips. " + explanation + (names ? " Items: " + names : "")).substring(0, 1800)
          });
          return;
        }
        if (raw === "SAVE_COPY_FIRST") {
          planMessage.textContent = "Save a normal working copy with File > Save As before inspecting recovery.";
        } else {
          planMessage.textContent = "Recovery inspection could not complete: " + String(raw || "No response from Premiere.");
        }
        } finally {
          buildInProgress = false;
          inspectRecoveryButton.textContent = "Inspect Recovery";
          updateBuildState();
        }
      });
    }).catch(function (error) {
      planMessage.textContent = "Timeline quality inspection failed: " + String(error.message || error);
      if (qualityReport) qualityReport.textContent = "RESULT: CHECK FAILED\n" + String(error.message || error);
      buildInProgress = false;
      inspectRecoveryButton.textContent = "Inspect Recovery";
      updateBuildState();
    });
  }

  function buildApprovedTimeline() {
    var job = selectedJob();
    if (!job || !premiereConnected || projectIsAutoSave || buildInProgress) return;
    if (job.pending_count !== 0) {
      renderSelectedJob();
      return;
    }

    var executionRunId = "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = Math.random() * 16 | 0;
      return (c === "x" ? r : (r & 3 | 8)).toString(16);
    });
    recordExecution(job, executionRunId, "BUILD_STARTED", { message: "Approved timeline build requested." });
    buildInProgress = true;
    buildButton.disabled = true;
    buildButton.textContent = "Preparing approved edit…";
    planMessage.textContent = "Loading the saved approval manifest and checking source timing…";

    fetch(API_BASE + "/premiere/jobs/" + encodeURIComponent(job.job_id) + "/manifest", {
      method: "GET",
      cache: "no-store",
      credentials: "omit"
    }).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok) throw new Error(data.detail || ("Backend returned " + response.status));
        return data;
      });
    }).then(function (manifest) {
      if (!manifest || manifest.job_id !== job.job_id) {
        throw new Error("The backend returned a manifest for a different editing job.");
      }
      if (manifest.pending_count !== 0 ||
          manifest.reviewed_count !== manifest.total_suggestions ||
          manifest.total_suggestions !== job.total_suggestions ||
          manifest.approved_count !== job.approved_count) {
        throw new Error("The saved approval manifest no longer matches the fully reviewed job. Refresh the approved plans and review the job again.");
      }
      if (typeof manifest.source_path !== "string" || !manifest.source_path ||
          !Array.isArray(manifest.kept_ranges) ||
          manifest.kept_ranges.length < 1 || manifest.kept_ranges.length > 500 ||
          !isFinite(Number(manifest.kept_duration_seconds)) ||
          Number(manifest.kept_duration_seconds) <= 0) {
        throw new Error("The backend manifest is missing a valid source path, timeline range list, or expected duration.");
      }

      var previousEnd = null;
      manifest.kept_ranges.forEach(function (range, index) {
        if (!range || !/^\d+$/.test(String(range.start_ticks)) ||
            !/^\d+$/.test(String(range.end_ticks))) {
          throw new Error("Timeline segment " + (index + 1) + " has invalid Premiere tick values.");
        }
        var startTicks = Number(range.start_ticks);
        var endTicks = Number(range.end_ticks);
        if (!isFinite(startTicks) || !isFinite(endTicks) ||
            endTicks <= startTicks ||
            (previousEnd !== null && startTicks < previousEnd)) {
          throw new Error("Timeline segments are invalid, overlapping, or out of source order.");
        }
        previousEnd = endTicks;
      });

      var segmentCount = manifest.kept_ranges.length;
      var summary = "Create a NEW Premiere sequence from the saved, approved edit?\n\n" +
        "Source: " + manifest.source_filename + "\n" +
        "Approved cuts: " + manifest.approved_count + "\n" +
        "Kept timeline segments: " + segmentCount + "\n" +
        "Expected duration: " + manifest.kept_duration_seconds + " seconds\n\n" +
        "Existing sequences and source media will not be removed. Premiere will add subclips and save the project.";
      if (!window.confirm(summary)) {
        buildInProgress = false;
        recordExecution(job, executionRunId, "CANCELLED", { message: "User cancelled before Premiere execution." });
        planMessage.textContent = "Timeline build cancelled. No sequence was created.";
        buildButton.textContent = "Build Approved Timeline";
        updateBuildState();
        return;
      }

      var ranges = manifest.kept_ranges.map(function (range) {
        return range.start_ticks + "," + range.end_ticks;
      }).join(";");
      // Stable per-job name makes retries idempotent in Premiere.
      var uniqueName = manifest.sequence_name + " - CSAI-" + job.job_id.substring(0, 8);
      var fields = [
        manifest.job_id,
        manifest.source_path,
        uniqueName,
        manifest.has_audio ? "1" : "0",
        ranges
      ];
      var payload = fields.map(function (value) {
        return encodeURIComponent(String(value));
      }).join("|");
      var script = "$._CreatorStudioAI.buildApprovedSequence(" + JSON.stringify(payload) + ")";

      planMessage.textContent = "Premiere is creating the new sequence from the approved source ranges. Please do not close Premiere.";
      window.CreatorStudioCEP.evalScript(script, function (raw) {
        var responseParts = String(raw || "").split(/\r?\n/);
        var executionStatus = classifyExecution(raw);
        recordExecution(job, executionRunId, executionStatus, {
          sequence_name: (executionStatus === "FAILED_PARTIAL" || executionStatus === "RECOVERY_REQUIRED") ? "" : (responseParts[1] || ""),
          created_segments: executionStatus === "SUCCESS_TRACKS_VERIFIED" ? (parseInt(responseParts[2], 10) || 0) :
            (executionStatus === "FAILED_PARTIAL" || executionStatus === "RECOVERY_REQUIRED") ? (parseInt(responseParts[1], 10) || 0) : 0,
          track_summary: executionStatus === "SUCCESS_TRACKS_VERIFIED" ? (responseParts[3] || "") : "",
          message: responseParts.slice((executionStatus === "FAILED_PARTIAL" || executionStatus === "RECOVERY_REQUIRED") ? 2 : 3).join(" ").substring(0, 1800)
        });
        buildInProgress = false;
        buildButton.textContent = "Build Approved Timeline";
        updateBuildState();

        if (raw && raw.indexOf("BUILT\n") === 0) {
          var parts = raw.split(/\r?\n/);
          planMessage.textContent = "Sequence created: " + parts[1] +
            ". Created " + parts[2] + " segments; track verification: " + (parts[3] || "not available") +
            ". Premiere save call returned without an error; confirm the project is saved in Premiere.";
          if (qualityReport) qualityReport.textContent = "Build-time checks passed. Run the timeline quality check for a separate read-only inspection of the created sequence.";
          return;
        }
        if (raw && raw.indexOf("CREATED_SAVE_WARNING\n") === 0) {
          var saveParts = raw.split(/\r?\n/);
          planMessage.textContent = "Sequence created: " + saveParts[1] +
            ". " + saveParts.slice(3).join(" ");
          return;
        }
        if (raw && raw.indexOf("CREATED_VERIFY_WARNING\n") === 0) {
          var verifyParts = raw.split(/\r?\n/);
          planMessage.textContent = "Sequence created, but needs timeline inspection: " +
            verifyParts[1] + ". " + verifyParts.slice(3).join(" ");
          return;
        }
        if (raw && raw.indexOf("EXISTING_SEQUENCE\n") === 0) {
          var existingParts = raw.split(/\r?\n/);
          planMessage.textContent = "No duplicate created. A sequence for this job already exists: " +
            existingParts[1] + ". Inspect it in Premiere before starting another edit.";
          return;
        }
        if (raw && raw.indexOf("RECOVERY_REQUIRED\n") === 0) {
          var recoveryParts = raw.split(/\r?\n/);
          planMessage.textContent = "Recovery required: Premiere already contains " + recoveryParts[1] +
            " generated subclip(s) from an earlier incomplete attempt. No duplicates were created. " +
            recoveryParts.slice(2).join(" ");
          return;
        }
        if (raw && raw.indexOf("FAILED_PARTIAL\n") === 0) {
          var partialParts = raw.split(/\r?\n/);
          planMessage.textContent = "Premiere stopped after creating " + partialParts[1] +
            " subclip(s). " + partialParts.slice(2).join(" ") +
            " Inspect the Project panel and remove only the identified generated subclips manually before retrying.";
          return;
        }
        if (raw && raw.indexOf("BUILD_BUSY\n") === 0) {
          planMessage.textContent = "A timeline build is already running in Premiere. Wait for it to finish.";
          return;
        }
        if (raw === "SAVE_COPY_FIRST") {
          planMessage.textContent = "Save a normal working project with File > Save As, then reconnect.";
          return;
        }
        if (raw && raw.indexOf("ERROR\n") === 0) {
          planMessage.textContent = "Premiere could not build the sequence: " + raw.substring(6);
          return;
        }
        planMessage.textContent = "Premiere returned an unexpected response: " + String(raw);
      });
    }).catch(function (error) {
      recordExecution(job, executionRunId, "MANIFEST_FAILED", { message: String(error && error.message ? error.message : error).substring(0, 1800) });
      buildInProgress = false;
      planMessage.textContent = "Could not prepare the approved edit: " +
        (error && error.message ? error.message : String(error));
      buildButton.textContent = "Build Approved Timeline";
      updateBuildState();
    });
  }


  function checkBackend(attempt) {
    attempt = attempt || 0;
    if (backendStatus) backendStatus.textContent = attempt === 0 ? "Local services: checking…" : "Local services: starting…";
    fetch(API_BASE + "/", { method: "GET", cache: "no-store", credentials: "omit" })
      .then(function (response) {
        if (!response.ok) throw new Error("Backend returned " + response.status);
        return response.json();
      })
      .then(function (data) {
        var appName = data && typeof data.app === "string" ? data.app.replace(/\s+/g, "").toLowerCase() : "";
        if (appName !== "creatorstudioai") throw new Error("Unexpected local service response");
        backendReady = true;
        if (backendStatus) backendStatus.textContent = "Local backend: ready";
        if (premiereConnected) {
          importButton.disabled = projectIsAutoSave;
          refreshApprovedJobs();
        }
        updateBuildState();
      })
      .catch(function () {
        backendReady = false;
        if (backendStatus) backendStatus.textContent = "Local backend: waiting for startup";
        importButton.disabled = true;
        updateBuildState();
        if (attempt < 11) {
          window.setTimeout(function () { checkBackend(attempt + 1); }, Math.min(5000, 1000 + attempt * 350));
        } else if (backendStatus) {
          backendStatus.textContent = "Local backend unavailable — run the one-time Windows startup setup";
        }
      });
  }

  function openFullStudio() {
    var cep = window.cep;
    if (cep && cep.util && typeof cep.util.openURLInDefaultBrowser === "function") {
      cep.util.openURLInDefaultBrowser("http://127.0.0.1:5173");
    } else {
      if (backendStatus) backendStatus.textContent = "Open Full Studio is unavailable in this CEP runtime.";
    }
  }


  function refreshDiagnosticStatus() {
    if (!diagnosticExportStatus || !premiereConnected) return;
    var script = "(typeof $._CreatorStudioAI !== 'undefined' && typeof $._CreatorStudioAI.getDiagnosticExportStatus === 'function') ? $._CreatorStudioAI.getDiagnosticExportStatus() : 'DIAGNOSTIC_STATUS\\nUNAVAILABLE'";
    window.CreatorStudioCEP.evalScript(script, function (raw) {
      var parts = String(raw || "").split(/\\r?\\n/);
      if (parts[0] !== "DIAGNOSTIC_STATUS") {
        diagnosticExportStatus.textContent = "Could not read Media Encoder status: " + String(raw || "No response");
        return;
      }
      diagnosticExportStatus.textContent = [
        "State: " + (parts[1] || "UNKNOWN"),
        "Media Encoder job ID: " + (parts[2] || "—"),
        "Captured sequence: " + (parts[4] || "—"),
        "Sequence ID: " + (parts[3] || "—"),
        "Output: " + (parts[7] || "—"),
        "Updated: " + (parts[8] || "—"),
        "Message: " + (parts[9] || "")
      ].join("\\n");
    });
  }

  function startDiagnosticExport() {
    if (!premiereConnected || projectIsAutoSave || !diagnosticExportButton) return;
    diagnosticExportButton.disabled = true;
    diagnosticExportButton.textContent = "Preparing diagnostic export…";
    diagnosticExportStatus.textContent = "Choose an existing .epr preset and a diagnostics parent folder in Premiere.";
    var script = "(typeof $._CreatorStudioAI !== 'undefined' && typeof $._CreatorStudioAI.startDiagnosticExport === 'function') ? $._CreatorStudioAI.startDiagnosticExport() : 'ERROR\\nDiagnostic export host code is unavailable. Restart Premiere and reconnect.'";
    window.CreatorStudioCEP.evalScript(script, function (raw) {
      diagnosticExportButton.disabled = projectIsAutoSave || !premiereConnected;
      diagnosticExportButton.textContent = "Render Diagnostic Copy";
      if (raw === "CANCELLED") {
        diagnosticExportStatus.textContent = "Diagnostic export cancelled. No export was queued.";
        return;
      }
      if (raw === "SAVE_COPY_FIRST") {
        diagnosticExportStatus.textContent = "Save a normal working project with File > Save As before exporting diagnostics.";
        diagnosticExportButton.disabled = true;
        return;
      }
      if (raw && raw.indexOf("DIAGNOSTIC_QUEUED\\n") === 0) {
        var fields = raw.split(/\\r?\\n/);
        diagnosticExportStatus.textContent = "State: QUEUED (not yet verified complete)\\nJob ID: " +
          (fields[1] || "—") + "\\nSequence ID: " + (fields[2] || "—") +
          "\\nSequence: " + (fields[3] || "—") + "\\nOutput: " + (fields[4] || "—") +
          "\\nUse Refresh Diagnostic Status to check terminal events.";
        return;
      }
      diagnosticExportStatus.textContent = "Diagnostic export was not queued: " + String(raw || "No response from Premiere.");
      refreshDiagnosticStatus();
    });
  }

  approvedJobSelect.addEventListener("change", renderSelectedJob);
  connectButton.addEventListener("click", connect);
  importButton.addEventListener("click", importMedia);
  refreshJobsButton.addEventListener("click", refreshApprovedJobs);
  buildButton.addEventListener("click", buildApprovedTimeline);
  if (inspectRecoveryButton) inspectRecoveryButton.addEventListener("click", inspectPremiereRecovery);
  if (openStudioButton) openStudioButton.addEventListener("click", openFullStudio);
  if (diagnosticExportButton) diagnosticExportButton.addEventListener("click", startDiagnosticExport);
  if (diagnosticStatusButton) diagnosticStatusButton.addEventListener("click", refreshDiagnosticStatus);

  updateBuildState();
  checkBackend(0);
  window.setTimeout(connect, 350);
}());
