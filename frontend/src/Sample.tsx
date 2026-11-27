import { useEffect, useMemo, useState } from "react";
import { api, type SampleData } from "./api";
import { Feed, IntakePanel, SummaryView, langName } from "./components";
import { ROLE_LABEL, type Intake, type Language } from "./types";

const STEP_MS = 3200;

const LABELS: Record<string, string> = {
  chief_complaint: "Main complaint",
  duration: "Duration",
  current_medicines: "Current medicines",
  allergies: "Allergies",
  warning_signs: "Warning signs",
  past_conditions: "Past conditions",
};
const IMPORTANT = ["chief_complaint", "duration", "current_medicines", "allergies"];

/** Replays the scripted consultation step by step. Needs no API keys. */
export function Sample({ languages, onExit }: { languages: Language[]; onExit: () => void }) {
  const [data, setData] = useState<SampleData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [viewerLang, setViewerLang] = useState("en");

  useEffect(() => {
    api.sample().then(setData, (e: Error) => setError(e.message));
  }, []);

  const total = data?.steps.length ?? 0;
  const done = step >= total && total > 0;

  useEffect(() => {
    if (!playing || !data || done) return;
    const id = setTimeout(() => setStep((s) => s + 1), step === 0 ? 600 : STEP_MS);
    return () => clearTimeout(id);
  }, [playing, data, step, done]);

  const turns = useMemo(() => data?.steps.slice(0, step).map((s) => s.turn) ?? [], [data, step]);

  const intake: Intake = useMemo(() => {
    const items = Object.fromEntries(
      Object.keys(LABELS).map((k) => [k, { label: LABELS[k], value: null as string | null, evidence: [] as string[], filled: false, important: IMPORTANT.includes(k) }]),
    );
    for (const s of data?.steps.slice(0, step) ?? []) {
      for (const [k, v] of Object.entries(s.intake ?? {})) items[k] = { ...items[k], ...v, filled: true };
    }
    return { items, not_yet_asked: IMPORTANT.filter((k) => !items[k].filled).map((k) => LABELS[k]) };
  }, [data, step]);

  const lastIntervention = data?.steps.slice(0, step).filter((s) => s.intervention).at(-1)?.turn.id ?? null;
  const current = data?.steps[step - 1];

  if (error) return <p className="notice">Could not load the sample: {error}</p>;
  if (!data) return <p className="empty">Loading sample…</p>;

  return (
    <main className="call">
      <header className="call-bar">
        <div>
          <strong>{data.title}</strong>
          <span className="sub"> · step {Math.min(step, total)} of {total}</span>
        </div>
        <div className="row">
          <label className="inline">
            Read as
            <select value={viewerLang} onChange={(e) => setViewerLang(e.target.value)}>
              {["en", "hi", "bho"].map((c) => (
                <option key={c} value={c}>
                  {langName(languages, c)}
                </option>
              ))}
            </select>
          </label>
          {!done && (
            <button className="btn small" onClick={() => setPlaying((p) => !p)}>
              {playing ? "Pause" : "Play"}
            </button>
          )}
          <button className="btn ghost small" onClick={() => { setStep(0); setPlaying(true); }}>
            Restart
          </button>
          <button className="btn ghost small" onClick={onExit}>
            Back
          </button>
        </div>
      </header>

      <p className="hint">{data.note}</p>

      <div className="tiles">
        {[...data.participants, { id: "kahiye", name: "Kahiye", role: "kahiye" as const, lang: "" }].map((p) => (
          <div key={p.id} className={`tile ${current?.turn.speaker_id === p.id ? "speaking" : ""} ${p.id === "kahiye" ? "agent" : ""}`}>
            <div className="avatar">{p.id === "kahiye" ? "क" : p.name.slice(0, 1)}</div>
            <div>
              <div className="tile-name">{p.name}</div>
              <div className="tile-meta">
                {ROLE_LABEL[p.role]}
                {p.lang ? ` · ${langName(languages, p.lang)}` : " · speaks your language"}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="call-grid">
        <section className="panel">
          <h2>
            Conversation <span className="sub">in {langName(languages, viewerLang)}</span>
          </h2>
          <Feed turns={turns} viewerLang={viewerLang} languages={languages} highlight={lastIntervention} />
        </section>
        <aside>
          <IntakePanel intake={intake} />
        </aside>
      </div>

      {done && <SummaryView summary={data.summary} languages={languages} />}
    </main>
  );
}
