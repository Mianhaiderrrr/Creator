
const API_URL = "http://127.0.0.1:8000";

export async function importVideo(file: File) {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_URL}/import-video`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    throw new Error(`Import failed: ${response.status}`);
  }

  const result = await response.json();

  if (result.error) {
    throw new Error(result.error);
  }

  return result;
}

export type TranscriptionLanguage = "en" | "hi";

export type TranscriptionJob = {
  job_id: string;
  status: "queued" | "processing" | "completed" | "failed";
  message: string;
  language: TranscriptionLanguage;
  model: string;
  transcript_available: boolean;
};

export type TranscriptResult = {
  job_id: string;
  transcript: string;
  words: unknown;
};

export async function startTranscription(
  filename: string,
  language: TranscriptionLanguage = "en"
): Promise<{ job_id: string; status: string; message: string }> {
  const response = await fetch(`${API_URL}/transcribe`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ filename, language }),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not start transcription");
  }

  return response.json();
}

export async function getTranscriptionJob(
  jobId: string
): Promise<TranscriptionJob> {
  const response = await fetch(`${API_URL}/jobs/${jobId}`);

  if (!response.ok) {
    throw new Error("Could not check transcription status");
  }

  return response.json();
}

export async function getTranscript(
  jobId: string
): Promise<TranscriptResult> {
  const response = await fetch(`${API_URL}/jobs/${jobId}/transcript`);

  if (!response.ok) {
    throw new Error("Could not retrieve transcript");
  }

  return response.json();
}




export type EditingSuggestion = {
  id: number;
  from_s: number;
  to_s: number;
  reason: string;
  text: string;
  approved: boolean;

  action?: string;
  category?: string;
  duration_seconds?: number;

  evidence?: {
    source: string;
    type: string;
    reason: string;
    transcript_text: string;
  };

  confidence?: "low" | "medium" | "high";
  review_status?: "pending" | "approved" | "rejected";

  validation_warnings?: string[];
  visually_verified?: boolean;
  visual_verification_status?:
    | "not_inspected"
    | "needs_review"
    | "verified";
  visual_verification_reason?: string;
  visual_context?: {
    status: "context_only" | "unavailable";
    matching_window_seconds: number;
    frames: {
      candidate_id?: number | string;
      frame_label?: string;
      timestamp_seconds: number;
      distance_from_edit_seconds: number;
      caption?: string;
      primary_category?: string;
      scene_tags?: string[];
      classification_confidence?: string;
      review_status?: string;
      visually_verified?: boolean;
    }[];
    visually_verified: boolean;
    note: string;
  };
};

export type EditingPlan = {
  job_id: string;
  summary: {
    original_seconds?: number;
    edited_seconds?: number;
    removed_seconds?: number;
    removed_by_reason?: Record<string, number>;
    pieces_kept?: number;
  };
  suggestions: EditingSuggestion[];
  reference_recommendations: {
    reference: string;
    title: string;
    detail: string;
  }[];
  prompt_analysis?: {
    status: string;
    detected_intents: { intent: string; matched_terms: string[]; implementation_status: string }[];
    not_supported_yet: string[];
    execution_status: string;
    recognized_count: number;
    note: string;
  };
  creative_brief?: {
    prompt: string;
    director_preferences: Record<string, string | boolean>;
    reference_ids: string[];
    intensity: string;
    remove_pauses: boolean;
  };
  message: string;
};




export async function createEditingPlan(
  jobId: string,
  removePauses: boolean = true,
  intensity: "Light" | "Balanced" | "Aggressive" = "Balanced",
  referenceIds: string[] = [],
  prompt: string = "",
  directorPreferences: Record<string, string | boolean> = {}
): Promise<EditingPlan> {
  const response = await fetch(
    `${API_URL}/jobs/${jobId}/editing-plan`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        remove_pauses: removePauses,
        intensity,
        reference_ids: referenceIds,
        prompt,
        director_preferences: directorPreferences,
      }),
    }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not create editing plan");
  }

  return response.json();
}




export type EditingDecisionInput = {
  id: number;
  status: "approved" | "rejected" | "modified";
  from_s?: number;
  to_s?: number;
};

export async function saveApprovedEdits(
  jobId: string,
  approvedIds: number[],
  decisions: EditingDecisionInput[] = []
): Promise<{ message: string; approved_count: number; rendered: boolean }> {
  const response = await fetch(
    `${API_URL}/jobs/${jobId}/editing-plan/approve`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        approved_ids: approvedIds,
        decisions,
      }),
    }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not save approved edits");
  }

  return response.json();
}



export type PremiereExportResult = {
  message: string;
  filename: string;
  clip_count: number;
  duration_seconds: number;
  width: number;
  height: number;
  frame_rate: number;
  rendered: boolean;
};

export type PremiereSequenceFormat =
  | "source"
  | "vertical"
  | "landscape"
  | "square";

export type PremiereScaleMode = "fit" | "fill";

export async function exportPremiereXML(
  jobId: string,
  sequenceFormat: PremiereSequenceFormat = "source",
  scaleMode: PremiereScaleMode = "fit"
): Promise<PremiereExportResult> {
  const response = await fetch(
    `${API_URL}/jobs/${jobId}/premiere-export`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        sequence_format: sequenceFormat,
        scale_mode: scaleMode,
      }),
    }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not export Premiere XML");
  }

  return response.json();
}






export type ReferenceCategory =
  | "Audio"
  | "Captions"
  | "Cinematic"
  | "Gaming"
  | "Long_Form"
  | "Motion_Graphics"
  | "Shorts";

export type ReferenceVideo = {
  reference_id: string;
  original_name: string;
  filename: string;
  category: ReferenceCategory;
  path: string;
  duration: number;
  size_bytes: number;
  width: number;
  height: number;
  frame_rate: string;
  analysis_status: "pending" | "processing" | "completed" | "failed";
  analysis_error?: string | null;
  style_profile?: Record<string, unknown> | null;
};

export async function uploadReference(
  file: File,
  category: ReferenceCategory
): Promise<ReferenceVideo> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(
    `${API_URL}/references/import?category=${encodeURIComponent(category)}`,
    {
      method: "POST",
      body: formData,
    }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not upload reference video");
  }

  const result = await response.json();
  return result.reference;
}

export async function getReferences(): Promise<{
  references: ReferenceVideo[];
}> {
  const response = await fetch(`${API_URL}/references`);

  if (!response.ok) {
    throw new Error("Could not load reference videos");
  }

  return response.json();
}

export async function analyzeReference(
  referenceId: string
): Promise<{
  message: string;
  reference_id: string;
  style_profile: Record<string, unknown>;
}> {
  const response = await fetch(
    `${API_URL}/references/${referenceId}/analyze`,
    { method: "POST" }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Reference analysis failed");
  }

  return response.json();
}



export type RenderVideoResult = {
  message: string;
  filename: string;
  download_url: string;
  width: number;
  height: number;
  original_duration_seconds: number;
  rendered_duration_seconds: number;
  approved_cuts: number;
  file_size_bytes: number;
  rendered: boolean;
};

export async function renderApprovedVideo(
  jobId: string
): Promise<RenderVideoResult> {
  const response = await fetch(
    `${API_URL}/jobs/${jobId}/render`,
    {
      method: "POST",
    }
  );

  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not render video");
  }

  return response.json();
}


export type LocalDiagnostics = {
  backend: { available: boolean; detail: string };
  ffmpeg: { available: boolean; path: string | null };
  ffprobe: { available: boolean; path: string | null };
  premiere_pro: { available: boolean; path: string | null };
  cep_panel: { available: boolean; path: string | null };
  note: string;
};

export async function getLocalDiagnostics(): Promise<LocalDiagnostics> {
  const response = await fetch(`${API_URL}/diagnostics`);
  if (!response.ok) {
    throw new Error(`Local diagnostics failed: ${response.status}`);
  }
  return response.json();
}


export type StudioProjectSummary = {
  project_id: string;
  name: string;
  saved_at: string | null;
  source_name: string | null;
};

export async function listStudioProjects(): Promise<StudioProjectSummary[]> {
  const response = await fetch(`${API_URL}/projects`);
  if (!response.ok) throw new Error(`Could not load projects: ${response.status}`);
  const result = await response.json();
  return result.projects;
}

export async function saveStudioProject(
  name: string,
  snapshot: Record<string, unknown>
): Promise<{ project_id: string; name: string; saved_at: string }> {
  const response = await fetch(`${API_URL}/projects`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, snapshot }),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not save project");
  }
  return response.json();
}

export async function getStudioProject(
  projectId: string
): Promise<{ project_id: string; name: string; saved_at: string; snapshot: Record<string, unknown> }> {
  const response = await fetch(`${API_URL}/projects/${encodeURIComponent(projectId)}`);
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not open project");
  }
  return response.json();
}

export async function deleteStudioProject(projectId: string): Promise<void> {
  const response = await fetch(`${API_URL}/projects/${encodeURIComponent(projectId)}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.detail || "Could not delete project");
  }
}
