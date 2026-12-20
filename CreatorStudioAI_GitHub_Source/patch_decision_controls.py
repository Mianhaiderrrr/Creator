from pathlib import Path
import re
import shutil
from datetime import datetime

app_path = Path("frontend/src/App.tsx")
api_path = Path("frontend/src/api.ts")

app = app_path.read_text(encoding="utf-8")
api = api_path.read_text(encoding="utf-8")

def replace_once(source, pattern, replacement, count, label, flags=0):
    result, found = re.subn(pattern, replacement, source, count=0, flags=flags)
    if found != count:
        raise RuntimeError(f"{label}: expected {count} match(es), found {found}. No files changed.")
    return result

# ----- API: support individual decisions -----
api = replace_once(
    api,
    r'export async function saveApprovedEdits\(\s*jobId: string,\s*approvedIds: number\[\]\s*\): Promise<\{ message: string; approved_count: number; rendered: boolean \}> \{',
    '''export type EditingDecisionInput = {
  id: number;
  status: "approved" | "rejected" | "modified";
  from_s?: number;
  to_s?: number;
};

export async function saveApprovedEdits(
  jobId: string,
  approvedIds: number[],
  decisions: EditingDecisionInput[] = []
): Promise<{ message: string; approved_count: number; rendered: boolean }> {''',
    1, "API function signature"
)

api = replace_once(
    api,
    r'body: JSON\.stringify\(\{\s*approved_ids: approvedIds,\s*\}\),',
    '''body: JSON.stringify({
        approved_ids: approvedIds,
        decisions,
      }),''',
    1, "API request body"
)

# ----- App state -----
app = replace_once(
    app,
    r'  const \[approvedSuggestions, setApprovedSuggestions\] = useState<number\[\]>\(\[\]\);',
    '''  const [approvedSuggestions, setApprovedSuggestions] = useState<number[]>([]);
  const [rejectedSuggestions, setRejectedSuggestions] = useState<number[]>([]);
  const [modifiedSuggestions, setModifiedSuggestions] = useState<number[]>([]);
  const [modifiedRanges, setModifiedRanges] = useState<Record<number, { from_s: number; to_s: number }>>({});''',
    1, "App decision state"
)

# Reset the additional decision states wherever a new plan resets approvals.
def reset_replacement(match):
    indent = match.group(1)
    return (
        f"{indent}setApprovedSuggestions([]);\n"
        f"{indent}setRejectedSuggestions([]);\n"
        f"{indent}setModifiedSuggestions([]);\n"
        f"{indent}setModifiedRanges({{}});"
    )

app, reset_count = re.subn(
    r'(?m)^(\s*)setApprovedSuggestions\(\[\]\);',
    reset_replacement,
    app
)
if reset_count != 2:
    raise RuntimeError(f"Decision reset locations: expected 2, found {reset_count}. No files changed.")

# Build the rejected/modified decisions and validate modified timestamps.
app = replace_once(
    app,
    r'(?m)^  async function handleSaveApprovedEdits\(\) \{',
    '''  function buildEditingDecisions() {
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

  async function handleSaveApprovedEdits() {''',
    1, "Decision builder"
)

# Pass the additional decisions to both API calls.
app = replace_once(
    app,
    r'saveApprovedEdits\(\s*transcriptionJobId,\s*approvedSuggestions\s*\)',
    'saveApprovedEdits(transcriptionJobId, approvedSuggestions, buildEditingDecisions())',
    2, "Save and render API calls"
)

# Add card-level decision state.
app = replace_once(
    app,
    r'    const approved = approvedSuggestions\.includes\(suggestion\.id\);',
    '''    const approved = approvedSuggestions.includes(suggestion.id);
    const rejected = rejectedSuggestions.includes(suggestion.id);
    const modified = modifiedSuggestions.includes(suggestion.id);
    const currentRange = modifiedRanges[suggestion.id] || {
      from_s: suggestion.from_s,
      to_s: suggestion.to_s,
    };''',
    1, "Suggestion decision variables"
)

# Replace the existing approve-only button with three decision controls.
button_pattern = (
    r'        <button\s+type="button"\s+onClick=\{\(\) => \{\s*'
    r'setApprovedSuggestions\(current =>\s*'
    r'approved\s*\?\s*current\.filter\(id => id !== suggestion\.id\)\s*'
    r':\s*\[\.\.\.current, suggestion\.id\]\s*\);\s*'
    r'\}\}\s*style=\{\{.*?\}\}\s*>.*?</button>'
)

new_controls = '''        {modified && (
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
        </div>'''

app = replace_once(app, button_pattern, new_controls, 1, "Approval button", re.S)

app = replace_once(
    app,
    r'Approved suggestions: \{approvedSuggestions\.length\} / \{editingPlan\.suggestions\.length\}',
    'Approved suggestions: {approvedSuggestions.length + modifiedSuggestions.length} / {editingPlan.suggestions.length} | Rejected: {rejectedSuggestions.length}',
    1, "Decision summary"
)

# All checks passed. Back up, then write.
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
shutil.copy2(app_path, app_path.with_name(f"App_before_decision_controls_{stamp}.tsx"))
shutil.copy2(api_path, api_path.with_name(f"api_before_decision_controls_{stamp}.ts"))

app_path.write_text(app, encoding="utf-8")
api_path.write_text(api, encoding="utf-8")

print("SUCCESS: Frontend approve/reject/modify controls added.")
print(f"Backups created with timestamp: {stamp}")
