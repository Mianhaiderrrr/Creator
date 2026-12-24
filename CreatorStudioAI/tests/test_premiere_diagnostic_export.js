"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const hostPath = path.join(__dirname, "..", "premiere_automation", "cep_extension", "host.jsx");
const source = fs.readFileSync(hostPath, "utf8");

function harness(options = {}) {
  const callbacks = {};
  const calls = { encode: [], startBatch: 0, save: 0, launch: 0 };
  const sequence = {
    name: "Diagnostic Sequence",
    sequenceID: "sequence-abc-123",
    getExportFileExtension: () => "mp4"
  };
  const project = {
    path: Object.prototype.hasOwnProperty.call(options, "projectPath") ? options.projectPath : "C:\\CreatorStudioAI\\projects\\working.prproj",
    activeSequence: options.noSequence ? null : sequence,
    save: () => { calls.save += 1; }
  };
  function MockFile(filePath) {
    this.fsName = String(filePath || "");
    this.name = this.fsName.split(/[\\/]/).pop();
    this.exists = this.fsName === "C:\\presets\\review.epr" ? !options.missingPreset : false;
  }
  MockFile.openDialog = () => options.cancelPreset ? null : { fsName: "C:\\presets\\review.epr" };
  function MockFolder(folderPath) {
    this.fsName = String(folderPath || "");
    this.exists = this.fsName === "D:\\Diagnostics\\CreatorStudioAI_Diagnostics";
    this.create = () => true;
  }
  MockFolder.selectDialog = () => options.cancelFolder ? null : { fsName: "D:\\Diagnostics" };
  const encoder = {
    ENCODE_ENTIRE: 0,
    bind: (event, callback) => { callbacks[event] = callback; },
    launchEncoder: () => { calls.launch += 1; return 0; },
    encodeSequence: (...args) => { calls.encode.push(args); return options.queueFailure ? 0 : "AME-JOB-42"; },
    startBatch: () => { calls.startBatch += 1; }
  };
  const context = {
    app: { project, encoder },
    File: MockFile,
    Folder: MockFolder,
    $: { _CreatorStudioAI: {} },
    Math, Date, isFinite
  };
  vm.runInNewContext(source, context, { filename: "host.jsx" });
  return { host: context.$._CreatorStudioAI, callbacks, calls, project, sequence };
}

{
  const h = harness();
  const result = h.host.startDiagnosticExport();
  assert.match(result, /^DIAGNOSTIC_QUEUED\nAME-JOB-42\nsequence-abc-123\n/);
  assert.equal(h.calls.launch, 1);
  assert.equal(h.calls.startBatch, 1);
  assert.equal(h.calls.save, 0, "diagnostic export must not save or mutate the project");
  assert.equal(h.calls.encode.length, 1);
  assert.equal(h.calls.encode[0][0], h.sequence, "must queue the exact captured active sequence");
  assert.equal(h.calls.encode[0][3], 0, "must encode the entire sequence");
  assert.equal(h.calls.encode[0][4], 0, "must not auto-remove the queue item");
  assert.match(h.calls.encode[0][1], /CreatorStudioAI_Diagnostics/);
  assert.match(h.calls.encode[0][2], /review\.epr$/);

  h.callbacks.onEncoderJobProgress("OTHER-JOB", "50%");
  assert.match(h.host.getDiagnosticExportStatus(), /\nQUEUED\n/);
  h.callbacks.onEncoderJobProgress("AME-JOB-42", "50%");
  assert.match(h.host.getDiagnosticExportStatus(), /\nIN_PROGRESS\n/);
  h.callbacks.onEncoderJobComplete("AME-JOB-42", "D:\\Diagnostics\\CreatorStudioAI_Diagnostics\\render.mp4");
  const completed = h.host.getDiagnosticExportStatus();
  assert.match(completed, /\nCOMPLETED_EVENT\n/);
  assert.match(completed, /Media Encoder reported completion/);
  assert.match(completed, /render\.mp4/);
  assert.equal(h.calls.save, 0);
}

for (const options of [
  { projectPath: "" },
  { projectPath: "C:\\CreatorStudioAI\\Auto-Save\\working.prproj" },
  { noSequence: true },
  { missingPreset: true },
  { queueFailure: true }
]) {
  const h = harness(options);
  const result = h.host.startDiagnosticExport();
  assert.ok(result === "SAVE_COPY_FIRST" || result.startsWith("ERROR\n"));
  assert.equal(h.calls.save, 0);
  assert.equal(h.calls.startBatch, 0);
}

{
  const h = harness({ cancelPreset: true });
  assert.equal(h.host.startDiagnosticExport(), "CANCELLED");
  assert.equal(h.calls.encode.length, 0);
}
{
  const h = harness({ cancelFolder: true });
  assert.equal(h.host.startDiagnosticExport(), "CANCELLED");
  assert.equal(h.calls.encode.length, 0);
}

process.stdout.write("Premiere diagnostic export host tests passed: exact sequence capture, selected preset/output folder, no overwrite path, queue acceptance, event correlation, completion state, cancellation, invalid project/preset/sequence, and no project save.\n");
