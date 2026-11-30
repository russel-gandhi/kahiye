import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { ROLE_LABEL, type Intake, type KeyStatus, type Language, type Summary, type Turn } from "./types";

const clock = (s: number) => {
  const n = Math.max(0, Math.floor(s));
  return `${String(Math.floor(n / 60)).padStart(2, "0")}:${String(n % 60).padStart(2, "0")}`;
};

export function langName(languages: Language[], code: string) {
  return languages.find((l) => l.code === code)?.name ?? code;
}

/** The conversation, each line shown in the viewer's language with the original one tap away. */
export function Feed({
  turns,
  viewerLang,
  languages,
  highlight,
}: {
  turns: Turn[];
  viewerLang: string;
  languages: Language[];
  highlight?: string | null;
}) {
  const end = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState<Set<string>>(new Set());
  useEffect(() => {
    // Block body on purpose: scrollIntoView can return a Promise, which React would treat as cleanup.
    void end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [turns.length]);

  if (!turns.length) return <p className="empty">The conversation will appear here, in your language.</p>;

  return (
    <div className="feed">
      {turns.map((t) => {
        const mine = t.lang === viewerLang ? t.original : t.translations[viewerLang];
        const shown = mine ?? t.translations.en ?? t.original;
        const translated = t.lang !== viewerLang;
        const isOpen = open.has(t.id);
        return (
          <article
            key={t.id}
            id={`turn-${t.id}`}
            className={`turn role-${t.role} ${highlight === t.id ? "flash" : ""}`}
          >
            <header>
              <span className="who">{t.role === "kahiye" ? "Kahiye" : t.speaker_name}</span>
              <span className="meta">
                {ROLE_LABEL[t.role]} · {clock(t.t)} · {t.id}
              </span>
            </header>
            <p className="text">{shown}</p>
            {translated && !mine && (
              <p className="notice small">Translation to {langName(languages, viewerLang)} is unavailable. Showing {t.translations.en ? "English" : "the original"}.</p>
            )}
            {translated && (
              <button
                className="original-toggle"
                onClick={() =>
                  setOpen((s) => {
                    const n = new Set(s);
                    if (n.has(t.id)) n.delete(t.id);
                    else n.add(t.id);
                    return n;
                  })
                }
              >
                {isOpen ? "Hide original" : `Original (${langName(languages, t.lang)})`}
              </button>
            )}
            {translated && isOpen && <p className="original">{t.original}</p>}
          </article>
        );
      })}
      <div ref={end} />
    </div>
  );
}

export function jumpTo(id: string) {
  const el = document.getElementById(`turn-${id}`);
  el?.scrollIntoView({ behavior: "smooth", block: "center" });
  el?.classList.add("flash");
  setTimeout(() => el?.classList.remove("flash"), 1400);
}

/** The live intake checklist. Every value links back to the turn it came from. */
export function IntakePanel({ intake }: { intake: Intake | null }) {
  if (!intake) return null;
  return (
    <section className="panel intake">
      <h2>Intake checklist</h2>
      <ul>
        {Object.entries(intake.items).map(([key, item]) => (
          <li key={key} className={item.filled ? "filled" : "open"}>
            <span className="label">
              {item.label}
              {item.important && !item.filled && <span className="dot" aria-label="important" />}
            </span>
            {item.filled ? (
              <span className="value">
                {item.value}{" "}
                {item.evidence.map((e) => (
                  <button key={e} className="cite" onClick={() => jumpTo(e)}>
                    {e}
                  </button>
                ))}
              </span>
            ) : (
              <span className="value pending">Not yet</span>
            )}
          </li>
        ))}
      </ul>
      {intake.not_yet_asked.length > 0 && (
        <p className="not-asked">
          <strong>Not asked yet:</strong> {intake.not_yet_asked.join(", ")}
        </p>
      )}
    </section>
  );
}

export function SummaryView({ summary, languages }: { summary: Summary; languages: Language[] }) {
  const [audio, setAudio] = useState<string | null>(null);
  const [audioError, setAudioError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const note = summary.family_note;
  const [keys, setKeys] = useState<KeyStatus | null>(null);

  useEffect(() => () => { if (audio) URL.revokeObjectURL(audio); }, [audio]);
  useEffect(() => {
    api.status().then(setKeys, () => setKeys(null));
  }, []);

  // Say up front when the voice can't play, instead of an error after the click.
  const voiceProvider = note?.lang === "bho" ? "bhashini" : "sarvam";
  const voiceMissing = keys !== null && !keys[voiceProvider];
  const voiceReason =
    voiceProvider === "bhashini" ? "Bhojpuri voice needs Bhashini access" : "Voice needs a Sarvam key";

  async function play() {
    if (!note) return;
    setLoading(true);
    setAudioError(null);
    try {
      setAudio(await api.speak(note.text, note.lang));
    } catch (e) {
      setAudioError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="summary">
      {summary.error && <p className="notice">{summary.error}</p>}
      <div className="panel">
        <h2>For the doctor</h2>
        <ol>
          {summary.doctor_summary.map((p, i) => (
            <li key={i}>
              {p.point}{" "}
              {p.evidence.map((e) => (
                <button key={e} className="cite" onClick={() => jumpTo(e)}>
                  {e}
                </button>
              ))}
            </li>
          ))}
        </ol>
      </div>
      {note && (
        <div className="panel family">
          <h2>For the family · {langName(languages, note.lang)}</h2>
          <p className="family-text">{note.text}</p>
          {note.lang !== "en" && <p className="family-en">{note.english}</p>}
          <div className="row">
            <button className="btn" onClick={play} disabled={loading || voiceMissing} title={voiceMissing ? voiceReason : undefined}>
              {loading ? "Preparing audio…" : voiceMissing ? voiceReason : "▶ Play voice note"}
            </button>
            <button className="btn ghost" onClick={() => navigator.clipboard.writeText(note.text)}>
              Copy
            </button>
          </div>
          {audioError && <p className="notice small">{audioError}</p>}
          {audio && <audio src={audio} autoPlay controls />}
        </div>
      )}
    </section>
  );
}
