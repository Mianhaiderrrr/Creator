# CreatorStudio AI — Premiere Pro 23.x CEP adapter

Compatibility adapter for Premiere Pro 23.2.0 (CEP 11). The CEP layer remains isolated from the AI planner so the integration can move to a newer extension platform without changing the editing engine.

## Current functionality

- Connect to Premiere Pro and inspect the active project.
- Import user-selected media into the Project panel.
- Retrieve completed CreatorStudio AI jobs with saved editing decisions from the local FastAPI backend.
- Refuse timeline building when any editing suggestion is still pending.
- Build a new Premiere sequence from frame-aligned keep-ranges derived only from approved or modified decisions.
- Keep rejected ranges in the video; remove only explicitly approved/modified ranges.
- Create source subclips and a new sequence. Existing sequences and original source files are not removed.
- Open the new sequence and save the Premiere project after a successful build.

## CreatorStudio AI workflow

1. Import the video into the CreatorStudio AI frontend.
2. Transcribe it and generate the editing plan.
3. Review every suggestion: approve, reject, or modify it.
4. Save all decisions in the frontend.
5. Open Premiere Pro with a normal saved working project.
6. In the CEP panel, click **Connect to Premiere**.
7. Click **Refresh Approved Plans**, select the saved job, and inspect its review status.
8. Click **Build Approved Timeline** and confirm the summary.

The panel only enables timeline building when all suggestions have an explicit saved decision. If any suggestion remains pending, finish the review in CreatorStudio AI and refresh the list.

## Local backend bridge

The panel calls these loopback-only FastAPI routes:

- `GET /premiere/approved-jobs`
- `GET /premiere/jobs/{job_id}/manifest`

The manifest is generated server-side from `approved_edits.json`, `cut_plan.json`, and the source media metadata. Time ranges are snapped to source frame boundaries and represented as Premiere ticks (254016000000 ticks/second).

The CEP file-origin is allowed by the local CORS middleware as `null`; the backend must remain bound to `127.0.0.1`, not a public or LAN interface.

## Timeline construction

The host adapter uses the Premiere Pro 23.x ExtendScript object model:

- `ProjectItem.createSubClip()` to create a separate subclip for each kept source range. The call follows Adobe's PProPanel sample flag order: `hasHardBoundaries, takeVideo, takeAudio`, so video-only source files retain their picture stream.
- `Project.createNewSequenceFromClips()` to build a new sequence from those subclips.
- `Project.openSequence()` to open the newly created timeline.
- `Project.save()` to save the working project.

The source media Project item is not trimmed or overwritten. The sequence is separate from existing user sequences. The panel asks for confirmation before running the host-side build.

## Safety boundaries

- No unreviewed, rejected, or implicitly approved suggestions are executed.
- All suggestions must have a saved decision before a timeline can be built.
- Auto-Save and unsaved projects are blocked.
- Existing sequences and original source media are preserved.
- The backend manifest validates job IDs, workspace paths, media paths, decision IDs, numeric ranges, and source frame timing.
- The CEP project builder creates a new sequence; it does not alter or delete clips in existing sequences.

This milestone creates an editable Premiere timeline, not a finished export. Review the new sequence in Premiere before exporting.
