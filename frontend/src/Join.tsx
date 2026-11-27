import { useState } from "react";
import { api } from "./api";
import type { KeyStatus, Language, Role } from "./types";

export interface Session {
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

export function Join({
  languages,
  keys,
  onJoin,
  onSample,
}: {
  languages: Language[];
  keys: KeyStatus | null;
  onJoin: (s: Session) => void;
  onSample: () => void;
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
      onJoin({ token: t.token, url: t.url, room: t.room, name: name.trim(), role, lang });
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
        <h1>
          Kahiye <span className="deva">कहिए</span>
        </h1>
        <p className="tagline">Har awaaz, doctor tak. Every voice reaches the doctor.</p>
        <p className="lede">
          An AI that joins the consultation as one more participant. Everyone speaks their own language;
          Kahiye makes sure nothing is lost and nothing important goes unasked.
        </p>
        <button className="btn sample-btn" onClick={onSample}>
          ▶ Load sample consultation
        </button>
        <p className="hint">A scripted Bhojpuri · Hindi · English call. Works without any setup.</p>
      </section>

      <form className="panel join-form" onSubmit={join}>
        <h2>Join a live consultation</h2>
        <label>
          Your name
          <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={60} placeholder="e.g. Dr Rao" />
        </label>
        <label>
          You are the
          <select value={role} onChange={(e) => setRole(e.target.value as Role)}>
            {ROLES.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Your language
          <select value={lang} onChange={(e) => setLang(e.target.value)}>
            <option value="auto">Auto-detect</option>
            {languages.map((l) => (
              <option key={l.code} value={l.code}>
                {l.native} · {l.name}
                {l.status === "experimental" ? " (experimental)" : ""}
              </option>
            ))}
          </select>
        </label>
        <label>
          Room code <span className="optional">(leave empty to start a new one)</span>
          <input value={room} onChange={(e) => setRoom(e.target.value.toUpperCase())} maxLength={12} placeholder="e.g. K7Q2MD" />
        </label>
        {error && <p className="notice">{error}</p>}
        <button className="btn primary" disabled={busy || !name.trim()}>
          {busy ? "Joining…" : room ? "Join consultation" : "Start new consultation"}
        </button>
        {missing.length > 0 && (
          <p className="notice small">
            Key not set: {missing.join(", ")}. The call still connects; features that need these keys stay off.
          </p>
        )}
      </form>
    </main>
  );
}
