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
  const subclipCalls = [];
  let sequenceCreationCalls = 0;
  let saveCalls = 0;
  const rootChildren = [];
  const rootItem = { children: rootChildren };
  Object.defineProperty(rootItem.children, "numItems", { get: () => rootChildren.length });
  const projectItem = {
    type: options.numericProjectItemType ? 1 : "CLIP",
    name: "sample.mp4",
    getMediaPath: () => sourcePath,
    createSubClip: (...args) => {
      subclipCalls.push(args);
      if (options.subclipFailsAt === subclipCalls.length) return null;
      const subclip = { name: args[0] };
      rootChildren.push(subclip);
      return subclip;
    }
  };
  rootChildren.push(projectItem);
  const sequence = {
    name: "CreatorStudio Test",
    sequenceID: "sequence-123",
    timebase: "8467200000",
    videoTracks: [{
      clips: {
        numItems: options.videoCount ?? 2,
        0: { start: { seconds: 0 }, end: { seconds: 1 } },
        1: {
          start: { seconds: options.videoGap ? 1.2 : 1 },
          end: { seconds: 2 }
        }
      }
    }],
    audioTracks: [{
      clips: {
        numItems: options.audioCount ?? 2,
        0: { start: { seconds: 0 }, end: { seconds: 1 } },
        1: {
          start: { seconds: options.audioGap ? 1.2 : 1 },
          end: { seconds: 2 }
        }
      }
    }]
  };
  const sequenceCollection = { numSequences: options.preExistingSequence ? 1 : 0 };
  if (options.preExistingSequence) sequenceCollection[0] = {
    name: "CreatorStudio Test",
    sequenceID: "sequence-existing"
  };
  const project = {
    path: options.autoSave ? "C:\\\\CreatorStudioAI\\\\Auto-Save\\\\test.prproj" :
      "C:\\\\CreatorStudioAI\\\\projects\\\\test.prproj",
    sequences: sequenceCollection,
    rootItem,
    activeSequence: null,
    importFiles: () => true,
    createNewSequenceFromClips: (name, clips) => {
      sequenceCreationCalls += 1;
      assert.equal(name, "CreatorStudio Test");
      if (options.sequenceFails) return null;
      if (options.expectedClipCount !== undefined) {
        assert.equal(clips.length, options.expectedClipCount);
      }
      sequenceCollection[sequenceCollection.numSequences] = sequence;
      sequenceCollection.numSequences += 1;
      return sequence;
    },
    openSequence: () => {
      if (!options.activeSequenceMismatch) project.activeSequence = sequence;
    },
    save: () => {
      saveCalls += 1;
      if (options.saveFails) throw new Error("save failed");
    }
  };
  class MockFile {
    constructor(filePath) {
      this.fsName = filePath;
      this.exists = !options.sourceMissing;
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
  return {
    host: context.$._CreatorStudioAI,
    subclipCalls,
    get sequenceCreationCalls() { return sequenceCreationCalls; },
    get saveCalls() { return saveCalls; }
  };
}

function payload({ audio = true, ranges = "0,254016000000;254016000000,508032000000", id = jobId } = {}) {
  return [id, sourcePath, "CreatorStudio Test", audio ? "1" : "0", ranges]
    .map(encodeURIComponent)
    .join("|");
}

const toleranceHarness = createHarness();
assert.equal(
  toleranceHarness.host._getFrameToleranceSeconds({ timebase: "8467200000" }),
  0.025,
  "30fps verification tolerance should be 0.75 frame"
);
assert.equal(
  toleranceHarness.host._getFrameToleranceSeconds({}),
  0.05,
  "unknown sequence timebase should use conservative fallback"
);

const successHarness = createHarness({ expectedClipCount: 2 });
const success = successHarness.host.buildApprovedSequence(payload());
assert.match(success, /^BUILT\n/);
assert.match(success, /video=2;audio=2/);
assert.equal(successHarness.subclipCalls.length, 2);
assert.deepEqual(successHarness.subclipCalls[0].slice(1), ["0", "254016000000", 1, 1, 1]);
assert.equal(successHarness.sequenceCreationCalls, 1);
assert.equal(successHarness.saveCalls, 1);

const numericTypeHarness = createHarness({ numericProjectItemType: true, expectedClipCount: 2 });
assert.match(
  numericTypeHarness.host.buildApprovedSequence(payload()),
  /^BUILT\\n/,
  "project item lookup must work when Premiere exposes ProjectItem.type as a number"
);

const activeMismatch = createHarness({ activeSequenceMismatch: true })
  .host.buildApprovedSequence(payload());
assert.ok(activeMismatch.startsWith("CREATED_VERIFY_WARNING\n"));
assert.match(activeMismatch, /new sequence is active/);

const audioMismatch = createHarness({ audioCount: 1 })
  .host.buildApprovedSequence(payload());
assert.ok(audioMismatch.startsWith("CREATED_VERIFY_WARNING\n"));
assert.match(audioMismatch, /Expected 2 audio clips/);

const videoMismatch = createHarness({ videoCount: 1 })
  .host.buildApprovedSequence(payload());
assert.ok(videoMismatch.startsWith("CREATED_VERIFY_WARNING\n"));
assert.match(videoMismatch, /Expected 2 video clips/);

const videoPositionMismatch = createHarness({ videoGap: true })
  .host.buildApprovedSequence(payload());
assert.ok(videoPositionMismatch.startsWith("CREATED_VERIFY_WARNING\n"));
assert.match(videoPositionMismatch, /Video timeline verification: Clip 2 is not at its expected timeline position/);

const audioPositionMismatch = createHarness({ audioGap: true })
  .host.buildApprovedSequence(payload());
assert.ok(audioPositionMismatch.startsWith("CREATED_VERIFY_WARNING\n"));
assert.match(audioPositionMismatch, /Audio timeline verification: Clip 2 is not at its expected timeline position/);

const silentHarness = createHarness({ expectedClipCount: 2 });
const silent = silentHarness.host.buildApprovedSequence(payload({ audio: false }));
assert.match(silent, /^BUILT\n/);
assert.match(silent, /video=2;audio=0/);
assert.deepEqual(silentHarness.subclipCalls[0].slice(1), ["0", "254016000000", 1, 1, 0]);
assert.equal(silentHarness.subclipCalls[0][4], 1, "video-only sources must retain subclip video");
assert.equal(silentHarness.subclipCalls[0][5], 0, "video-only sources must disable subclip audio");

const invalidRange = createHarness().host.buildApprovedSequence(
  payload({ ranges: "100,100" })
);
assert.match(invalidRange, /^ERROR\n/);
assert.match(invalidRange, /zero or negative duration/);

const overlappingRanges = createHarness().host.buildApprovedSequence(
  payload({ ranges: "0,150;100,200" })
);
assert.match(overlappingRanges, /^ERROR\n/);
assert.match(overlappingRanges, /overlap or are not in chronological order/);

const malformedJob = createHarness().host.buildApprovedSequence(
  payload({ id: "not-a-uuid" })
);
assert.match(malformedJob, /^ERROR\n/);
assert.match(malformedJob, /Invalid transcription job ID/);

const saveFailure = createHarness({ saveFails: true }).host.buildApprovedSequence(payload());
assert.match(saveFailure, /^CREATED_SAVE_WARNING\n/);

const subclipFailureHarness = createHarness({ subclipFailsAt: 2 });
const subclipFailure = subclipFailureHarness.host.buildApprovedSequence(payload());
assert.match(subclipFailure, /^FAILED_PARTIAL\n1\n/);
assert.equal(subclipFailureHarness.sequenceCreationCalls, 0);

const sequenceFailureHarness = createHarness({ sequenceFails: true });
const sequenceFailure = sequenceFailureHarness.host.buildApprovedSequence(payload());
assert.match(sequenceFailure, /^FAILED_PARTIAL\n2\n/);
assert.equal(sequenceFailureHarness.saveCalls, 0);

const missingSource = createHarness({ sourceMissing: true })
  .host.buildApprovedSequence(payload());
assert.match(missingSource, /^ERROR\n/);
assert.match(missingSource, /source-media file does not exist/);

const autosave = createHarness({ autoSave: true }).host.buildApprovedSequence(payload());
assert.equal(autosave, "SAVE_COPY_FIRST");

const tooManyRanges = createHarness().host.buildApprovedSequence(
  payload({ ranges: Array.from({ length: 501 }, (_, i) => (i * 2) + "," + ((i * 2) + 1)).join(";") })
);
assert.match(tooManyRanges, /^ERROR\n/);
assert.match(tooManyRanges, /Invalid timeline segment count/);

const cleanInspectionHarness = createHarness();
const cleanInspection = cleanInspectionHarness.host.inspectRecovery(
  encodeURIComponent("12345678-1234-4234-8234-123456789abc") + "|" +
  encodeURIComponent("CreatorStudio Test") + "|1|" +
  encodeURIComponent("0,254016000000;254016000000,508032000000") + "|2"
);
assert.match(cleanInspection, /^RECOVERY_REPORT\nNO_PRIOR_BUILD\n0\n0\n2\n/);
assert.equal(cleanInspectionHarness.subclipCalls.length, 0);
assert.equal(cleanInspectionHarness.sequenceCreationCalls, 0);

const orphanInspectionHarness = createHarness({ subclipFailsAt: 2 });
orphanInspectionHarness.host.buildApprovedSequence(payload());
const orphanInspection = orphanInspectionHarness.host.inspectRecovery(
  encodeURIComponent("12345678-1234-4234-8234-123456789abc") + "|" +
  encodeURIComponent("CreatorStudio Test") + "|1|" +
  encodeURIComponent("0,254016000000;254016000000,508032000000") + "|2"
);
assert.match(orphanInspection, /^RECOVERY_REPORT\nORPHANED_SUBCLIPS\n0\n1\n2\n/);
assert.equal(orphanInspectionHarness.subclipCalls.length, 2, "inspection must not create more subclips");
assert.equal(orphanInspectionHarness.sequenceCreationCalls, 0, "inspection must not create a sequence");

const mismatchedTimelineHarness = createHarness({ videoGap: true, expectedClipCount: 2 });
mismatchedTimelineHarness.host.buildApprovedSequence(payload());
const mismatchedTimelineInspection = mismatchedTimelineHarness.host.inspectRecovery(
  encodeURIComponent("12345678-1234-4234-8234-123456789abc") + "|" +
  encodeURIComponent("CreatorStudio Test") + "|1|" +
  encodeURIComponent("0,254016000000;254016000000,508032000000") + "|2"
);
assert.ok(mismatchedTimelineInspection.startsWith(["RECOVERY_REPORT", "SEQUENCE_TIMELINE_MISMATCH", ""].join("\n")));
assert.ok(mismatchedTimelineInspection.indexOf("Video: Clip 2 is not at its expected timeline position") >= 0);
assert.equal(mismatchedTimelineHarness.sequenceCreationCalls, 1, "inspection must not create another sequence");

const completedInspectionHarness = createHarness({ expectedClipCount: 2 });
completedInspectionHarness.host.buildApprovedSequence(payload());
const completedInspection = completedInspectionHarness.host.inspectRecovery(
  encodeURIComponent("12345678-1234-4234-8234-123456789abc") + "|" +
  encodeURIComponent("CreatorStudio Test") + "|1|" +
  encodeURIComponent("0,254016000000;254016000000,508032000000") + "|2"
);
assert.match(completedInspection, /^RECOVERY_REPORT\nCLEAN\n1\n2\n2\n/);
assert.equal(completedInspectionHarness.sequenceCreationCalls, 1, "inspection must not create a duplicate sequence");
assert.equal(completedInspectionHarness.subclipCalls.length, 2, "inspection must not create duplicate subclips");

const existingHarness = createHarness({ preExistingSequence: true });
const existingResult = existingHarness.host.buildApprovedSequence(payload());
assert.match(existingResult, /^EXISTING_SEQUENCE\n/);
assert.equal(existingHarness.subclipCalls.length, 0);
assert.equal(existingHarness.sequenceCreationCalls, 0);

const retryHarness = createHarness({ expectedClipCount: 2 });
assert.match(retryHarness.host.buildApprovedSequence(payload()), /^BUILT\n/);
assert.match(retryHarness.host.buildApprovedSequence(payload()), /^EXISTING_SEQUENCE\n/);
assert.equal(retryHarness.sequenceCreationCalls, 1);

const partialSubclipHarness = createHarness({ subclipFailsAt: 2 });
const partialSubclip = partialSubclipHarness.host.buildApprovedSequence(payload());
assert.match(partialSubclip, /^FAILED_PARTIAL\n1\n/);
assert.equal(partialSubclipHarness.sequenceCreationCalls, 0);
assert.match(partialSubclipHarness.host.buildApprovedSequence(payload()), /^RECOVERY_REQUIRED\n1\n/);
assert.equal(partialSubclipHarness.subclipCalls.length, 2, "retry must not create duplicate orphaned subclips");

const partialSequenceHarness = createHarness({ sequenceFails: true });
const partialSequence = partialSequenceHarness.host.buildApprovedSequence(payload());
assert.match(partialSequence, /^FAILED_PARTIAL\n2\n/);
assert.equal(partialSequenceHarness.saveCalls, 0);
assert.match(partialSequenceHarness.host.buildApprovedSequence(payload()), /^RECOVERY_REQUIRED\n2\n/);
assert.equal(partialSequenceHarness.subclipCalls.length, 2, "retry must not duplicate subclips after sequence creation failure");

process.stdout.write(
  "Premiere host tests passed: sequence success, tick/audio flags, active-sequence mismatch, " +
  "video/audio count and timeline-position mismatch, idempotent retry, partial failure recovery, invalid/overlapping ranges, malformed job, save failure, " +
  "subclip/sequence failure, missing source, Auto-Save guard, and segment limit.\n"
);
