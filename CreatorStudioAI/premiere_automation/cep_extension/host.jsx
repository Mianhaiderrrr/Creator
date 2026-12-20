/* CreatorStudio AI host-side ExtendScript adapter.
   Premiere Pro 23.x / CEP 11 compatibility test only.
   This file intentionally exposes read-only status; it does not edit projects. */
if (!$._CreatorStudioAI) {
  $._CreatorStudioAI = {};
}

$._CreatorStudioAI.getStatus = function () {
  try {
    if (typeof app === "undefined" || !app.project) {
      return JSON.stringify({ ok: false, error: "No active Premiere project is available." });
    }
    var project = app.project;
    var projectName = "";
    var projectPath = "";
    var activeSequence = "";
    var premiereVersion = "";

    try { projectName = project.name || ""; } catch (nameError) {}
    try { projectPath = project.path || ""; } catch (pathError) {}
    try {
      if (project.activeSequence) {
        activeSequence = project.activeSequence.name || "";
      }
    } catch (sequenceError) {}
    try { premiereVersion = app.version || ""; } catch (versionError) {}

    return JSON.stringify({
      ok: true,
      projectName: projectName,
      projectPath: projectPath,
      activeSequence: activeSequence,
      premiereVersion: premiereVersion
    });
  } catch (error) {
    return JSON.stringify({ ok: false, error: String(error) });
  }
};
