
import { useState } from "react";

type EditingBrief = {
  videoType: string;
  style: string;
  duration: string;
  captions: string;
  audio: string;
  instructions: string;
};

const initialBrief: EditingBrief = {
  videoType: "Instagram Reel",
  style: "Professional cinematic",
  duration: "Keep the best moments",
  captions: "Animated captions",
  audio: "Mix voice and music",
  instructions: "",
};

function createEditingPlan(brief: EditingBrief) {
  const tasks = [
    "Analyze the complete footage and inspect its resolution, duration and audio.",
    "Detect scene changes and identify the most useful moments.",
    "Select clips according to your requested video style and duration.",
    "Arrange selected clips into a coherent beginning, middle and ending.",
    "Review cuts and remove unnecessary pauses or unwanted sections.",
  ];

  if (brief.style === "Professional cinematic") {
    tasks.push(
      "Apply cinematic pacing, suitable transitions and consistent color correction."
    );
  } else if (brief.style === "Fast-paced social media") {
    tasks.push(
      "Use energetic pacing, concise cuts and visually engaging transitions."
    );
  } else if (brief.style === "Gaming montage") {
    tasks.push(
      "Prioritize exciting gameplay moments and synchronize cuts with important action."
    );
  } else if (brief.style === "Documentary") {
    tasks.push(
      "Arrange scenes in a clear storytelling sequence with restrained transitions."
    );
  } else {
    tasks.push(
      "Use natural pacing and simple, clean transitions."
    );
  }

  if (brief.captions !== "No subtitles") {
    tasks.push(
      `Generate and synchronize ${brief.captions.toLowerCase()} with the spoken audio.`
    );
  }

  if (brief.audio === "Mix voice and music") {
    tasks.push(
      "Balance original voice audio with suitable background music."
    );
  } else if (brief.audio === "Reduce background noise") {
    tasks.push(
      "Analyze the original audio and reduce unwanted background noise where possible."
    );
  } else if (brief.audio === "Choose suitable background music") {
    tasks.push(
      "Select suitable background music while preserving important original audio."
    );
  } else {
    tasks.push("Preserve the original audio.");
  }

  tasks.push(
    "Check synchronization, transitions, audio levels and final video quality.",
    "Prepare a preview and editing report for your approval."
  );

  return {
    title: `${brief.videoType} Editing Plan`,
    output: brief.videoType,
    style: brief.style,
    duration: brief.duration,
    captions: brief.captions,
    audio: brief.audio,
    tasks,
  };
}

export default function Director() {
  const [brief, setBrief] = useState<EditingBrief>(initialBrief);
  const [plan, setPlan] = useState<ReturnType<typeof createEditingPlan> | null>(
    null
  );
  const [approved, setApproved] = useState(false);

  function updateBrief<K extends keyof EditingBrief>(
    key: K,
    value: EditingBrief[K]
  ) {
    setBrief(current => ({ ...current, [key]: value }));
    setPlan(null);
    setApproved(false);
  }

  function generatePlan() {
    setPlan(createEditingPlan(brief));
    setApproved(false);
  }

  const selectStyle: React.CSSProperties = {
    width: "100%",
    padding: 11,
    borderRadius: 7,
    border: "1px solid #49415f",
    background: "#211e34",
    color: "#ffffff",
    fontSize: 13,
    outline: "none",
  };

  const labelStyle: React.CSSProperties = {
    display: "block",
    color: "#c9c2e0",
    fontSize: 12,
    fontWeight: 700,
    marginBottom: 8,
  };

  const sectionStyle: React.CSSProperties = {
    marginBottom: 17,
  };

  return (
    <div style={{ color: "#f4f1ff" }}>
      <div style={{ marginBottom: 22 }}>
        <div style={{ color: "#a995ed", fontSize: 11, fontWeight: 700 }}>
          ✦ AI EDITING ASSISTANT
        </div>
        <h2 style={{ margin: "7px 0", fontSize: 22 }}>
          Tell me your vision.
        </h2>
        <p style={{ color: "#aaa5bd", fontSize: 13, lineHeight: 1.6 }}>
          Answer a few questions. I'll prepare an editing plan for your video.
        </p>
      </div>

      <div style={sectionStyle}>
        <label style={labelStyle}>1. WHAT ARE WE CREATING?</label>
        <select
          style={selectStyle}
          value={brief.videoType}
          onChange={e => updateBrief("videoType", e.target.value)}
        >
          <option>Instagram Reel</option>
          <option>YouTube video</option>
          <option>YouTube Shorts</option>
          <option>Gaming highlights</option>
          <option>Vlog</option>
          <option>Documentary</option>
          <option>Custom project</option>
        </select>
      </div>

      <div style={sectionStyle}>
        <label style={labelStyle}>2. CHOOSE YOUR EDITING STYLE</label>
        <select
          style={selectStyle}
          value={brief.style}
          onChange={e => updateBrief("style", e.target.value)}
        >
          <option>Professional cinematic</option>
          <option>Fast-paced social media</option>
          <option>Gaming montage</option>
          <option>Documentary</option>
          <option>Natural and simple</option>
        </select>
      </div>

      <div style={sectionStyle}>
        <label style={labelStyle}>3. FINAL VIDEO DURATION</label>
        <select
          style={selectStyle}
          value={brief.duration}
          onChange={e => updateBrief("duration", e.target.value)}
        >
          <option>Keep the best moments</option>
          <option>Under 30 seconds</option>
          <option>30–60 seconds</option>
          <option>1–3 minutes</option>
          <option>3–5 minutes</option>
          <option>Keep original duration</option>
        </select>
      </div>

      <div style={sectionStyle}>
        <label style={labelStyle}>4. SUBTITLE PREFERENCE</label>
        <select
          style={selectStyle}
          value={brief.captions}
          onChange={e => updateBrief("captions", e.target.value)}
        >
          <option>Animated captions</option>
          <option>Simple subtitles</option>
          <option>No subtitles</option>
        </select>
      </div>

      <div style={sectionStyle}>
        <label style={labelStyle}>5. AUDIO PREFERENCE</label>
        <select
          style={selectStyle}
          value={brief.audio}
          onChange={e => updateBrief("audio", e.target.value)}
        >
          <option>Mix voice and music</option>
          <option>Keep original audio</option>
          <option>Reduce background noise</option>
          <option>Choose suitable background music</option>
        </select>
      </div>

      <div style={sectionStyle}>
        <label style={labelStyle}>ADDITIONAL INSTRUCTIONS (OPTIONAL)</label>
        <textarea
          value={brief.instructions}
          onChange={e => updateBrief("instructions", e.target.value)}
          placeholder="Example: Keep my best moments, remove boring parts, use smooth transitions and make the opening interesting..."
          rows={4}
          style={{
            ...selectStyle,
            resize: "vertical",
            fontFamily: "inherit",
          }}
        />
      </div>

      <button
        onClick={generatePlan}
        style={{
          width: "100%",
          padding: 13,
          border: 0,
          borderRadius: 7,
          background: "#8069df",
          color: "white",
          fontWeight: 700,
          cursor: "pointer",
          fontSize: 13,
        }}
      >
        ✦ Generate Editing Plan
      </button>

      {plan && (
        <div
          style={{
            marginTop: 22,
            padding: 15,
            background: "#19172a",
            border: "1px solid #514574",
            borderRadius: 9,
          }}
        >
          <div style={{ color: "#a995ed", fontSize: 11, fontWeight: 700 }}>
            YOUR EDITING PLAN
          </div>

          <h3 style={{ margin: "9px 0" }}>{plan.title}</h3>

          <p style={{ color: "#bcb5d0", fontSize: 12 }}>
            Style: {plan.style}
          </p>
          <p style={{ color: "#bcb5d0", fontSize: 12 }}>
            Duration: {plan.duration}
          </p>

          <div style={{ marginTop: 17, fontWeight: 700, fontSize: 13 }}>
            Editing tasks
          </div>

          <ol style={{ paddingLeft: 20, lineHeight: 1.7 }}>
            {plan.tasks.map((task, index) => (
              <li
                key={index}
                style={{
                  color: "#d1cce0",
                  fontSize: 12,
                  marginBottom: 9,
                }}
              >
                {task}
              </li>
            ))}
          </ol>

          {brief.instructions.trim() && (
            <div style={{ fontSize: 12, color: "#c8baff" }}>
              Your instructions: {brief.instructions}
            </div>
          )}

          <div
            style={{
              padding: 10,
              marginTop: 15,
              borderRadius: 6,
              background: "#29233d",
              color: "#d4caff",
              fontSize: 12,
            }}
          >
            This is a proposed plan, not an executed edit. No original footage
            has been changed.
          </div>

          <button
            onClick={() => setApproved(true)}
            style={{
              width: "100%",
              marginTop: 13,
              padding: 11,
              border: 0,
              borderRadius: 6,
              background: approved ? "#286b50" : "#8069df",
              color: "white",
              fontWeight: 700,
              cursor: "pointer",
            }}
          >
            {approved ? "✓ Plan Approved" : "Approve Editing Plan"}
          </button>

          {approved && (
            <p style={{ fontSize: 12, color: "#a8e2c4" }}>
              Plan approved. The next development step is connecting it to the
              actual editing engine.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
