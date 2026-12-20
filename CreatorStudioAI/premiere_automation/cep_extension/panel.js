(function () {
  "use strict";
  var connectButton = document.getElementById("connectButton");
  var importButton = document.getElementById("importButton");
  var dot = document.getElementById("statusDot");
  var title = document.getElementById("statusTitle");
  var message = document.getElementById("statusMessage");
  var card = document.getElementById("projectCard");
  var safetyNote = document.getElementById("projectSafety");
  var importMessage = document.getElementById("importMessage");

  function showFailure(reason) {
    dot.className = "dot bad";
    title.textContent = "Connection failed";
    message.textContent = String(reason || "Premiere did not return a response.");
    card.className = "project-card hidden";
    importButton.disabled = true;
  }

  function showConnected(raw) {
    if (raw === "NO_PROJECT") {
      dot.className = "dot ok";
      title.textContent = "Connected to Premiere Pro";
      message.textContent = "ExtendScript is responding, but no active project is open. Open or create a Premiere project and connect again.";
      document.getElementById("projectName").textContent = "No active project";
      document.getElementById("projectPath").textContent = "Open or create a project in Premiere.";
      document.getElementById("sequenceName").textContent = "No active sequence";
      document.getElementById("premiereVersion").textContent = "";
      safetyNote.textContent = "Open a project before importing media.";
      card.className = "project-card";
      importButton.disabled = true;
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
    var isAutoSave = fields[4] === "1";

    dot.className = "dot ok";
    title.textContent = "Connected to Premiere Pro";
    message.textContent = "Premiere project access verified.";
    document.getElementById("projectName").textContent = fields[0] || "Untitled / not saved";
    document.getElementById("projectPath").textContent = fields[1] || "Project path not available";
    document.getElementById("sequenceName").textContent = fields[2] ? "Sequence: " + fields[2] : "No active sequence";
    document.getElementById("premiereVersion").textContent = "Premiere version: " + (fields[3] || "Unknown");
    card.className = "project-card";

    if (isAutoSave) {
      safetyNote.textContent = "This project is inside an Auto-Save folder. In Premiere, use File > Save As to create a normal working copy before importing media. Import is disabled for this recovery project.";
      importButton.disabled = true;
    } else {
      safetyNote.textContent = "Ready. Imported media goes into the Premiere Project panel only; this action does not place clips on the timeline.";
      importButton.disabled = false;
    }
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
    importMessage.textContent = "Premiere will open a native file picker. Choose only the media you want added to this project.";

    var script = "(typeof $._CreatorStudioAI !== 'undefined' && typeof $._CreatorStudioAI.importMedia === 'function') ? $._CreatorStudioAI.importMedia() : 'IMPORT_SCRIPT_NOT_LOADED'";
    window.CreatorStudioCEP.evalScript(script, function (raw) {
      importButton.textContent = "Import Media to Project";
      importButton.disabled = false;

      if (raw === "CANCELLED") {
        importMessage.textContent = "Import cancelled. No media was added.";
        return;
      }
      if (raw === "SAVE_COPY_FIRST") {
        importMessage.textContent = "Save a normal working copy with File > Save As before importing. Auto-Save projects are protected.";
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
        importMessage.textContent = "Premiere accepted " + count + " media file(s). Check the Project panel. Nothing was placed on the timeline.";
        return;
      }
      if (raw.indexOf("ERROR\n") === 0) {
        importMessage.textContent = raw.substring(6);
        return;
      }
      importMessage.textContent = "Unexpected response from Premiere: " + String(raw);
    });
  }

  connectButton.addEventListener("click", connect);
  importButton.addEventListener("click", importMedia);
}());
