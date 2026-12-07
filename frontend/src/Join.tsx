import { useState } from "react";
import { api } from "./api";
import { PhonePanel } from "./Phone";
import type { KeyStatus, Language, Role } from "./types";

export interface Session {
  identity: string;
  token: string;
  url: string;
  room: string;
  name: string;
  role: Role;
  lang: string;
}

const ROLES: { value: Role; label: string }[] = [
  { value: "doctor", label: "Doctor" },
  { value: "health_worker", label: "Health worker" },
  { value: "patient", label: "Patient" },
  { value: "family", label: "Family member" },
];

export function Join({ languages, keys, onJoin, onSample, onPhone }: {
  languages: Language[];
  keys: KeyStatus | null;
  onJoin: (s: Session) => void;
  onSample: () => void;
  onPhone: (callId: string) => void;
}) {
  const [name, setName] = useState("");
  const [role, setRole] = useState<Role>("doctor");
  const [lang, setLang] = useState("auto");
  const [room, setRoom] = useState(() => new URLSearchParams(location.search).get("room") ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function join(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const t = await api.token({ room, name: name.trim(), role, lang });
      onJoin({ identity: t.identity, token: t.token, url: t.url, room: t.room, name: name.trim(), role, lang });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const missing = keys ? Object.entries(keys).filter(([, ok]) => !ok).map(([k]) => k) : [];

  return (
    <main className="join">
      <section className="hero">
        <p className="eyebrow"><span className="eyebrow-dot" /> Har awaaz, doctor tak · Every voice reaches the doctor</p>
        <h1>Speak your language.<br /><span>Feel understood.</span></h1>
        <p className="lede">A little help for the conversations that matter. Kahiye brings translated captions and thoughtful reminders to your doctor's call.</p>
        <div className="hero-action">
          <button className="btn sample-btn" onClick={onSample}><span className="play-icon" aria-hidden="true">▶</span> Load sample consultation <span aria-hidden="true">↗</span></button>
          <span className="action-note">No microphone or setup needed</span>
        </div>
        <div className="conversation-preview">
          <div className="preview-heading"><span>Different languages. One conversation.</span><span className="preview-label">Illustrative example</span></div>
          <div className="preview-turn">
            <span className="preview-avatar" aria-hidden="true">P</span>
            <div><span className="preview-speaker">Patient <span>speaks Hindi</span></span><p lang="hi">मेरे घुटने में तीन दिन से दर्द है।</p></div>
          </div>
          <div className="preview-translation"><span className="translation-symbol" aria-hidden="true">↳</span><div><span className="preview-speaker">The doctor reads in English</span><p>“My knee has hurt for three days.”</p></div></div>
          <div className="preview-bottom"><span className="check-icon" aria-hidden="true">✓</span> Original words preserved. Important details kept.</div>
        </div>
      </section>

      <form className="panel join-form" onSubmit={join}>
        <div className="form-heading"><span className="eyebrow">Your consultation</span><span className="form-symbol" aria-hidden="true">✳</span></div>
        <h2>Let's get you connected.</h2>
        <p className="form-intro">Choose how you'd like to join. We'll meet you in your language.</p>
        <label>Your name
          <input autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={60} placeholder="e.g. Dr Rao" />
        </label>
        <div className="form-pair">
          <label>Your role
            <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
              {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
            </select>
          </label>
          <label>Your language
            <select value={lang} onChange={(e) => setLang(e.target.value)}>
              <option value="auto">Auto-detect</option>
              {languages.map((l) => (
                <option key={l.code} value={l.code} disabled={l.code === "bho" && !keys?.bhashini}>
                  {l.native} · {l.name}{l.status === "experimental" ? " (experimental)" : ""}
                </option>
              ))}
            </select>
          </label>
        </div>
        {!keys?.bhashini && <p className="language-note">Bhojpuri is available in the sample. Live support needs Bhashini access.</p>}
        <label>Room code <span className="optional">optional</span>
          <input value={room} onChange={(e) => setRoom(e.target.value.toUpperCase())} maxLength={12} placeholder="e.g. K7Q2MD" autoCapitalize="characters" />
          <span className="field-hint">Have an invitation? Enter its code. Otherwise, start a new room.</span>
        </label>
        {error && <p className="notice" role="alert">{error}</p>}
        <button className="btn primary" disabled={busy || !name.trim()}>
          {busy ? "Joining…" : room ? "Join consultation" : "Start new consultation"} <span aria-hidden="true">→</span>
        </button>
        {missing.length > 0 && (
          <details className="setup-note">
            <summary>Some voice features need setup</summary>
            <p>Key not set: {missing.join(", ")}. You can explore the sample while these features are unavailable.</p>
          </details>
        )}
        <div className="form-bottom"><span aria-hidden="true">◎</span> A shared space for patients, doctors and family.</div>
      </form>

      <PhonePanel onWatch={onPhone} />

      <section className="benefit-strip" aria-label="How Kahiye helps">
        <div><span className="benefit-number">01</span><div><h2>Speak naturally</h2><p>Your language. Your own words.</p></div></div>
        <div><span className="benefit-number">02</span><div><h2>Follow every detail</h2><p>Translated captions, with originals.</p></div></div>
        <div><span className="benefit-number">03</span><div><h2>Leave with clarity</h2><p>A summary to take with you.</p></div></div>
      </section>
    </main>
  );
}

