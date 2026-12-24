"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const hostPath = path.join(__dirname, "..", "premiere_automation", "cep_extension", "host.jsx");
const hostSource = fs.readFileSync(hostPath, "utf8");
const jobId = "12345678-1234-4234-8234-123456789abc";
const sourcePath = "C:\\\\CreatorStudioAI\\\\media\\\\sample.mp4";

function createHarness(options = {}) {
  const projectItem = {
    type: "CLIP",
    getMediaPath: () => sourcePath,
    createSubClip: (name) => ({ name })
  };
  const rootItem = { children: { numItems: 1, 0: projectItem } };
  const sequence = {
    name: "CreatorStudio Test",
    sequenceID: "sequence-123",
    videoTracks: [{ clips: { numItems: options.videoCount ?? 2 } }],
    audioTracks: [{ clips: { numItems: options.audioCount ?? 2 } }]
  };
  const project = {
    path: "C:\\\\CreatorStudioAI\\\\projects\\\\test.prproj",
    rootItem,
    activeSequence: null,
    importFiles: () => true,
    createNewSequenceFromClips: () => sequence,
    openSequence: () => {
      if (!options.activeSequenceMismatch) project.activeSequence = sequence;
    },
    save: () => {
      if (options.saveFails) throw new Error("save failed");
    }
  };
  class MockFile {
    constructor(filePath) {
      this.fsName = filePath;
      this.exists = true;
      this.name = path.basename(filePath);
    }
  }
  const context = {
    app: { project },
    File: MockFile,
    $: { _CreatorStudioAI: {} },
    decodeURIComponent,
    encodeURIComponent
  };
  vm.runInNewContext(hostSource, context, { filename: "host.jsx" });
  return context.$._CreatorStudioAI;
}

function payload({ audio = true, ranges = "0,100;100,200" } = {}) {
  return [jobId, sourcePath, "CreatorStudio Test", audio ? "1" : "0", ranges]
    .map(encodeURIComponent)
    .join("|");
}

const success = createHarness().buildApprovedSequence(payload());
assert.match(success, /^BUILT\\n/);
assert.match(success, /video=2;audio=2/);

const activeMismatch = createHarness({ activeSequenceMismatch: true })
  .buildApprovedSequence(payload());
assert.match(activeMismatch, /^CREATED_VERIFY_WARNING\\n/);
assert.match(activeMismatch, /new sequence is active/);

const audioMismatch = createHarness({ audioCount: 1 })
  .buildApprovedSequence(payload());
assert.match(audioMismatch, /^CREATED_VERIFY_WARNING\\n/);
assert.match(audioMismatch, /Expected 2 audio clips/);

const invalidRange = createHarness().buildApprovedSequence(
  payload({ ranges: "100,100" })
);
assert.match(invalidRange, /^ERROR\\n/);
assert.match(invalidRange, /zero or negative duration/);

const saveFailure = createHarness({ saveFails: true })
  .buildApprovedSequence(payload());
assert.match(saveFailure, /^CREATED_SAVE_WARNING\\n/);

process.stdout.write("Premiere host tests passed: success, active-sequence mismatch, audio mismatch, invalid range, save failure.\\n");
