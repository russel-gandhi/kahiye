import { useEffect, useReducer, useState } from "react";
import { api, wsUrl } from "./api";
import { Feed, IntakePanel, SummaryView, langName } from "./components";
import { initial, median, reduce, type Event } from "./consultState";
import { ROLE_LABEL, type Language, type PhonePerson, type PhoneStatus } from "./types";

const ROLES: { value: PhonePerson["role"]; label: string }[] = [
  { value: "doctor", label: "Doctor" },
  { value: "health_worker", label: "Health worker" },
  { value: "patient", label: "Patient" },
  { value: "family", label: "Family member" },
];

const blank = (role: PhonePerson["role"], lang: string): PhonePerson => ({ name: "", role, lang, phone: "" });

/** On the home page: Kahiye on the phone, for keypad phones and no internet. */
export function PhonePanel({ onWatch }: { onWatch: (id: string) => void }) {
  const [status, setStatus] = useState<PhoneStatus | null>(null);
  const [mine, setMine] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [people, setPeople] = useState<PhonePerson[]>([blank("doctor", "en"), blank("patient", "hi")]);
  const [admin, setAdmin] = useState("");

  useEffect(() => {
    api.phoneStatus().then(setStatus, () => setStatus(null));
  }, []);

  async function run(fn: () => Promise<{ id: string }>) {
    setBusy(true);
    setError(null);
    try {
      onWatch((await fn()).id);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const update = (i: number, patch: Partial<PhonePerson>) =>
    setPeople((ps) => ps.map((p, j) => (j === i ? { ...p, ...patch } : p)));

  if (!status) return null;

  return (
    <section className="panel phone-panel" aria-labelledby="phone-heading">
      <div className="phone-intro">
        <p className="eyebrow"><span className="eyebrow-dot" /> On the phone · no app, no internet</p>
        <h2 id="phone-heading">Kahiye calls everyone in.</h2>
        <p className="form-intro">
          Patient, health worker, doctor and family each join from their own phone, even a keypad phone. Each
          person hears the others in their own language, and Kahiye speaks up when something important is missed.
        </p>
      </div>

      {!status.configured ? (
        <p className="notice small">Phone calls aren't set up on this server yet (Twilio keys not set).</p>
      ) : (
        <div className="phone-options">
          <div className="phone-option">
            <h3>Try it as the doctor</h3>
            <p className="field-hint">
              The patient, Sunita, is <strong>simulated by AI</strong> and speaks Hindi. Calls end after 5 minutes.
            </p>
            {status.number && (
              <p className="dial">
                Call <a href={`tel:${status.number}`}>{status.number}</a>
              </p>
            )}
            <form
              className="call-me"
              onSubmit={(e) => {
                e.preventDefault();
                void run(() => api.demoCall(mine.trim()));
              }}
            >
              <label>
                or have Kahiye call you
                <input value={mine} onChange={(e) => setMine(e.target.value)} placeholder="+14155550123" inputMode="tel" />
              </label>
              <button className="btn small" disabled={busy || mine.trim().length < 8}>
                Call me
              </button>
            </form>
          </div>

          <details className="phone-option">
            <summary>
              <h3>Start a real phone consultation</h3>
            </summary>
            <p className="field-hint">Kahiye phones each person. Numbers in international format (+91…).</p>
            {people.map((p, i) => (
              <div className="person-row" key={i}>
                <input aria-label="Name" placeholder="Name" value={p.name} onChange={(e) => update(i, { name: e.target.value })} />
                <select aria-label="Role" value={p.role} onChange={(e) => update(i, { role: e.target.value as PhonePerson["role"] })}>
                  {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
                </select>
                <select aria-label="Language" value={p.lang} onChange={(e) => update(i, { lang: e.target.value })}>
                  {status.languages.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.native}{l.phone_as !== l.code ? " (as Hindi on the phone)" : ""}
                    </option>
                  ))}
                </select>
                <input aria-label="Phone" placeholder="+91…" inputMode="tel" value={p.phone} onChange={(e) => update(i, { phone: e.target.value })} />
                {people.length > 2 && (
                  <button type="button" className="btn ghost small" aria-label="Remove" onClick={() => setPeople((ps) => ps.filter((_, j) => j !== i))}>✕</button>
                )}
              </div>
            ))}
            <div className="row">
              {people.length < 6 && (
                <button type="button" className="btn ghost small" onClick={() => setPeople((ps) => [...ps, blank("family", "hi")])}>
                  + Add person
                </button>
              )}
              <input className="admin" type="password" aria-label="Access code" placeholder="Access code" value={admin} onChange={(e) => setAdmin(e.target.value)} />
              <button
                className="btn small"
                disabled={busy || !admin || people.some((p) => !p.name.trim() || p.phone.trim().length < 8)}
                onClick={() => void run(() => api.startPhoneCall(people.map((p) => ({ ...p, name: p.name.trim(), phone: p.phone.trim() })), admin))}
              >
                Call everyone
              </button>
            </div>
          </details>
        </div>
      )}
      {error && <p className="notice" role="alert">{error}</p>}
    </section>
  );
}

/** Live view of a phone consultation: what was said (in the viewer's language), the checklist, latency. */
export function PhoneCall({ id, languages, onLeave }: { id: string; languages: Language[]; onLeave: () => void }) {
  const [state, dispatch] = useReducer(reduce, initial);
  const [viewerLang, setViewerLang] = useState("en");
  const [conn, setConn] = useState<"connecting" | "live" | "closed">("connecting");

  useEffect(() => {
    const ws = new WebSocket(wsUrl(`/api/phone/consults/${encodeURIComponent(id)}/events`));
    ws.onopen = () => setConn("live");
    ws.onclose = () => setConn("closed");
    ws.onmessage = (m) => {
      try {
        dispatch(JSON.parse(m.data as string) as Event);
      } catch {
        /* ignore malformed */
      }
    };
    return () => ws.close();
  }, [id]);

  const callers = state.people.filter((p) => p.id !== "npc-patient");
  const simulated = state.people.some((p) => p.id === "npc-patient");
  const ms = median(state.latencies);

  return (
    <main className="call">
      <header className="call-bar">
        <div>
          <strong>📞 Phone consultation</strong>
          {simulated && <span className="badge">Demo · simulated patient</span>}
          <span className={`conn conn-${conn === "live" ? "connected" : "disconnected"}`}>
            {conn === "live" ? (state.summary ? "call ended" : "live") : conn}
          </span>
        </div>
        <div className="row">
          <label className="inline">
            Read as
            <select value={viewerLang} onChange={(e) => setViewerLang(e.target.value)}>
              {languages.filter((l) => l.code !== "bho" && l.code !== "gu").map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
            </select>
          </label>
          <button className="btn ghost small" onClick={onLeave}>Back</button>
        </div>
      </header>

      {state.notices.map((n) => <p key={n} className="notice small">{n}</p>)}

      <div className="tiles">
        {state.people.map((p) => (
          <div key={p.id} className={`tile ${p.id === "npc-patient" ? "simulated" : ""}`}>
            <div className="avatar">{p.name.slice(0, 1).toUpperCase()}</div>
            <div>
              <div className="tile-name">{p.name}{p.id === "npc-patient" ? " (simulated)" : ""}</div>
              <div className="tile-meta">{ROLE_LABEL[p.role]} · {langName(languages, p.lang)}{p.id === "npc-patient" ? "" : " · 📞"}</div>
            </div>
          </div>
        ))}
        <div className="tile agent">
          <div className="avatar">क</div>
          <div><div className="tile-name">Kahiye</div><div className="tile-meta">interprets · keeps the checklist</div></div>
        </div>
      </div>

      <div className="stats" aria-label="Call quality">
        <div><span>{callers.length}</span>{callers.length === 1 ? "phone caller" : "phone callers"}</div>
        <div><span>{ms === null ? "–" : `${(ms / 1000).toFixed(1)} s`}</span>median relay time</div>
        <div><span>{state.turns.length}</span>lines</div>
        <div><span>{state.bargeIns}</span>barge-ins handled</div>
      </div>

      <div className="call-grid">
        <section className="panel">
          <h2>Conversation <span className="sub">in {langName(languages, viewerLang)}</span></h2>
          <Feed turns={state.turns} viewerLang={viewerLang} languages={languages} highlight={state.lastIntervention} />
        </section>
        <aside><IntakePanel intake={state.intake} /></aside>
      </div>
      {state.summarizing && <p className="notice small">Writing the summary…</p>}
      {state.summary && <SummaryView summary={state.summary} languages={languages} />}
    </main>
  );
}
