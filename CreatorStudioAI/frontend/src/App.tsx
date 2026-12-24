
import { useEffect, useRef, useState } from "react";
import "./App.css";
import {
  importVideo,
  startTranscription,
  getTranscriptionJob,
  getTranscript,
  saveApprovedEdits,
  renderApprovedVideo,
  createEditingPlan,
  exportPremiereXML,
  type TranscriptionLanguage,
  type EditingPlan,
  type RenderVideoResult,
  uploadReference,
  getReferences,
  analyzeReference,
  type ReferenceCategory,
  type ReferenceVideo,
  getLocalDiagnostics,
  type LocalDiagnostics,
  listStudioProjects,
  saveStudioProject,
  getStudioProject,
  deleteStudioProject,
  type StudioProjectSummary,
} from "./api";


type VideoAsset = {
  original_name: string;
  filename: string;
  duration: number;
  size_bytes: number;
  width: number | null;
  height: number | null;
};

type OutputFormat = "source" | "9:16" | "16:9" | "1:1";

type DirectorPreferences = {
  videoType: string;
  platform: string;
  style: string;
  intensity: string;
  removePauses: boolean;
  removeMistakes: boolean;
  captions: string;
  createClips: boolean;
  targetDuration: string;
};

const initialPreferences: DirectorPreferences = {
  videoType: "Vlog",
  platform: "YouTube",
  style: "Professional",
  intensity: "Balanced",
  removePauses: true,
  removeMistakes: false,
  captions: "Animated",
  createClips: false,
  targetDuration: "Keep original length",
};

const tools = [
  ["▣", "Media", "Import and organize footage"],
  ["✦", "AI Director", "Plan and automate edits"],
  ["◈", "Motion Graphics", "Titles and animations"],
  ["♫", "Audio Studio", "Music and sound mixing"],
  ["CC", "Subtitles", "Captions and transcripts"],
  ["◉", "Color Studio", "Correction and grading"],
  ["⇧", "Export", "Render final videos"],
  ["▤", "Reference Library", "Manage and analyze editing references"],
  ["▣", "Projects", "Open and manage saved projects"],
];

function formatDuration(seconds: number) {
  if (!Number.isFinite(seconds)) return "00:00";

  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;

  if (hours > 0) {
    return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function formatBytes(bytes: number) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "Unknown";

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function getVideoFormat(width: number | null, height: number | null) {
  if (!width || !height) return "Unknown format";

  const ratio = width / height;

  if (Math.abs(ratio - 9 / 16) < 0.06) return "Vertical · 9:16";
  if (Math.abs(ratio - 16 / 9) < 0.06) return "Landscape · 16:9";
  if (Math.abs(ratio - 1) < 0.06) return "Square · 1:1";
  if (ratio > 1) return "Landscape";
  return "Portrait";
}

function getAspectRatio(video: VideoAsset | null) {
  if (video?.width && video?.height) {
    return `${video.width} / ${video.height}`;
  }

  return "16 / 9";
}

function App() {
  const [references, setReferences] = useState<ReferenceVideo[]>([]);
  const [selectedReferenceIds, setSelectedReferenceIds] = useState<string[]>([]);
  const [referenceCategory, setReferenceCategory] =
  useState<ReferenceCategory>("Gaming");
  const [referenceLoading, setReferenceLoading] = useState(false);
  const [referenceMessage, setReferenceMessage] = useState("");
  const [referenceSearch, setReferenceSearch] = useState("");
  const [referenceStatusFilter, setReferenceStatusFilter] = useState<"all" | "completed" | "pending" | "processing" | "failed">("all");
  const videoRef = useRef<HTMLVideoElement>(null);
  const screenRef = useRef<HTMLDivElement>(null);

  const [project, setProject] = useState("Untitled Project");
  const [prompt, setPrompt] = useState("");
  const [active, setActive] = useState("AI Director");
  const [status, setStatus] = useState("LOCAL WORKSPACE READY");

  const [files, setFiles] = useState<VideoAsset[]>([]);
  const [uploading, setUploading] = useState(false);
  const [selectedVideo, setSelectedVideo] = useState<VideoAsset | null>(null);

  const [outputFormat, setOutputFormat] = useState<OutputFormat>("source");
  const [language, setLanguage] = useState<TranscriptionLanguage>("en");
  const [transcribing, setTranscribing] = useState(false);
  const [transcript, setTranscript] = useState("");

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(1);
  const [muted, setMuted] = useState(false);
  const [playerError, setPlayerError] = useState("");

  const [showQuestionnaire, setShowQuestionnaire] = useState(false);
  const [directorPreferences, setDirectorPreferences] =
    useState<DirectorPreferences>(initialPreferences);
  const [editingBriefSaved, setEditingBriefSaved] = useState(false);
  const [editingPlan, setEditingPlan] = useState<EditingPlan | null>(null);
  const [planLoading, setPlanLoading] = useState(false);
  const [planError, setPlanError] = useState("");
  const [approvedSuggestions, setApprovedSuggestions] = useState<number[]>([]);
  const [rejectedSuggestions, setRejectedSuggestions] = useState<number[]>([]);
  const [modifiedSuggestions, setModifiedSuggestions] = useState<number[]>([]);
  const [modifiedRanges, setModifiedRanges] = useState<Record<number, { from_s: number; to_s: number }>>({});
  const [transcriptionJobId, setTranscriptionJobId] = useState<string | null>(null);
  const [savingApprovedEdits, setSavingApprovedEdits] = useState(false);
  const [renderingVideo, setRenderingVideo] = useState(false);
  const [renderedVideo, setRenderedVideo] = useState<RenderVideoResult | null>(null);
  const [renderError, setRenderError] = useState("");
  const [exportingPremiere, setExportingPremiere] = useState(false);
  const [premiereExportMessage, setPremiereExportMessage] = useState("");
  const [localDiagnostics, setLocalDiagnostics] = useState<LocalDiagnostics | null>(null);
  const [diagnosticsLoading, setDiagnosticsLoading] = useState(false);
  const [diagnosticsError, setDiagnosticsError] = useState("");
  const [studioProjects, setStudioProjects] = useState<StudioProjectSummary[]>([]);
  const [projectsLoading, setProjectsLoading] = useState(false);
  const [projectsError, setProjectsError] = useState("");
  const [premiereSequenceFormat, setPremiereSequenceFormat] =
  useState<"source" | "vertical" | "landscape" | "square">("source");

  const [premiereScaleMode, setPremiereScaleMode] =
  useState<"fit" | "fill">("fit");



  const [saveApprovedMessage, setSaveApprovedMessage] = useState("");
  const [saveApprovedError, setSaveApprovedError] = useState("");



  function updatePreference<K extends keyof DirectorPreferences>(
    key: K,
    value: DirectorPreferences[K]
  ) {
    setDirectorPreferences(current => ({
      ...current,
      [key]: value,
    }));
    setEditingBriefSaved(false);
  }

  function startNewEdit() {
    if (!selectedVideo) {
      setStatus("Please import and select a video first");
      return;
    }

    setShowQuestionnaire(true);
    setEditingBriefSaved(false);
    setStatus("AI Director questionnaire opened");
  }

  function saveEditingBrief(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setShowQuestionnaire(false);
    setEditingBriefSaved(true);
    setStatus("Editing preferences saved successfully");
  }

  async function saveProjectSnapshot(saveToLibrary = false) {
    const snapshot = {
      format: "creatorstudio-project-snapshot",
      schema_version: 1,
      saved_at: new Date().toISOString(),
      project_name: project.trim() || "Untitled Project",
      source_video: selectedVideo ? {
        original_name: selectedVideo.original_name,
        filename: selectedVideo.filename,
        duration_seconds: selectedVideo.duration,
        size_bytes: selectedVideo.size_bytes,
        width: selectedVideo.width,
        height: selectedVideo.height,
      } : null,
      creative_brief: {
        prompt,
        director_preferences: directorPreferences,
        output_format: outputFormat,
        transcription_language: language,
        selected_reference_ids: selectedReferenceIds,
      },
      transcription: {
        job_id: transcriptionJobId,
        transcript_available: Boolean(transcript),
      },
      editing_review: editingPlan ? {
        job_id: editingPlan.job_id,
        summary: editingPlan.summary,
        decisions: editingPlan.suggestions.map(item => ({
          id: item.id,
          status: approvedSuggestions.includes(item.id)
            ? "approved"
            : rejectedSuggestions.includes(item.id)
              ? "rejected"
              : modifiedSuggestions.includes(item.id)
                ? "modified"
                : "pending",
          from_s: modifiedRanges[item.id]?.from_s ?? item.from_s,
          to_s: modifiedRanges[item.id]?.to_s ?? item.to_s,
        })),
      } : null,
      limitations: [
        "This snapshot stores project settings and review decisions, not source media.",
        "It is not a complete editable Premiere Pro project.",
        "Restoration rebuilds supported settings only; source media and transcription sessions must be reloaded.",
        "Editing decisions are retained in the snapshot record for reference but are not reattached to a regenerated editing plan.",
      ],
    };
    if (saveToLibrary) {
      try {
        await saveStudioProject(project.trim() || "Untitled Project", snapshot);
        await refreshStudioProjects();
        setStatus("Project saved to the local project library.");
        return;
      } catch (error) {
        setStatus(error instanceof Error ? `Project library save failed: ${error.message}` : "Project library save failed.");
        return;
      }
    }
    const blob = new Blob([JSON.stringify(snapshot, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    const safeName = (project.trim() || "creatorstudio-project")
      .replace(/[^a-z0-9_-]+/gi, "-")
      .replace(/^-+|-+$/g, "")
      .toLowerCase() || "creatorstudio-project";
    anchor.href = url;
    anchor.download = `${safeName}.creatorstudio.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    if (!saveToLibrary) setStatus("Project snapshot downloaded. Source media remains in your media folder.");
  }

  async function refreshStudioProjects() {
    setProjectsLoading(true);
    setProjectsError("");
    try {
      setStudioProjects(await listStudioProjects());
    } catch (error) {
      setProjectsError(error instanceof Error ? error.message : "Could not load saved projects.");
    } finally {
      setProjectsLoading(false);
    }
  }

  async function openStudioProject(projectId: string) {
    try {
      const record = await getStudioProject(projectId);
      const file = new File([JSON.stringify(record.snapshot)], `${record.name}.creatorstudio.json`, { type: "application/json" });
      await restoreProjectSnapshot(file);
    } catch (error) {
      setProjectsError(error instanceof Error ? error.message : "Could not open project.");
    }
  }

  async function removeStudioProject(projectId: string) {
    if (!window.confirm("Delete this saved project entry? Source video files will not be deleted.")) return;
    try {
      await deleteStudioProject(projectId);
      await refreshStudioProjects();
      setStatus("Saved project entry deleted. Source media was not deleted.");
    } catch (error) {
      setProjectsError(error instanceof Error ? error.message : "Could not delete project.");
    }
  }

  async function restoreProjectSnapshot(file: File) {
    try {
      if (file.size > 2 * 1024 * 1024) {
        throw new Error("Snapshot file is unexpectedly large.");
      }
      const snapshot = JSON.parse(await file.text()) as Record<string, unknown>;
      if (
        snapshot.format !== "creatorstudio-project-snapshot" ||
        snapshot.schema_version !== 1 ||
        typeof snapshot.project_name !== "string" ||
        !snapshot.creative_brief ||
        typeof snapshot.creative_brief !== "object"
      ) {
        throw new Error("This is not a supported CreatorStudio AI snapshot.");
      }
      const brief = snapshot.creative_brief as Record<string, unknown>;
      const preferences = brief.director_preferences;
      const allowedFormats: OutputFormat[] = ["source", "9:16", "16:9", "1:1"];
      const allowedLanguages: TranscriptionLanguage[] = ["en", "hi"];
      if (
        !preferences || typeof preferences !== "object" ||
        typeof brief.prompt !== "string" || brief.prompt.length > 4000
      ) {
        throw new Error("Snapshot creative brief is invalid.");
      }
      const candidate = preferences as Record<string, unknown>;
      const restoredPreferences: DirectorPreferences = {
        videoType: typeof candidate.videoType === "string" ? candidate.videoType : initialPreferences.videoType,
        platform: typeof candidate.platform === "string" ? candidate.platform : initialPreferences.platform,
        style: typeof candidate.style === "string" ? candidate.style : initialPreferences.style,
        intensity: typeof candidate.intensity === "string" ? candidate.intensity : initialPreferences.intensity,
        removePauses: typeof candidate.removePauses === "boolean" ? candidate.removePauses : initialPreferences.removePauses,
        removeMistakes: typeof candidate.removeMistakes === "boolean" ? candidate.removeMistakes : initialPreferences.removeMistakes,
        captions: typeof candidate.captions === "string" ? candidate.captions : initialPreferences.captions,
        createClips: typeof candidate.createClips === "boolean" ? candidate.createClips : initialPreferences.createClips,
        targetDuration: typeof candidate.targetDuration === "string" ? candidate.targetDuration : initialPreferences.targetDuration,
      };
      setProject(snapshot.project_name.slice(0, 120));
      setPrompt(brief.prompt);
      setDirectorPreferences(restoredPreferences);
      setOutputFormat(allowedFormats.includes(brief.output_format as OutputFormat) ? brief.output_format as OutputFormat : "source");
      setLanguage(allowedLanguages.includes(brief.transcription_language as TranscriptionLanguage) ? brief.transcription_language as TranscriptionLanguage : "en");
      const restoredIds = Array.isArray(brief.selected_reference_ids)
        ? brief.selected_reference_ids.filter((id): id is string => typeof id === "string")
        : [];
      setSelectedReferenceIds(restoredIds.filter(id => references.some(reference => reference.reference_id === id)));
      setEditingBriefSaved(false);
      setEditingPlan(null);
      setTranscriptionJobId(null);
      setTranscript("");
      setApprovedSuggestions([]);
      setRejectedSuggestions([]);
      setModifiedSuggestions([]);
      setModifiedRanges({});
      setRenderedVideo(null);
      setStatus("Project settings restored. Re-import the source video and run transcription/planning to rebuild its working session.");
    } catch (error) {
      setStatus(error instanceof Error ? `Snapshot restore failed: ${error.message}` : "Snapshot restore failed.");
    }
  }

  async function runLocalDiagnostics() {
    setDiagnosticsLoading(true);
    setDiagnosticsError("");
    try {
      const result = await getLocalDiagnostics();
      setLocalDiagnostics(result);
      setStatus("Local prerequisite checks completed. Review each result below.");
    } catch (error) {
      setDiagnosticsError(error instanceof Error ? error.message : "Could not check local prerequisites.");
    } finally {
      setDiagnosticsLoading(false);
    }
  }

  async function togglePlayback() {
    const video = videoRef.current;
    if (!video) return;

    try {
      if (video.paused) {
        await video.play();
      } else {
        video.pause();
      }
    } catch {
      setPlayerError("Playback failed. Check the video file and backend.");
    }
  }

  function seekVideo(value: number) {
    const video = videoRef.current;
    if (!video) return;

    video.currentTime = value;
    setCurrentTime(value);
  }

  function changeVolume(value: number) {
    const video = videoRef.current;
    setVolume(value);

    if (video) {
      video.volume = value;
      video.muted = value === 0;
    }

    setMuted(value === 0);
  }

  function toggleMute() {
    const video = videoRef.current;
    if (!video) return;

    video.muted = !video.muted;
    setMuted(video.muted);
  }

  async function toggleFullscreen() {
    const screen = screenRef.current;
    if (!screen) return;

    try {
      if (!document.fullscreenElement) {
        await screen.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch {
      setPlayerError("Full-screen mode is unavailable in this browser.");
    }
  }

  function selectVideo(asset: VideoAsset) {
    setSelectedVideo(asset);
    setCurrentTime(0);
    setDuration(0);
    setIsPlaying(false);
    setPlayerError("");
    setTranscript("");
    setTranscriptionJobId(null);
    setTranscribing(false);
    setEditingPlan(null);
    setPlanError("");
    setPlanLoading(false);
    setApprovedSuggestions([]);
    setRejectedSuggestions([]);
    setModifiedSuggestions([]);
    setModifiedRanges({});
    setSavingApprovedEdits(false);
    setSaveApprovedMessage("");
    setSaveApprovedError("");
    setRenderingVideo(false);
    setRenderedVideo(null);
    setRenderError("");
    setPremiereExportMessage("");
    setEditingBriefSaved(false);
    setStatus(`Selected new source: ${asset.original_name}. Previous transcript and review decisions were cleared.`);
  }


  async function loadReferences() {
  try {
    setReferenceLoading(true);
    const result = await getReferences();
    setReferences(result.references);
    setReferenceMessage("");
  } catch (error) {
    setReferenceMessage(
      error instanceof Error ? error.message : "Could not load references"
    );
  } finally {
    setReferenceLoading(false);
  }
}

   useEffect(() => {
  loadReferences();
}, []);


   async function handleReferenceUpload(file: File) {
  try {
    setReferenceLoading(true);
    setReferenceMessage("Uploading reference video...");

    const uploaded = await uploadReference(file, referenceCategory);

    setReferences((previous) => [...previous, uploaded]);
    setReferenceMessage("Reference uploaded successfully.");

  } catch (error) {
    setReferenceMessage(
      error instanceof Error ? error.message : "Reference upload failed"
    );
  } finally {
    setReferenceLoading(false);
  }
}


    async function handleReferenceAnalysis(referenceId: string) {
  try {
    setReferenceLoading(true);
    setReferenceMessage("Analyzing reference video...");

    await analyzeReference(referenceId);

    await loadReferences();
    setReferenceMessage("Reference analysis completed successfully.");
  } catch (error) {
    setReferenceMessage(
      error instanceof Error ? error.message : "Reference analysis failed"
    );
  } finally {
    setReferenceLoading(false);
  }
}











  async function handleTranscription() {
    if (!selectedVideo) {
      setStatus("Please import and select a video first");
      return;
    }

    if (transcribing) return;

    setTranscribing(true);
    setTranscript("");
    setStatus("Starting local Whisper transcription...");

    try {
      const started = await startTranscription(
        selectedVideo.filename,
        language
      );


   setTranscriptionJobId(started.job_id);
setEditingPlan(null);
setApprovedSuggestions([]);
setRejectedSuggestions([]);
setModifiedSuggestions([]);
setModifiedRanges({});
setPlanError("");

      setStatus("Transcription job started. Analyzing audio...");

      let job = await getTranscriptionJob(started.job_id);

      while (job.status === "queued" || job.status === "processing") {
        setStatus(job.message || "Transcription in progress...");

        await new Promise(resolve => setTimeout(resolve, 2000));

        job = await getTranscriptionJob(started.job_id);
      }

      if (job.status === "failed") {
        throw new Error(job.message || "Transcription failed");
      }

      const result = await getTranscript(started.job_id);

      setTranscript(result.transcript);
      setStatus("Transcription completed successfully");
    } catch (error) {
      setStatus(
        error instanceof Error
          ? error.message
          : "Transcription failed"
      );
    } finally {
      setTranscribing(false);
    }
  }


   async function handleCreateEditingPlan() {
  if (!transcriptionJobId) {
    setPlanError("Please transcribe your video first.");
    return;
  }

  if (planLoading) return;

  setPlanLoading(true);
  setPlanError("");
  setEditingPlan(null);
  setApprovedSuggestions([]);
  setRejectedSuggestions([]);
  setModifiedSuggestions([]);
  setModifiedRanges({});

  try {
    const plan = await createEditingPlan(
      transcriptionJobId,
      directorPreferences.removePauses,
      directorPreferences.intensity as "Light" | "Balanced" | "Aggressive",
      selectedReferenceIds,
      prompt,
      directorPreferences
    );

    setEditingPlan(plan);
    setStatus("Editing suggestions are ready for your review.");
  } catch (error) {
    setPlanError(
      error instanceof Error
        ? error.message
        : "Could not generate editing suggestions."
    );
  } finally {
    setPlanLoading(false);
  }
}


  function buildEditingDecisions() {
    const decisions = [
      ...rejectedSuggestions.map(id => ({
        id,
        status: "rejected" as const,
      })),
      ...modifiedSuggestions.map(id => {
        const range = modifiedRanges[id];
        if (
          !range ||
          !Number.isFinite(range.from_s) ||
          !Number.isFinite(range.to_s) ||
          range.from_s < 0 ||
          range.to_s <= range.from_s
        ) {
          throw new Error(`Invalid modified timestamps for suggestion ${id}.`);
        }
        return {
          id,
          status: "modified" as const,
          from_s: range.from_s,
          to_s: range.to_s,
        };
      }),
    ];
    return decisions;
  }

  async function handleSaveApprovedEdits() {
  if (!transcriptionJobId || !editingPlan) {
    setSaveApprovedError("No editing plan is available.");
    return;
  }

  if (savingApprovedEdits) return;

  setSavingApprovedEdits(true);
  setSaveApprovedMessage("");
  setSaveApprovedError("");

  try {
    const result = await saveApprovedEdits(transcriptionJobId, approvedSuggestions, buildEditingDecisions());

    setSaveApprovedMessage(
      `${result.approved_count} approved editing decisions saved successfully.`
    );
  } catch (error) {
    setSaveApprovedError(
      error instanceof Error
        ? error.message
        : "Could not save approved editing decisions."
    );
  } finally {
    setSavingApprovedEdits(false);
  }
}

async function handleRenderApprovedVideo() {
  if (!transcriptionJobId || !editingPlan) {
    setRenderError("No editing plan is available.");
    return;
  }

if (renderingVideo || savingApprovedEdits) return;

  setRenderingVideo(true);
  setRenderError("");
  setRenderedVideo(null);

  try {
    await saveApprovedEdits(transcriptionJobId, approvedSuggestions, buildEditingDecisions());

    const result = await renderApprovedVideo(transcriptionJobId);
    setRenderedVideo(result);
  } catch (error) {
    setRenderError(
      error instanceof Error ? error.message : "Video rendering failed."
    );
  } finally {
    setRenderingVideo(false);
  }
}

     async function handlePremiereExport() {
  if (!transcriptionJobId) return;

  setExportingPremiere(true);
  setPremiereExportMessage("");

  try {
    if (!editingPlan || !allSuggestionsReviewed) {
      throw new Error("Review every suggestion as approved, rejected, or modified before creating the Premiere handoff.");
    }

    // The XML endpoint consumes the persisted approval ledger.
    // Save the current UI decisions first so the export cannot use stale approvals.
    await saveApprovedEdits(
      transcriptionJobId,
      approvedSuggestions,
      buildEditingDecisions()
    );

    const result = await exportPremiereXML(
      transcriptionJobId,
      premiereSequenceFormat,
      premiereScaleMode
    );

    setPremiereExportMessage(
      `XML created successfully: ${result.clip_count} clips, ${result.duration_seconds}s`
    );
  } catch (error) {
    setPremiereExportMessage(
      error instanceof Error ? error.message : "Premiere export failed"
    );
  } finally {
    setExportingPremiere(false);
  }
}

  function changeOutputFormat(format: OutputFormat) {
    setOutputFormat(format);

    const labels: Record<OutputFormat, string> = {
      source: "Original dimensions",
      "9:16": "Vertical · Reels / Shorts",
      "16:9": "Landscape · YouTube",
      "1:1": "Square · Social posts",
    };

    setStatus(`Output format selected: ${labels[format]}`);
  }

  function navigateTo(name: string) {
    setActive(name);
    const destinations: Record<string, string> = {
      "Media": "media-library",
      "AI Director": "ai-director",
      "Motion Graphics": "workspace-tools",
      "Audio Studio": "workspace-tools",
      "Subtitles": "workspace-tools",
      "Color Studio": "workspace-tools",
      "Export": "review-export",
      "Reference Library": "workspace-tools",
      "Projects": "workspace-tools",
      "Premiere Pro": "workspace-tools",
    };
    if (name === "Projects") void refreshStudioProjects();
    const target = document.getElementById(destinations[name] || "media-library");
    target?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const detectedFormat = getVideoFormat(
    selectedVideo?.width ?? null,
    selectedVideo?.height ?? null
  );

  const filteredReferences = references.filter(reference => {
    const query = referenceSearch.trim().toLocaleLowerCase();
    const matchesQuery = !query ||
      reference.original_name.toLocaleLowerCase().includes(query) ||
      reference.category.toLocaleLowerCase().includes(query);
    const matchesStatus = referenceStatusFilter === "all" ||
      reference.analysis_status === referenceStatusFilter;
    return matchesQuery && matchesStatus;
  });

  const analyzedReferenceCount = references.filter(
    reference => reference.analysis_status === "completed"
  ).length;

  const reviewedSuggestionCount = editingPlan
    ? editingPlan.suggestions.filter(suggestion =>
        approvedSuggestions.includes(suggestion.id) ||
        rejectedSuggestions.includes(suggestion.id) ||
        modifiedSuggestions.includes(suggestion.id)
      ).length
    : 0;
  const allSuggestionsReviewed = Boolean(
    editingPlan && reviewedSuggestionCount === editingPlan.suggestions.length
  );

  const outputLabels: Record<OutputFormat, string> = {
    source: "Original",
    "9:16": "Vertical 9:16",
    "16:9": "Landscape 16:9",
    "1:1": "Square 1:1",
  };

  return (
    <div className="studio">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">C</div>
          <div>
            CREATOR<span>STUDIO</span>
            <small>AI VIDEO WORKSPACE</small>
          </div>
        </div>

        <div className="project-name">
          <span>PROJECT</span>
          <input
            value={project}
            onChange={e => setProject(e.target.value)}
          />
        </div>

        <div className="top-actions">
          <span className="online"><i /> LOCAL MODE</span>
          <button
            className="save-btn"
            onClick={() => void saveProjectSnapshot()}
            title="Download project settings and AI Director configuration"
          >
            Export Snapshot
          </button>
          <button
            className="save-btn"
            onClick={() => void saveProjectSnapshot(true)}
            title="Save this project to the local project library"
          >
            Save Project
          </button>
          <label className="save-btn" style={{ cursor: "pointer" }} title="Restore project settings from a CreatorStudio snapshot">
            Restore Settings
            <input
              type="file"
              accept=".json,.creatorstudio.json,application/json"
              hidden
              onChange={event => {
                const file = event.target.files?.[0];
                if (file) void restoreProjectSnapshot(file);
                event.target.value = "";
              }}
            />
          </label>
          <button
            className="export-btn"
            onClick={() => navigateTo("Export")}
          >
            Export Video →
          </button>
        </div>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <div className="side-label">WORKSPACE</div>

          {tools.map(([icon, name, description]) => (
            <button
              key={name}
              title={description}
              className={active === name ? "nav-item selected" : "nav-item"}
              onClick={() => navigateTo(name)}
            >
              <span className="nav-icon">{icon}</span>
              {name}
            </button>
          ))}

          <div className="side-label integration-label">INTEGRATIONS</div>

          <button className={active === "Premiere Pro" ? "nav-item selected" : "nav-item"} onClick={() => navigateTo("Premiere Pro")}>
            ◉ Premiere Pro
          </button>

          <button className="nav-item" onClick={() => setStatus("CapCut handoff: setup pending")}>
            ◉ CapCut
          </button>

          <button className="nav-item" onClick={() => setStatus("OBS connection: setup pending")}>
            ◉ OBS Studio
          </button>

          <div className="sidebar-bottom">
            <div className="system-dot" />
            <span>Local engine</span>
            <small>FFmpeg detected</small>
          </div>
        </aside>

        <main className="main">
          <div className="heading">
            <div>
              <div className="eyebrow">YOUR CREATIVE COMMAND CENTER</div>
              <h1>Editing <span>Studio.</span></h1>
              <p>One workspace. Complete creative control.</p>
            </div>

            <div className="status-pill">
              <i /> {status}
            </div>
          </div>

          <div className="quick-tools">
            {tools.slice(0, 4).map(([icon, name]) => (
              <button
                key={name}
                className={active === name ? "quick active-quick" : "quick"}
                onClick={() => setActive(name)}
              >
                <span>{icon}</span>
                {name}
              </button>
            ))}
          </div>

          <div className="work-grid">
            <section id="media-preview" className="panel monitor">
              <div className="panel-header">
                <div>
                  <span className="eyebrow">01 / MONITOR</span>
                  <h2>Preview</h2>
                </div>
                <span className="monitor-tag">PROGRAM</span>
              </div>

              {selectedVideo && (
                <div style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: 8,
                  flexWrap: "wrap",
                  marginBottom: 10,
                  fontSize: 11,
                  color: "#c5bfdc",
                }}>
                  <span>
                    DETECTED: <strong>{detectedFormat}</strong>
                  </span>
                  <span>
                    {selectedVideo.width} × {selectedVideo.height}
                  </span>
                </div>
              )}

              <div
                className="screen"
                ref={screenRef}
                style={{
                  background: "#000",
                  position: "relative",
                  width: "100%",
                  height: "auto",
                  minHeight: 0,
                  aspectRatio: getAspectRatio(selectedVideo),
                  maxWidth:
                    selectedVideo?.width &&
                    selectedVideo?.height &&
                    selectedVideo.width / selectedVideo.height < 1
                      ? "360px"
                      : "100%",
                  margin: "0 auto",
                  boxSizing: "border-box",
                  overflow: "hidden",
                  display: "grid",
                  placeItems: "center",
                }}
              >
                {selectedVideo ? (
                  <video
                    ref={videoRef}
                    key={selectedVideo.filename}
                    src={`http://127.0.0.1:8000/media/${encodeURIComponent(selectedVideo.filename)}`}
                    preload="metadata"
                    playsInline
                    onLoadedMetadata={e => {
                      setDuration(e.currentTarget.duration || 0);
                      setPlayerError("");
                    }}
                    onTimeUpdate={e => setCurrentTime(e.currentTarget.currentTime)}
                    onPlay={() => setIsPlaying(true)}
                    onPause={() => setIsPlaying(false)}
                    onEnded={() => setIsPlaying(false)}
                    onError={() => {
                      setPlayerError("Could not load this video. Check the backend and file format.");
                      setIsPlaying(false);
                    }}
                    style={{
                      position: "absolute",
                      inset: 0,
                      width: "100%",
                      height: "100%",
                      objectFit: "contain",
                      background: "#000",
                    }}
                  />
                ) : (
                  <div className="screen-content">
                    <div className="play-button">▶</div>
                    <h3>YOUR STORY STARTS HERE</h3>
                    <p>Import footage to see your preview</p>
                  </div>
                )}

                {playerError && (
                  <div style={{
                    position: "absolute",
                    top: 10,
                    left: 10,
                    right: 10,
                    color: "#ffaaaa",
                    background: "#351515",
                    padding: 9,
                    borderRadius: 5,
                    fontSize: 11,
                    zIndex: 3,
                  }}>
                    {playerError}
                  </div>
                )}

                <span
                  className="screen-quality"
                  style={{ pointerEvents: "none", zIndex: 2 }}
                >
                  PREVIEW · LOCAL
                </span>
              </div>

              <div style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "12px 0 5px",
                flexWrap: "wrap",
              }}>
                <button
                  onClick={togglePlayback}
                  disabled={!selectedVideo}
                  style={{
                    background: "#8069df",
                    color: "white",
                    border: 0,
                    borderRadius: 6,
                    padding: "9px 15px",
                    cursor: selectedVideo ? "pointer" : "not-allowed",
                    opacity: selectedVideo ? 1 : 0.5,
                  }}
                >
                  {isPlaying ? "❚❚ Pause" : "▶ Play"}
                </button>

                <span style={{ fontSize: 11, color: "#bfc0d0", whiteSpace: "nowrap" }}>
                  {formatDuration(currentTime)}
                </span>

                <input
                  type="range"
                  min={0}
                  max={duration || 1}
                  step={0.01}
                  value={Math.min(currentTime, duration || 1)}
                  disabled={!selectedVideo || !duration}
                  onChange={e => seekVideo(Number(e.target.value))}
                  aria-label="Seek video"
                  style={{ flex: 1, minWidth: 80, accentColor: "#a38bff" }}
                />

                <span style={{ fontSize: 11, color: "#bfc0d0", whiteSpace: "nowrap" }}>
                  {formatDuration(duration)}
                </span>
              </div>

              <div style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                paddingTop: 7,
                flexWrap: "wrap",
              }}>
                <button
                  onClick={toggleMute}
                  disabled={!selectedVideo}
                  style={{
                    background: "#282344",
                    color: "white",
                    border: 0,
                    borderRadius: 5,
                    padding: "7px 10px",
                  }}
                >
                  {muted ? "Unmute" : "Mute"}
                </button>

                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={muted ? 0 : volume}
                  disabled={!selectedVideo}
                  onChange={e => changeVolume(Number(e.target.value))}
                  aria-label="Volume"
                  style={{ width: 100, accentColor: "#a38bff" }}
                />

                <button
                  onClick={toggleFullscreen}
                  disabled={!selectedVideo}
                  style={{
                    marginLeft: "auto",
                    background: "#282344",
                    color: "white",
                    border: 0,
                    borderRadius: 5,
                    padding: "7px 10px",
                  }}
                >
                  ⛶ Full screen
                </button>
              </div>

              <div style={{
                marginTop: 18,
                padding: 14,
                background: "#17152a",
                border: "1px solid #393052",
                borderRadius: 8,
              }}>
                <div style={{
                  fontSize: 11,
                  color: "#a995ed",
                  fontWeight: 700,
                  marginBottom: 9,
                }}>
                  OUTPUT FORMAT
                </div>

                <select
                  value={outputFormat}
                  onChange={e => changeOutputFormat(e.target.value as OutputFormat)}
                  style={{
                    width: "100%",
                    padding: 11,
                    color: "#fff",
                    background: "#282344",
                    border: "1px solid #514574",
                    borderRadius: 6,
                    fontSize: 13,
                  }}
                >
                  <option value="source">Original dimensions</option>
                  <option value="9:16">Vertical 9:16 — Reels / Shorts</option>
                  <option value="16:9">Landscape 16:9 — YouTube</option>
                  <option value="1:1">Square 1:1 — Social posts</option>
                </select>

                <p style={{
                  fontSize: 11,
                  color: "#aaa5bd",
                  margin: "9px 0 0",
                  lineHeight: 1.5,
                }}>
                  Selected output: <strong>{outputLabels[outputFormat]}</strong>.
                  The preview preserves your original video. Output cropping and
                  rendering will be connected in the export stage.
                </p>
              </div>
            </section>

            <section id="ai-director" className="panel director">
              <div className="panel-header">
                <div>
                  <span className="eyebrow">02 / INTELLIGENCE</span>
                  <h2>AI Editing Director</h2>
                </div>
                <div className="ai-badge">✦ AI</div>
              </div>

              <div className="director-welcome">
                <div className="ai-orb">✦</div>
                <div>
                  <strong>Your creative director is ready.</strong>
                  <p>Set your preferences before starting a new edit.</p>
                </div>
              </div>

              <div className="prompt-label">CREATIVE INSTRUCTIONS</div>

              <textarea
                value={prompt}
                onChange={e => {
                  setPrompt(e.target.value.slice(0, 4000));
                  setEditingBriefSaved(false);
                }}
                maxLength={4000}
                placeholder="Describe your editing vision. Example: Keep the story intact, tighten long pauses, use clean animated captions, and create a strong opening..."
              />
              <div style={{ display: "flex", justifyContent: "space-between", gap: 12, color: "#aaa5bd", fontSize: 11, marginTop: 5 }}>
                <span>Saved with the editing plan for review.</span>
                <span>{prompt.length}/4000</span>
              </div>

              <button
                onClick={startNewEdit}
                disabled={!selectedVideo}
                style={{
                  width: "100%",
                  marginTop: 12,
                  padding: 13,
                  background: "#8069df",
                  color: "white",
                  border: 0,
                  borderRadius: 7,
                  fontWeight: 700,
                  cursor: selectedVideo ? "pointer" : "not-allowed",
                  opacity: selectedVideo ? 1 : 0.5,
                }}
              >
                ✦ Start New Edit
              </button>

              {!selectedVideo && (
                <p style={{ color: "#aaa5bd", fontSize: 11 }}>
                  Import and select a video to begin.
                </p>
              )}

              {editingBriefSaved && (
                <div style={{
                  marginTop: 14,
                  padding: 12,
                  border: "1px solid #514574",
                  borderRadius: 7,
                  background: "#19172a",
                  color: "#d1cce0",
                  fontSize: 12,
                }}>
                  <strong style={{ color: "#a995ed" }}>Editing brief saved</strong>
                  <p style={{ margin: "8px 0 0" }}>
                    {directorPreferences.videoType} · {directorPreferences.platform} · {directorPreferences.style}
                  </p>
                  <p style={{ margin: "5px 0 0" }}>
                    Intensity: {directorPreferences.intensity} · Captions: {directorPreferences.captions}
                  </p>
                  <button
                    onClick={startNewEdit}
                    style={{
                      marginTop: 10,
                      padding: "7px 10px",
                      background: "#282344",
                      color: "white",
                      border: "1px solid #514574",
                      borderRadius: 5,
                    }}
                  >
                    Edit preferences
                  </button>
                </div>
              )}

              <div style={{ marginTop: 16 }}>
                <label style={{
                  display: "block",
                  color: "#a995ed",
                  fontSize: 11,
                  fontWeight: 700,
                  marginBottom: 8,
                }}>
                  TRANSCRIPTION LANGUAGE
                </label>

                <select
                  value={language}
                  onChange={e => setLanguage(e.target.value as TranscriptionLanguage)}
                  disabled={transcribing}
                  style={{
                    width: "100%",
                    padding: 10,
                    borderRadius: 6,
                    background: "#211e34",
                    color: "white",
                    border: "1px solid #49415f",
                  }}
                >
                  <option value="en">English</option>
                  <option value="hi">Hindi / Hindi-English mix</option>
                </select>
              </div>

              <div className="director-bottom" style={{ marginTop: 14 }}>
                <span>
                  {selectedVideo
                    ? `Selected: ${selectedVideo.original_name}`
                    : "Import a video first"}
                </span>

                <button
                  onClick={handleTranscription}
                  disabled={!selectedVideo || transcribing}
                >
                  {transcribing ? "Transcribing..." : "Transcribe Video →"}
                </button>
              </div>

              {transcript && (
                <div style={{
                  marginTop: 18,
                  padding: 14,
                  background: "#19172a",
                  border: "1px solid #514574",
                  borderRadius: 8,
                }}>
                  <strong style={{ color: "#a995ed", fontSize: 12 }}>
                    GENERATED TRANSCRIPT
                  </strong>

                  <pre style={{
                    whiteSpace: "pre-wrap",
                    overflowWrap: "anywhere",
                    maxHeight: 300,
                    overflowY: "auto",
                    color: "#d1cce0",
                    fontSize: 12,
                    lineHeight: 1.7,
                    marginTop: 12,
                  }}>
                    {transcript}
                  </pre>
                </div>
                            )}

              <div style={{ marginTop: 16 }}>
                <button
                  type="button"
                  onClick={handleCreateEditingPlan}
                  disabled={!transcriptionJobId || planLoading || transcribing}
                  style={{
                    width: "100%",
                    padding: 12,
                    background: "#8069df",
                    color: "white",
                    border: 0,
                    borderRadius: 7,
                    fontWeight: 700,
                    cursor: "pointer",
                    opacity: !transcriptionJobId || planLoading ? 0.5 : 1,
                  }}
                >
                  {planLoading ? "Analyzing Editing Suggestions..." : "✦ Generate Editing Plan"}
                </button>

                {planError && (
                  <p style={{ color: "#ff8585", fontSize: 12, marginTop: 10 }}>
                    {planError}
                  </p>
                )}
              </div>

              <div className="suggestions">


                            {editingPlan && (
                <div style={{
                  marginTop: 18,
                  padding: 15,
                  background: "#19172a",
                  border: "1px solid #514574",
                  borderRadius: 9,
                }}>
                  <strong style={{ color: "#a995ed", fontSize: 13 }}>
                    EDITING PLAN REVIEW
                  </strong>

                  <div style={{
                    display: "flex",
                    gap: 12,
                    flexWrap: "wrap",
                    marginTop: 12,
                  }}>
                    <span style={{ color: "#d1cce0", fontSize: 12 }}>
                      Original: {editingPlan.summary.original_seconds?.toFixed(1) ?? "—"}s
                    </span>
                    <span style={{ color: "#d1cce0", fontSize: 12 }}>
                      Suggested duration: {editingPlan.summary.edited_seconds?.toFixed(1) ?? "—"}s
                    </span>
                    <span style={{ color: "#d1cce0", fontSize: 12 }}>
                      Potential removal: {editingPlan.summary.removed_seconds?.toFixed(1) ?? "—"}s
                    </span>
                  </div>

                                    {editingPlan.prompt_analysis && (
                    <div style={{
                      marginTop: 16,
                      padding: 12,
                      background: "#211e32",
                      border: "1px solid #514574",
                      borderRadius: 8,
                    }}>
                      <strong style={{ color: "#a995ed", fontSize: 13 }}>
                        PROMPT UNDERSTANDING CHECK
                      </strong>
                      <p style={{ color: "#d1cce0", fontSize: 12, margin: "8px 0" }}>
                        {editingPlan.prompt_analysis.recognized_count > 0
                          ? `Detected ${editingPlan.prompt_analysis.recognized_count} topic indicator(s) in your instructions.`
                          : "No supported topic indicators were detected in the prompt."}
                      </p>
                      {editingPlan.prompt_analysis.detected_intents.length > 0 ? (
                        <div style={{ display: "flex", flexWrap: "wrap", gap: 7 }}>
                          {editingPlan.prompt_analysis.detected_intents.map(item => (
                            <span key={item.intent} title={item.matched_terms.join(", ")} style={{
                              display: "inline-flex",
                              flexDirection: "column",
                              gap: 3,
                              padding: "6px 8px",
                              borderRadius: 5,
                              background: item.implementation_status === "not_supported_yet" ? "#3a3028" : "#30294a",
                              color: item.implementation_status === "not_supported_yet" ? "#e7c69f" : "#d8cdfd",
                              fontSize: 11,
                            }}>
                              <strong>{item.intent.replaceAll("_", " ")}</strong>
                              <small>{item.implementation_status.replaceAll("_", " ")}</small>
                            </span>
                          ))}
                        </div>
                      ) : (
                        <p style={{ color: "#e7c69f", fontSize: 11 }}>
                          The prompt is saved, but no topic tag was identified.
                        </p>
                      )}
                      {editingPlan.prompt_analysis.not_supported_yet.length > 0 && (
                        <p style={{ color: "#e7c69f", fontSize: 11, margin: "8px 0 0" }}>
                          Not available yet: {editingPlan.prompt_analysis.not_supported_yet.map(value => value.replaceAll("_", " ")).join(", ")}.
                        </p>
                      )}
                      <p style={{ color: "#e7c69f", fontSize: 11, margin: "10px 0 0" }}>
                        Not executed: these are keyword-based indicators, not full natural-language understanding.
                        They do not create timeline edits. Review and approve every actual editing suggestion.
                      </p>
                    </div>
                  )}

                  {editingPlan.reference_recommendations &&
                    editingPlan.reference_recommendations.length > 0 && (
                      <div style={{
                        marginTop: 16,
                        padding: 12,
                        background: "#211e32",
                        border: "1px solid #514574",
                        borderRadius: 8,
                      }}>
                        <strong style={{
                          color: "#a995ed",
                          fontSize: 13,
                        }}>
                          REFERENCE-BASED GUIDANCE
                        </strong>

                        {editingPlan.reference_recommendations.map((item, index) => (
                          <div key={`${item.reference}-${item.title}-${index}`}
                            style={{
                              marginTop: 12,
                              paddingTop: 10,
                              borderTop: "1px solid #514574",
                            }}>
                            <strong style={{
                              color: "#ffffff",
                              fontSize: 12,
                            }}>
                              {item.title}
                            </strong>

                            <p style={{
                              color: "#d1cce0",
                              fontSize: 12,
                              margin: "5px 0",
                            }}>
                              Reference: {item.reference}
                            </p>

                            <p style={{
                              color: "#aaa5bd",
                              fontSize: 12,
                              margin: 0,
                            }}>
                              {item.detail}
                            </p>
                          </div>
                        ))}

                        <p style={{
                          color: "#a995ed",
                          fontSize: 11,
                          marginBottom: 0,
                        }}>
                          Advisory guidance only. These observations do not automatically change your video.
                        </p>
                      </div>
                    )}


{editingPlan.suggestions.length === 0 ? (
  <p style={{ color: "#d1cce0", fontSize: 12 }}>
    No editing suggestions were found.
  </p>
) : (
  editingPlan.suggestions.map(suggestion => {
    const approved = approvedSuggestions.includes(suggestion.id);
    const rejected = rejectedSuggestions.includes(suggestion.id);
    const modified = modifiedSuggestions.includes(suggestion.id);
    const currentRange = modifiedRanges[suggestion.id] || {
      from_s: suggestion.from_s,
      to_s: suggestion.to_s,
    };

    const duration = Math.max(0, currentRange.to_s - currentRange.from_s);
    const validModifiedRange =
      Number.isFinite(currentRange.from_s) &&
      Number.isFinite(currentRange.to_s) &&
      currentRange.from_s >= 0 &&
      currentRange.to_s > currentRange.from_s &&
      (!selectedVideo || currentRange.to_s <= selectedVideo.duration);

    return (
      <div
        key={suggestion.id}
        style={{
          marginTop: 12,
          padding: 14,
          background: "#282344",
          borderRadius: 8,
          border: approved
            ? "1px solid #39866b"
            : "1px solid #514574",
        }}
      >
        <div style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 10,
          flexWrap: "wrap",
        }}>
          <strong style={{ color: "white", fontSize: 13 }}>
            Editing Decision #{suggestion.id + 1}
          </strong>

          <span style={{
            color: "#b9a8f5",
            fontSize: 11,
            fontWeight: 700,
          }}>
            {(suggestion.category || suggestion.reason).toUpperCase()}
          </span>
        </div>

        <p style={{
          color: "#d1cce0",
          fontSize: 12,
          margin: "10px 0",
        }}>
          {currentRange.from_s.toFixed(2)}s - {currentRange.to_s.toFixed(2)}s
          {" | "}
          Duration: {duration.toFixed(2)}s
        </p>

        <div style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))",
          gap: 10,
          margin: "12px 0",
        }}>
          <div>
            <strong style={{ color: "#a995ed", fontSize: 10 }}>
              ACTION
            </strong>
            <p style={{ color: "white", fontSize: 11, margin: "4px 0" }}>
              {suggestion.action || "Review"}
            </p>
          </div>

          <div>
            <strong style={{ color: "#a995ed", fontSize: 10 }}>
              CONFIDENCE
            </strong>
            <p style={{ color: "white", fontSize: 11, margin: "4px 0" }}>
              {(suggestion.confidence || "unknown").toUpperCase()}
            </p>
          </div>

          <div>
            <strong style={{ color: "#a995ed", fontSize: 10 }}>
              YOUR DECISION
            </strong>
            <p style={{ color: approved ? "#72d6a8" : rejected ? "#ff9b9b" : modified ? "#f0c878" : "#e5c477", fontSize: 11, margin: "4px 0", fontWeight: 700 }}>
              {approved ? "APPROVED" : rejected ? "REJECTED" : modified ? "MODIFIED — REVIEW RANGE" : "PENDING YOUR REVIEW"}
            </p>
            <span style={{ color: "#aaa5bd", fontSize: 10 }}>
              Planner status: {(suggestion.review_status || "pending").toUpperCase()}
            </span>
          </div>
        </div>

        <div style={{
          padding: 10,
          background: "#211b30",
          borderRadius: 6,
          marginTop: 10,
        }}>
          <strong style={{ color: "#b9a8f5", fontSize: 11 }}>
            REASON
          </strong>
          <p style={{
            color: "#d1cce0",
            fontSize: 12,
            margin: "5px 0 0",
          }}>
            {suggestion.reason}
          </p>
        </div>

        {suggestion.evidence && (
          <div style={{ marginTop: 10 }}>
            <strong style={{ color: "#b9a8f5", fontSize: 11 }}>
              EVIDENCE
            </strong>
            <p style={{
              color: "#d1cce0",
              fontSize: 11,
              margin: "5px 0",
            }}>
              Source: {suggestion.evidence.source}
            </p>
            <p style={{
              color: "#d1cce0",
              fontSize: 11,
              margin: "5px 0",
            }}>
              Type: {suggestion.evidence.type}
            </p>
            {suggestion.evidence.reason && (
              <p style={{ color: "#d1cce0", fontSize: 11, margin: "5px 0" }}>
                Evidence note: {suggestion.evidence.reason}
              </p>
            )}
            {suggestion.evidence.transcript_text && (
              <p style={{ color: "#d1cce0", fontSize: 11, margin: "5px 0" }}>
                Nearby transcript: “{suggestion.evidence.transcript_text}”
              </p>
            )}
          </div>
        )}

        {suggestion.text && (
          <div style={{ marginTop: 10 }}>
            <strong style={{ color: "#b9a8f5", fontSize: 11 }}>
              TRANSCRIPT CONTEXT
            </strong>
            <p style={{
              color: "#d1cce0",
              fontSize: 11,
              margin: "5px 0",
            }}>
              {suggestion.text}
            </p>
          </div>
        )}

        <div style={{
          marginTop: 10,
          padding: 9,
          background: "#302b24",
          borderRadius: 6,
        }}>
          <p style={{
            color: suggestion.visually_verified ||
              suggestion.visual_verification_status === "verified"
                ? "#72d6a8" : "#e5c477",
            fontSize: 11,
            margin: 0,
            fontWeight: 600,
          }}>
            Visual verification: {
              suggestion.visually_verified ||
              suggestion.visual_verification_status === "verified"
                ? "Verified"
                : suggestion.visual_verification_status === "needs_review"
                  ? "Needs review"
                  : "Not inspected"
            }
          </p>
          <p style={{
            color: "#d1cce0",
            fontSize: 11,
            margin: "6px 0 0",
          }}>
            {suggestion.visual_verification_reason ||
              "No automated visual inspection has been performed yet."}
          </p>
        </div>

        {suggestion.visual_context && (
          <div style={{
            marginTop: 10,
            padding: 10,
            background: "#211e32",
            border: "1px solid #514574",
            borderRadius: 6,
          }}>
            <strong style={{ color: "#b9a8f5", fontSize: 11 }}>
              NEARBY VISUAL CONTEXT
            </strong>
            <p style={{ color: "#aaa5bd", fontSize: 10, margin: "5px 0" }}>
              {suggestion.visual_context.note}
            </p>
            {suggestion.visual_context.frames.length > 0 ? (
              suggestion.visual_context.frames.slice(0, 4).map((frame, index) => (
                <div key={`${frame.candidate_id ?? "frame"}-${frame.timestamp_seconds}-${index}`} style={{
                  marginTop: 7,
                  paddingTop: 7,
                  borderTop: "1px solid #514574",
                }}>
                  <strong style={{ color: "#d8cdfd", fontSize: 10 }}>
                    {frame.timestamp_seconds.toFixed(2)}s
                    {frame.primary_category && frame.primary_category !== "unknown"
                      ? ` · ${frame.primary_category}` : ""}
                  </strong>
                  {frame.caption && (
                    <p style={{ color: "#d1cce0", fontSize: 11, margin: "3px 0" }}>
                      {frame.caption}
                    </p>
                  )}
                  {Array.isArray(frame.scene_tags) && frame.scene_tags.length > 0 && (
                    <p style={{ color: "#aaa5bd", fontSize: 10, margin: 0 }}>
                      Tags: {frame.scene_tags.join(", ")}
                    </p>
                  )}
                </div>
              ))
            ) : (
              <p style={{ color: "#aaa5bd", fontSize: 11, margin: "5px 0 0" }}>
                No nearby visual observations were available.
              </p>
            )}
            <p style={{ color: "#e7c69f", fontSize: 10, margin: "8px 0 0" }}>
              Context only — not visual verification and not proof that the cut is safe.
            </p>
          </div>
        )}

        {Array.isArray(suggestion.validation_warnings) &&
          suggestion.validation_warnings.length > 0 && (
            <div style={{
              marginTop: 10,
              padding: 10,
              background: "#392d29",
              borderRadius: 6,
            }}>
              <strong style={{ color: "#e7c69f", fontSize: 11 }}>
                REVIEW BEFORE APPROVAL
              </strong>

              {suggestion.validation_warnings.map((warning, index) => (
                <p key={index} style={{
                  color: "#e7d6c2",
                  fontSize: 11,
                  margin: "6px 0 0",
                }}>
                  - {warning}
                </p>
              ))}
            </div>
          )}

        {modified && !validModifiedRange && (
          <p style={{ color: "#ffb4a8", fontSize: 11, margin: "8px 0" }}>
            Invalid modified range. Start and end must be valid, end must be after start, and the range must stay within the selected source video's duration.
          </p>
        )}

        {modified && (
          <div style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
            gap: 10,
            marginTop: 12,
            padding: 10,
            background: "#211b30",
            borderRadius: 6,
          }}>
            <label style={{ color: "#d1cce0", fontSize: 11 }}>
              Modified start (seconds)
              <input
                type="number"
                min="0"
                step="0.01"
                value={currentRange.from_s}
                onChange={event => setModifiedRanges(current => ({
                  ...current,
                  [suggestion.id]: {
                    ...currentRange,
                    from_s: Number(event.target.value),
                  },
                }))}
                style={{ display: "block", width: "100%", marginTop: 5, padding: 7 }}
              />
            </label>
            <label style={{ color: "#d1cce0", fontSize: 11 }}>
              Modified end (seconds)
              <input
                type="number"
                min="0"
                step="0.01"
                value={currentRange.to_s}
                onChange={event => setModifiedRanges(current => ({
                  ...current,
                  [suggestion.id]: {
                    ...currentRange,
                    to_s: Number(event.target.value),
                  },
                }))}
                style={{ display: "block", width: "100%", marginTop: 5, padding: 7 }}
              />
            </label>
          </div>
        )}

        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 12 }}>
          <button
            type="button"
            onClick={() => {
              setApprovedSuggestions(current => current.includes(suggestion.id)
                ? current.filter(id => id !== suggestion.id)
                : [...current, suggestion.id]);
              setRejectedSuggestions(current => current.filter(id => id !== suggestion.id));
              setModifiedSuggestions(current => current.filter(id => id !== suggestion.id));
            }}
            style={{ padding: "9px 13px", background: approved ? "#245c48" : "#514574", color: "white", border: 0, borderRadius: 5, cursor: "pointer", fontWeight: 600 }}
          >
            {approved ? "Approved" : "Approve"}
          </button>

          <button
            type="button"
            onClick={() => {
              setRejectedSuggestions(current => current.includes(suggestion.id)
                ? current.filter(id => id !== suggestion.id)
                : [...current, suggestion.id]);
              setApprovedSuggestions(current => current.filter(id => id !== suggestion.id));
              setModifiedSuggestions(current => current.filter(id => id !== suggestion.id));
            }}
            style={{ padding: "9px 13px", background: rejected ? "#8b3434" : "#514574", color: "white", border: 0, borderRadius: 5, cursor: "pointer", fontWeight: 600 }}
          >
            {rejected ? "Rejected" : "Reject"}
          </button>

          <button
            type="button"
            onClick={() => {
              setModifiedSuggestions(current => current.includes(suggestion.id)
                ? current.filter(id => id !== suggestion.id)
                : [...current, suggestion.id]);
              setApprovedSuggestions(current => current.filter(id => id !== suggestion.id));
              setRejectedSuggestions(current => current.filter(id => id !== suggestion.id));
              setModifiedRanges(current => ({
                ...current,
                [suggestion.id]: current[suggestion.id] || {
                  from_s: suggestion.from_s,
                  to_s: suggestion.to_s,
                },
              }));
            }}
            style={{ padding: "9px 13px", background: modified ? "#765b25" : "#514574", color: "white", border: 0, borderRadius: 5, cursor: "pointer", fontWeight: 600 }}
          >
            {modified ? "Editing timestamps" : "Modify"}
          </button>
        </div>
      </div>
    );
  })
)}


                  <p style={{
                    color: "#a995ed",
                    fontSize: 12,
                    marginTop: 14,
                    fontWeight: 700,
                  }}>
                    Approved suggestions: {approvedSuggestions.length + modifiedSuggestions.length} / {editingPlan.suggestions.length} | Rejected: {rejectedSuggestions.length}
                  </p>
                <div style={{ marginTop: 14 }}>
  <button
    type="button"
    onClick={handleSaveApprovedEdits}
    disabled={savingApprovedEdits || approvedSuggestions.length === 0}
    style={{
      width: "100%",
      padding: 12,
      background: "#245c48",
      color: "white",
      border: 0,
      borderRadius: 7,
      fontWeight: 700,
      cursor: "pointer",
      opacity: savingApprovedEdits || approvedSuggestions.length === 0 ? 0.5 : 1,
    }}
  >
    {savingApprovedEdits ? "Saving..." : "Save Approved Cuts"}
  </button>


    <div style={{
  display: "flex",
  gap: 12,
  flexWrap: "wrap",
  marginTop: 16,
  marginBottom: 12,
}}>
  <label style={{ color: "#ffffff", fontSize: 13 }}>
    Sequence Format
    <select
      value={premiereSequenceFormat}
      onChange={(e) =>
        setPremiereSequenceFormat(
          e.target.value as "source" | "vertical" | "landscape" | "square"
        )
      }
      style={{
        display: "block",
        marginTop: 6,
        padding: 9,
        background: "#211b30",
        color: "white",
        border: "1px solid #8065c9",
        borderRadius: 6,
      }}
    >
      <option value="source">Source</option>
      <option value="vertical">Vertical (9:16)</option>
      <option value="landscape">Landscape (16:9)</option>
      <option value="square">Square (1:1)</option>
    </select>
  </label>

  <label style={{ color: "#ffffff", fontSize: 13 }}>
    Video Scaling
    <select
      value={premiereScaleMode}
      onChange={(e) =>
        setPremiereScaleMode(e.target.value as "fit" | "fill")
      }
      style={{
        display: "block",
        marginTop: 6,
        padding: 9,
        background: "#211b30",
        color: "white",
        border: "1px solid #8065c9",
        borderRadius: 6,
      }}
    >
      <option value="fit">Fit — show entire video</option>
      <option value="fill">Fill — cover entire frame</option>
    </select>
  </label>
</div>

    <button
  onClick={handlePremiereExport}
  disabled={exportingPremiere || !allSuggestionsReviewed || !transcriptionJobId}
  style={{
    padding: "10px 16px",
    borderRadius: 8,
    border: "1px solid #8065c9",
    background: "#30234d",
    color: "#ffffff",
    cursor: "pointer",
    marginLeft: 10,
  }}
>
  {exportingPremiere ? "Creating XML..." : "Create Premiere XML"}
</button>

    <p style={{ color: "#aaa5bd", fontSize: 11, marginTop: 9 }}>
      Creates an XML interchange file from saved decisions. Import it into Premiere Pro, or use the CreatorStudio AI CEP panel to build an approved native timeline. This button does not remotely control Premiere.
    </p>
    {editingPlan && !allSuggestionsReviewed && (
      <p style={{ color: "#e7c69f", fontSize: 11 }}>
        Review progress: {reviewedSuggestionCount}/{editingPlan.suggestions.length}. Every suggestion needs an explicit decision before handoff.
      </p>
    )}
    {premiereExportMessage && (
  <p style={{ color: "#a995ed", fontSize: 13 }}>
    {premiereExportMessage}
  </p>
)}

  {saveApprovedMessage && (
    <p style={{ color: "#72d6a5", fontSize: 12, marginTop: 10 }}>
      {saveApprovedMessage}
    </p>
  )}

  {saveApprovedError && (
    <p style={{ color: "#ff8585", fontSize: 12, marginTop: 10 }}>
      {saveApprovedError}
    </p>
  )}

  <button
    type="button"
    onClick={handleRenderApprovedVideo}
    disabled={renderingVideo || savingApprovedEdits}
    style={{
      width: "100%",
      padding: 13,
      marginTop: 14,
      background: "#8069df",
      color: "white",
      border: 0,
      borderRadius: 7,
      fontWeight: 700,
      cursor: "pointer",
      opacity: renderingVideo || savingApprovedEdits ? 0.5 : 1,
    }}
  >
    {renderingVideo ? "Rendering MP4..." : "Render Final MP4"}
  </button>

  {renderError && (
    <p style={{ color: "#ff8585", fontSize: 12, marginTop: 10 }}>
      {renderError}
    </p>
  )}

  {renderedVideo && (
    <div style={{ marginTop: 18 }}>
      <p style={{ color: "#72d6a5", fontWeight: 700 }}>
        Final video rendered successfully!
      </p>

      <video
        controls
        src={`http://127.0.0.1:8000${renderedVideo.download_url}`}
        style={{
          width: "100%",
          maxWidth: 480,
          borderRadius: 8,
          marginTop: 10,
        }}
      />

      <a
        href={`http://127.0.0.1:8000${renderedVideo.download_url}`}
        download={renderedVideo.filename}
        style={{
          display: "block",
          marginTop: 12,
          color: "#b9a5ff",
          fontWeight: 700,
        }}
      >
        Download Final MP4
      </a>

      <p style={{ color: "#d1cce0", fontSize: 12 }}>
        Duration: {renderedVideo.rendered_duration_seconds.toFixed(2)}s
        {" | "}
        Resolution: {renderedVideo.width} × {renderedVideo.height}
      </p>
    </div>
  )}

</div>

                </div>
              )}
                <button onClick={() => setPrompt("Create a cinematic gaming highlight video.")}>
                  Gaming highlights
                </button>
                <button onClick={() => setPrompt("Create a professional YouTube vlog.")}>
                  YouTube vlog
                </button>
                <button onClick={() => setPrompt("Create engaging vertical Shorts.")}>
                  Shorts
                </button>
              </div>

              {showQuestionnaire && (
                <div style={{
                  marginTop: 20,
                  padding: 16,
                  background: "#17152a",
                  border: "1px solid #514574",
                  borderRadius: 9,
                }}>
                  <div style={{ marginBottom: 16 }}>
                    <span className="eyebrow">AI DIRECTOR SETUP</span>
                    <h3 style={{ margin: "7px 0", color: "white" }}>
                      Let's plan your edit
                    </h3>
                    <p style={{ color: "#aaa5bd", fontSize: 12, lineHeight: 1.6 }}>
                      Tell the Director what you want. You can change these choices before each new edit.
                    </p>
                  </div>

                  <form onSubmit={saveEditingBrief}>
                    {([
                      {
                        key: "videoType",
                        label: "1. What type of video is this?",
                        options: ["Vlog", "Gaming", "Tutorial", "Podcast", "Talking head", "Streaming", "Travel", "Other"],
                      },
                      {
                        key: "platform",
                        label: "2. Where will you publish it?",
                        options: ["YouTube", "YouTube Shorts", "Instagram Reels", "TikTok", "Facebook", "Multiple platforms"],
                      },
                      {
                        key: "style",
                        label: "3. What editing style do you prefer?",
                        options: ["Professional", "Cinematic", "Energetic", "Educational", "Minimal and clean", "Documentary"],
                      },
                      {
                        key: "intensity",
                        label: "4. How much editing do you want?",
                        options: ["Light", "Balanced", "Aggressive"],
                      },
                      {
                        key: "captions",
                        label: "5. What caption style do you want?",
                        options: ["None", "Simple", "Animated", "Highlight important words"],
                      },
                      {
                        key: "targetDuration",
                        label: "6. What should the final duration be?",
                        options: ["Keep original length", "Under 1 minute", "1–3 minutes", "3–5 minutes", "5–10 minutes", "10–20 minutes", "20+ minutes"],
                      },
                    ] as const).map(item => (
                      <div key={item.key} style={{ marginBottom: 15 }}>
                        <label style={{
                          display: "block",
                          color: "#d1cce0",
                          fontSize: 12,
                          fontWeight: 700,
                          marginBottom: 7,
                        }}>
                          {item.label}
                        </label>
                        <select
                          value={directorPreferences[item.key]}
                          onChange={e => updatePreference(item.key, e.target.value)}
                          style={{
                            width: "100%",
                            padding: 10,
                            borderRadius: 6,
                            background: "#282344",
                            color: "white",
                            border: "1px solid #514574",
                          }}
                        >
                          {item.options.map(option => (
                            <option key={option} value={option}>{option}</option>
                          ))}
                        </select>
                      </div>
                    ))}

                    <div style={{
                      borderTop: "1px solid #393052",
                      paddingTop: 14,
                      marginTop: 8,
                    }}>
                      <strong style={{ color: "#a995ed", fontSize: 12 }}>
                        7. What should the Director look for?
                      </strong>

                      <label style={{
                        display: "flex",
                        gap: 9,
                        alignItems: "center",
                        color: "#d1cce0",
                        fontSize: 12,
                        marginTop: 12,
                      }}>
                        <input
                          type="checkbox"
                          checked={directorPreferences.removePauses}
                          onChange={e => updatePreference("removePauses", e.target.checked)}
                        />
                        Suggest removing long pauses
                      </label>

                      <label style={{
                        display: "flex",
                        gap: 9,
                        alignItems: "center",
                        color: "#d1cce0",
                        fontSize: 12,
                        marginTop: 12,
                      }}>
                        <input
                          type="checkbox"
                          checked={directorPreferences.removeMistakes}
                          onChange={e => updatePreference("removeMistakes", e.target.checked)}
                        />
                        Suggest removing mistakes and repeated takes
                      </label>

                      <label style={{
                        display: "flex",
                        gap: 9,
                        alignItems: "center",
                        color: "#d1cce0",
                        fontSize: 12,
                        marginTop: 12,
                      }}>
                        <input
                          type="checkbox"
                          checked={directorPreferences.createClips}
                          onChange={e => updatePreference("createClips", e.target.checked)}
                        />
                        Suggest short clips from this video
                      </label>
                    </div>

                    <div style={{
                      display: "flex",
                      gap: 9,
                      marginTop: 20,
                      flexWrap: "wrap",
                    }}>
                      <button
                        type="submit"
                        style={{
                          flex: 1,
                          minWidth: 130,
                          padding: 12,
                          background: "#8069df",
                          color: "white",
                          border: 0,
                          borderRadius: 6,
                          fontWeight: 700,
                        }}
                      >
                        Save Editing Brief
                      </button>

                      <button
                        type="button"
                        onClick={() => setShowQuestionnaire(false)}
                        style={{
                          padding: 12,
                          background: "#282344",
                          color: "white",
                          border: "1px solid #514574",
                          borderRadius: 6,
                        }}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                </div>
              )}
            </section>
          </div>

          <div className="lower-grid">
            <section id="media-library" className="panel media">
              <div className="panel-header">
                <div>
                  <span className="eyebrow">03 / ASSETS</span>
                  <h2>Media Library</h2>
                </div>

                <label className="import-btn">
                  {uploading ? "Uploading..." : "+ Import Video"}

                  <input
                    type="file"
                    accept="video/mp4,video/quicktime,video/x-matroska,video/x-msvideo,video/webm"
                    multiple
                    disabled={uploading}
                    onChange={async e => {
                      const selected = Array.from(e.target.files || []);

                      for (const file of selected) {
                        setUploading(true);

                        try {
                          const result = await importVideo(file);

                          const asset: VideoAsset = {
                            original_name: result.original_name || file.name,
                            filename: result.filename,
                            duration: Number(result.duration) || 0,
                            size_bytes: Number(result.size_bytes) || file.size,
                            width: result.width ?? null,
                            height: result.height ?? null,
                          };

                          setFiles(current => [...current, asset]);
                          selectVideo(asset);
                          setStatus("Video imported successfully");
                        } catch (error) {
                          setStatus(
                            error instanceof Error
                              ? error.message
                              : "Video upload failed"
                          );
                        } finally {
                          setUploading(false);
                        }
                      }

                      e.target.value = "";
                    }}
                  />
                </label>
              </div>

              <div className="media-content">
                {files.length === 0 ? (
                  <div className="empty-media">
                    <div>▣</div>
                    <strong>Your media goes here</strong>
                    <p>Import video assets to get started</p>
                  </div>
                ) : (
                  files.map((file, i) => (
                    <div
                      className="file-item"
                      key={file.filename || i}
                      onClick={() => selectVideo(file)}
                      style={{
                        cursor: "pointer",
                        borderColor: selectedVideo?.filename === file.filename
                          ? "#8069df"
                          : undefined,
                      }}
                    >
                      <div>
                        <strong>▣ {file.original_name}</strong>
                        <p>
                          Duration: {formatDuration(file.duration)}
                          {" · "}
                          Resolution: {file.width && file.height
                            ? `${file.width} × ${file.height}`
                            : "Unknown"}
                        </p>
                        <p>Format: {getVideoFormat(file.width, file.height)}</p>
                        <p>Size: {formatBytes(file.size_bytes)}</p>
                        <small>Click to preview this video</small>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </section>


<section id="workspace-tools" className="panel properties">
  <div className="panel-header">
    <div>
      <span className="eyebrow">04 / WORKSPACE</span>
      <h2>{active}</h2>
    </div>
    <span className="panel-menu">•••</span>
  </div>

  {active === "Projects" ? (
    <div className="property-content">
      <div className="property-icon">▣</div>
      <strong>Local Project Library</strong>
      <p>Save and reopen CreatorStudio project settings on this computer. Source videos and full Premiere projects are not copied into these project records.</p>
      <button type="button" onClick={() => void refreshStudioProjects()} disabled={projectsLoading}>
        {projectsLoading ? "Refreshing..." : "Refresh Projects"}
      </button>
      {projectsError && <p role="alert">{projectsError}</p>}
      {studioProjects.length === 0 && !projectsLoading && <p>No saved projects loaded. Select Refresh Projects to check the local library.</p>}
      <div style={{ display: "grid", gap: 10, marginTop: 14 }}>
        {studioProjects.map(item => (
          <div key={item.project_id} style={{ padding: 12, border: "1px solid #49415f", borderRadius: 8 }}>
            <strong>{item.name}</strong>
            <p style={{ margin: "6px 0" }}>Source: {item.source_name || "Not selected"}</p>
            <small>{item.saved_at ? new Date(item.saved_at).toLocaleString() : "Saved time unavailable"}</small>
            <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
              <button type="button" onClick={() => void openStudioProject(item.project_id)}>Open</button>
              <button type="button" onClick={() => void removeStudioProject(item.project_id)}>Delete Entry</button>
            </div>
          </div>
        ))}
      </div>
      <small>Opening restores supported settings. Re-import footage and regenerate transcription/editing plans. Deleting an entry never deletes source media.</small>
    </div>
  ) : active === "Premiere Pro" ? (
    <div className="property-content">
      <div className="property-icon">◉</div>
      <strong>Premiere Pro connection diagnostics</strong>
      <p>Check whether the local backend can see the required media tools, Premiere installation and CreatorStudio CEP panel.</p>
      <button type="button" onClick={() => void runLocalDiagnostics()} disabled={diagnosticsLoading}>
        {diagnosticsLoading ? "Checking local setup..." : "Run Diagnostics"}
      </button>
      {diagnosticsError && <p role="alert">{diagnosticsError}</p>}
      {localDiagnostics && (
        <div style={{ marginTop: 16, display: "grid", gap: 10 }}>
          {([
            ["Backend", localDiagnostics.backend],
            ["FFmpeg", localDiagnostics.ffmpeg],
            ["FFprobe", localDiagnostics.ffprobe],
            ["Premiere Pro", localDiagnostics.premiere_pro],
            ["CEP Panel", localDiagnostics.cep_panel],
          ] as const).map(([label, item]) => (
            <div key={label} style={{ padding: 10, border: "1px solid #49415f", borderRadius: 8 }}>
              <strong>{label}: {item.available ? "Detected" : "Not detected"}</strong>
              {"detail" in item && <p>{item.detail}</p>}
              {"path" in item && item.path && <small style={{ overflowWrap: "anywhere" }}>{item.path}</small>}
            </div>
          ))}
          <small>{localDiagnostics.note}</small>
        </div>
      )}
    </div>
  ) : active === "Subtitles" ? (
    <div className="property-content">
      <div className="property-icon">CC</div>
      <strong>Transcript and subtitle workspace</strong>
      <p>{transcript ? "Transcript loaded for the current transcription job." : "Import footage and run transcription in AI Director to make transcript text available here."}</p>
      {transcript ? (
        <pre style={{ whiteSpace: "pre-wrap", maxHeight: 360, overflow: "auto" }}>{transcript}</pre>
      ) : (
        <button type="button" onClick={() => navigateTo("AI Director")}>Open AI Director</button>
      )}
      <small>Subtitle styling, timing edits and SRT export are not connected yet.</small>
    </div>
  ) : active === "Motion Graphics" ? (
    <div className="property-content">
      <div className="property-icon">◈</div>
      <strong>Motion graphics workspace</strong>
      <p>Reference analysis can identify motion-graphics styles. Automatic title, animation and Premiere graphics placement are not yet enabled.</p>
      <p>Analyzed motion-graphics references: {references.filter(item => item.category === "Motion_Graphics" && item.analysis_status === "completed").length}</p>
      <button type="button" onClick={() => navigateTo("Reference Library")}>Manage Motion Graphics References</button>
    </div>
  ) : active === "Audio Studio" ? (
    <div className="property-content">
      <div className="property-icon">♫</div>
      <strong>Audio workspace</strong>
      <p>Audio analysis currently supports reference profiling and transcription preparation. Music placement, mixing and audio-effect execution are not connected yet.</p>
      <p>{transcript ? "A transcript is available for the selected source." : "No transcript is loaded for the current source."}</p>
      <button type="button" onClick={() => navigateTo("AI Director")}>Open source analysis</button>
    </div>
  ) : active === "Color Studio" ? (
    <div className="property-content">
      <div className="property-icon">◉</div>
      <strong>Color workspace</strong>
      <p>Color grading controls are not connected yet. Source media remains unchanged; no color effects are applied by this panel.</p>
      <p>Selected source: {selectedVideo?.original_name || "None"}</p>
      <p>Resolution: {selectedVideo?.width && selectedVideo?.height ? `${selectedVideo.width} × ${selectedVideo.height}` : "Not available"}</p>
    </div>
  ) : active === "Reference Library" ? (
    <div className="property-content">
      <div className="property-icon">▤</div>
      <strong>Reference Video Library</strong>
      <p>
        Upload editing examples and analyze their style profiles.
      </p>

      <div style={{ marginTop: "16px" }}>
        <label htmlFor="reference-category">
          Reference Category
        </label>
        <select
          id="reference-category"
          value={referenceCategory}
          onChange={(event) =>
            setReferenceCategory(event.target.value as ReferenceCategory)
          }
          disabled={referenceLoading}
        >
          <option value="Gaming">Gaming</option>
          <option value="Long_Form">Long Form</option>
          <option value="Shorts">Shorts</option>
          <option value="Cinematic">Cinematic</option>
          <option value="Audio">Audio</option>
          <option value="Captions">Captions</option>
          <option value="Motion_Graphics">Motion Graphics</option>
        </select>
      </div>

      <div style={{ marginTop: "16px" }}>
        <label htmlFor="reference-file">
          Upload Reference Video
        </label>
        <input
          id="reference-file"
          type="file"
          accept=".mp4,.mov,.mkv,.avi,.webm"
          disabled={referenceLoading}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) {
              void handleReferenceUpload(file);
              event.target.value = "";
            }
          }}
        />
      </div>

      {referenceMessage && (
        <p>{referenceMessage}</p>
      )}

      <div style={{ marginTop: "20px", width: "100%", textAlign: "left" }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
          <strong>Saved References ({references.length})</strong>
          <small style={{ color: "#aaa5bd" }}>{analyzedReferenceCount} analyzed · {selectedReferenceIds.length} selected</small>
        </div>

        <input
          type="search"
          aria-label="Search reference videos"
          placeholder="Search by name or category..."
          value={referenceSearch}
          onChange={event => setReferenceSearch(event.target.value)}
          style={{ width: "100%", boxSizing: "border-box", marginTop: 10, padding: 9, borderRadius: 6 }}
        />
        <select
          aria-label="Filter reference analysis status"
          value={referenceStatusFilter}
          onChange={event => setReferenceStatusFilter(event.target.value as typeof referenceStatusFilter)}
          style={{ width: "100%", marginTop: 8, padding: 9, borderRadius: 6 }}
        >
          <option value="all">All analysis statuses</option>
          <option value="completed">Analyzed and ready</option>
          <option value="pending">Pending analysis</option>
          <option value="processing">Analysis in progress</option>
          <option value="failed">Analysis failed</option>
        </select>

        {referenceLoading && <p>Working...</p>}

        {references.length === 0 && (
          <p>No reference videos uploaded yet.</p>
        )}
        {references.length > 0 && filteredReferences.length === 0 && (
          <p>No references match this search and status filter.</p>
        )}

        {filteredReferences.map((reference) => (
          <div
            key={reference.reference_id}
            style={{
              padding: "12px",
              marginTop: "10px",
              border: "1px solid #444",
              borderRadius: "8px",
            }}
          >
            <strong>{reference.original_name}</strong>
            <label style={{ display: "block", marginTop: "8px" }}>
  <input
    type="checkbox"
    checked={selectedReferenceIds.includes(reference.reference_id)}
    disabled={reference.analysis_status !== "completed"}
    onChange={(event) => {
      setSelectedReferenceIds((current) =>
        event.target.checked
          ? [...current, reference.reference_id]
          : current.filter((id) => id !== reference.reference_id)
      );
    }}
  />
  Use as editing reference
</label>
            <p>
              Category: {reference.category}
            </p>
            <p>
              Duration: {
                typeof reference.duration === "number"
                ? reference.duration.toFixed(1)
                : "Unknown"
              } seconds
            </p>
            <p>
              Analysis: {reference.analysis_status}
            </p>
            <button
              type="button"
              disabled={
                referenceLoading ||
                reference.analysis_status === "processing"
              }
              onClick={() =>
                void handleReferenceAnalysis(reference.reference_id)
              }
            >
              Analyze Reference
            </button>
          </div>
        ))}
      </div>
    </div>
  ) : (
    <div className="property-content">
      <div className="property-icon">✦</div>
      <strong>{active} workspace</strong>
      <p>
        This workspace is being built. Its editing functions will be
        connected step by step.
      </p>
    </div>
  )}
</section>
          </div>

          <section id="review-export" className="panel timeline">
            <div className="panel-header">
              <div>
                <span className="eyebrow">05 / SEQUENCER</span>
                <h2>Editing Timeline</h2>
              </div>

              <div className="timeline-actions">
                <span>{formatDuration(currentTime)}</span>
                <button onClick={() => setStatus("Timeline tools coming next")}>
                  + Track
                </button>
              </div>
            </div>

            <p style={{ color: "#aaa5bd", fontSize: 11, margin: "0 0 10px" }}>
              Workspace preview only. Native clip placement and timeline execution happen in Premiere Pro after all suggestions are reviewed and saved.
            </p>
            <div className="ruler">
              <span>00:00</span>
              <span>00:10</span>
              <span>00:20</span>
              <span>00:30</span>
              <span>00:40</span>
              <span>00:50</span>
            </div>

            {["V2  GRAPHICS", "V1  VIDEO", "A1  AUDIO", "A2  MUSIC"].map(track => (
              <div className="track" key={track}>
                <div className="track-name">{track}</div>
                <div className="track-lane">
                  <span>Drop media here</span>
                </div>
              </div>
            ))}
          </section>

          <footer>
            <span>CREATORSTUDIO AI</span> · Free-first · Local-first · Built for creators
          </footer>
        </main>
      </div>
    </div>
  );
}

export default App;
