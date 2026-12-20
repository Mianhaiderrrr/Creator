(function () {
  "use strict";
  var button = document.getElementById("connectButton");
  var dot = document.getElementById("statusDot");
  var title = document.getElementById("statusTitle");
  var message = document.getElementById("statusMessage");
  var card = document.getElementById("projectCard");

  function showFailure(reason) {
    dot.className = "dot bad";
    title.textContent = "Connection failed";
    message.textContent = String(reason || "Premiere did not return a response.");
    card.className = "project-card hidden";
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
      card.className = "project-card";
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
    dot.className = "dot ok";
    title.textContent = "Connected to Premiere Pro";
    message.textContent = "The panel read the active project successfully. No timeline or project changes were made.";
    document.getElementById("projectName").textContent = fields[0] || "Untitled / not saved";
    document.getElementById("projectPath").textContent = fields[1] || "Project path not available";
    document.getElementById("sequenceName").textContent = fields[2] ? "Sequence: " + fields[2] : "No active sequence";
    document.getElementById("premiereVersion").textContent = "Premiere version: " + (fields[3] || "Unknown");
    card.className = "project-card";
  }

  function connect() {
    button.disabled = true;
    button.textContent = "Checking Premiere…";
    title.textContent = "Testing ExtendScript";
    message.textContent = "Running a harmless host-runtime check. No project changes will be made.";

    // First isolate the CEP-to-ExtendScript transport from the project script.
    window.CreatorStudioCEP.evalScript("1+1", function (ping) {
      if (ping !== "2") {
        button.disabled = false;
        button.textContent = "Connect to Premiere";
        showFailure("The basic ExtendScript test failed (" + String(ping) + "). Check that Premiere is fully open and try again.");
        return;
      }

      title.textContent = "Reading Premiere project";
      message.textContent = "Basic ExtendScript execution works. Checking whether CreatorStudio AI host.jsx loaded.";

      var script = "(typeof $._CreatorStudioAI !== 'undefined' && typeof $._CreatorStudioAI.getStatus === 'function') ? $._CreatorStudioAI.getStatus() : 'HOST_SCRIPT_NOT_LOADED'";
      window.CreatorStudioCEP.evalScript(script, function (raw) {
        button.disabled = false;
        button.textContent = "Connect to Premiere";

        if (!raw || raw === "EvalScript error.") {
          showFailure("Basic ExtendScript works, but the CreatorStudio AI host script failed. Verify the CEP manifest ScriptPath and host.jsx, then restart Premiere.");
          return;
        }
        if (raw === "HOST_SCRIPT_NOT_LOADED") {
          showFailure("Premiere can execute ExtendScript, but host.jsx was not loaded by the CEP manifest. Check the installed extension files and restart Premiere.");
          return;
        }
        showConnected(raw);
      });
    });
  }

  button.addEventListener("click", connect);
}());
