
import { useRef, useState } from "react";
import "./App.css";
import {
  importVideo,
  startTranscription,
  getTranscriptionJob,
  getTranscript,
  type TranscriptionLanguage,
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

const tools = [
  ["▧", "Media", "Import and organize footage"],
  ["✦", "AI Director", "Plan and automate edits"],
  ["◈", "Motion Graphics", "Titles and animations"],
  ["♫", "Audio Studio", "Music and sound mixing"],
  ["CC", "Subtitles", "Captions and transcripts"],
  ["◉", "Color Studio", "Correction and grading"],
  ["⇧", "Export", "Render final videos"],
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
    setStatus(`Detected: ${getVideoFormat(asset.width, asset.height)}`);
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

    setStatus("Transcription job started. Analyzing audio...");

    let job = await getTranscriptionJob(started.job_id);

    while (
      job.status === "queued" ||
      job.status === "processing"
    ) {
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

  const detectedFormat = getVideoFormat(
    selectedVideo?.width ?? null,
    selectedVideo?.height ?? null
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
            onClick={() => setStatus("Project save feature coming next")}
          >
            Save Project
          </button>
          <button
            className="export-btn"
            onClick={() => setActive("Export")}
          >
            Export Video ↗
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
              onClick={() => setActive(name)}
            >
              <span className="nav-icon">{icon}</span>
              {name}
            </button>
          ))}

          <div className="side-label integration-label">INTEGRATIONS</div>

          <button className="nav-item" onClick={() => setStatus("Premiere Pro integration: setup pending")}>
            ◩ Premiere Pro
          </button>

          <button className="nav-item" onClick={() => setStatus("CapCut handoff: setup pending")}>
            ◩ CapCut
          </button>

          <button className="nav-item" onClick={() => setStatus("OBS connection: setup pending")}>
            ◩ OBS Studio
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
            <section className="panel monitor">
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

            <section className="panel director">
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
                  <p>Describe your vision. I'll help plan the edit.</p>
                </div>
              </div>

              <div className="prompt-label">CREATIVE INSTRUCTIONS</div>

              <textarea
                value={prompt}
                onChange={e => setPrompt(e.target.value)}
                placeholder="Example: Turn my GTA 5 gameplay into a cinematic YouTube video with dramatic cuts, music and animated titles..."
              />

              <div className="director-bottom">
  <span>
    {selectedVideo
      ? `Selected: ${selectedVideo.original_name}`
      : "Import a video first"}
  </span>

  <button
    onClick={handleTranscription}
    disabled={!selectedVideo || transcribing}
  >
    {transcribing ? "Transcribing..." : "Transcribe Video ↗"}
  </button>
</div>

      


     <div style={{ marginTop: 16 }}>
  <label
    style={{
      display: "block",
      color: "#a995ed",
      fontSize: 11,
      fontWeight: 700,
      marginBottom: 8,
    }}
  >
    TRANSCRIPTION LANGUAGE
  </label>

  <select
    value={language}
    onChange={e =>
      setLanguage(e.target.value as TranscriptionLanguage)
    }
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

{transcript && (
  <div
    style={{
      marginTop: 18,
      padding: 14,
      background: "#19172a",
      border: "1px solid #514574",
      borderRadius: 8,
    }}
  >
    <strong style={{ color: "#a995ed", fontSize: 12 }}>
      GENERATED TRANSCRIPT
    </strong>

    <pre
      style={{
        whiteSpace: "pre-wrap",
        overflowWrap: "anywhere",
        maxHeight: 300,
        overflowY: "auto",
        color: "#d1cce0",
        fontSize: 12,
        lineHeight: 1.7,
        marginTop: 12,
      }}
    >
      {transcript}
    </pre>
  </div>
)}

              <div className="suggestions">
                <button onClick={() => setPrompt("Create a cinematic GTA 5 gaming highlight video.")}>
                  Gaming highlights
                </button>
                <button onClick={() => setPrompt("Create a professional YouTube vlog.")}>
                  YouTube vlog
                </button>
                <button onClick={() => setPrompt("Create engaging vertical Shorts.")}>
                  Shorts
                </button>
              </div>
            </section>
          </div>

          <div className="lower-grid">
            <section className="panel media">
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
                    <div>▧</div>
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
                        <strong>▧ {file.original_name}</strong>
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

            <section className="panel properties">
              <div className="panel-header">
                <div>
                  <span className="eyebrow">04 / WORKSPACE</span>
                  <h2>{active}</h2>
                </div>
                <span className="panel-menu">•••</span>
              </div>

              <div className="property-content">
                <div className="property-icon">✦</div>
                <strong>{active} workspace</strong>
                <p>
                  This workspace is being built. Its editing functions will be
                  connected step by step.
                </p>
              </div>
            </section>
          </div>

          <section className="panel timeline">
            <div className="panel-header">
              <div>
                <span className="eyebrow">05 / SEQUENCER</span>
                <h2>Editing Timeline</h2>
              </div>

              <div className="timeline-actions">
                <span>{formatDuration(currentTime)}</span>
                <button onClick={() => setStatus("Timeline tools coming next")}>
                  ＋ Track
                </button>
              </div>
            </div>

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
