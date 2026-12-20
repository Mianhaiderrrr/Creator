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

  function connect() {
    button.disabled = true;
    button.textContent = "Checking Premiere…";
    title.textContent = "Connecting";
    message.textContent = "Reading the active Premiere project. No project changes will be made.";
    var script = "$._CreatorStudioAI.getStatus()";
    window.CreatorStudioCEP.evalScript(script, function (raw) {
      button.disabled = false;
      button.textContent = "Connect to Premiere";
      if (!raw || raw === "EvalScript error.") {
        showFailure(raw || "Empty response from Premiere.");
        return;
      }
      var result;
      try { result = JSON.parse(raw); }
      catch (e) { showFailure("Unexpected response from Premiere: " + raw); return; }
      if (!result.ok) { showFailure(result.error || "Premiere reported an error."); return; }

      dot.className = "dot ok";
      title.textContent = "Connected to Premiere Pro";
      message.textContent = "The panel can read the active project. This connection test did not modify your timeline.";
      document.getElementById("projectName").textContent = result.projectName || "Untitled / not saved";
      document.getElementById("projectPath").textContent = result.projectPath || "Project path not available";
      document.getElementById("sequenceName").textContent = result.activeSequence ? "Sequence: " + result.activeSequence : "No active sequence";
      document.getElementById("premiereVersion").textContent = "Premiere version: " + (result.premiereVersion || "Unknown");
      card.className = "project-card";
    });
  }

  button.addEventListener("click", connect);
}());
