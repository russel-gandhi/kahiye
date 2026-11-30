import {
  LiveKitRoom,
  RoomAudioRenderer,
  StartAudio,
  TrackToggle,
  useConnectionState,
  useDataChannel,
  useIsSpeaking,
  useParticipants,
} from "@livekit/components-react";
import { ConnectionState, Track, type Participant as LkParticipant } from "livekit-client";
import { useEffect, useReducer, useRef, useState } from "react";
import { Feed, IntakePanel, SummaryView, langName } from "./components";
import type { Session } from "./Join";
import { useReadAloud } from "./readAloud";
import { ROLE_LABEL, type Intake, type KeyStatus, type Language, type Participant, type Summary, type Turn } from "./types";

interface State {
  turns: Turn[];
  intake: Intake | null;
  people: Participant[];
  keys: KeyStatus | null;
  notices: string[];
  summary: Summary | null;
  summarizing: boolean;
  lastIntervention: string | null;
}

type Event =
  | { type: "turn"; turn: Turn; intervention?: string }
  | { type: "history"; turns: Turn[] }
  | { type: "intake"; intake: Intake }
  | { type: "participants"; participants: Participant[] }
  | { type: "status"; keys: KeyStatus }
  | { type: "notice"; text: string }
  | { type: "summary_pending" }
  | ({ type: "summary" } & Summary);

const initial: State = {
  turns: [],
  intake: null,
  people: [],
  keys: null,
  notices: [],
  summary: null,
  summarizing: false,
  lastIntervention: null,
};

function reduce(s: State, e: Event): State {
  switch (e.type) {
    case "turn": {
      const others = s.turns.filter((t) => t.id !== e.turn.id);
      return { ...s, turns: [...others, e.turn], lastIntervention: e.intervention ? e.turn.id : s.lastIntervention };
    }
    case "history":
      return { ...s, turns: e.turns };
    case "intake":
      return { ...s, intake: e.intake };
    case "participants":
      return { ...s, people: e.participants };
    case "status":
      return { ...s, keys: e.keys };
    case "notice":
      return s.notices.includes(e.text) ? s : { ...s, notices: [...s.notices, e.text] };
    case "summary_pending":
      return { ...s, summarizing: true };
    case "summary":
      return { ...s, summarizing: false, summary: e, intake: (e as unknown as { intake?: Intake }).intake ?? s.intake };
  }
}

export function Call({ session, languages, onLeave }: { session: Session; languages: Language[]; onLeave: () => void }) {
  return (
    <LiveKitRoom serverUrl={session.url} token={session.token} connect audio video={false} onDisconnected={onLeave}>
      <RoomAudioRenderer />
      <CallView session={session} languages={languages} onLeave={onLeave} />
    </LiveKitRoom>
  );
}

function CallView({ session, languages, onLeave }: { session: Session; languages: Language[]; onLeave: () => void }) {
  const [state, dispatch] = useReducer(reduce, initial);
  const decoder = useRef(new TextDecoder());
  const connection = useConnectionState();
  const { send } = useDataChannel("kahiye-control");
  useDataChannel("kahiye", (msg) => {
    try {
      dispatch(JSON.parse(decoder.current.decode(msg.payload)) as Event);
    } catch {
      /* ignore malformed packets */
    }
  });

  const encoder = useRef(new TextEncoder());
  const control = (payload: object) => send(encoder.current.encode(JSON.stringify(payload)), { reliable: true });

  // Ask the agent for the current state (the agent may have joined before us).
  useEffect(() => {
    if (connection !== ConnectionState.Connected) return;
    const id = setTimeout(() => control({ type: "hello" }), 600);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [connection]);

  const me = state.people.find((p) => p.id === session.identity);
  const viewerLang = me?.lang ?? (session.lang === "auto" ? "en" : session.lang);
  // Patients hear other people's lines read aloud in their language (on by default for them).
  const [readAloud, setReadAloud] = useState(session.role === "patient");
  const aloud = useReadAloud(state.turns, me, readAloud);
  const inviteLink = `${location.origin}${location.pathname}?room=${session.room}`;

  return (
    <main className="call">
      <header className="call-bar">
        <div>
          <strong>Room {session.room}</strong>
          <button className="btn ghost small" onClick={() => navigator.clipboard.writeText(inviteLink)}>
            Copy invite link
          </button>
          <span className={`conn conn-${connection}`}>{connection}</span>
        </div>
        <div className="row">
          <StartAudio label="Enable audio" className="btn ghost small" />
          <TrackToggle source={Track.Source.Microphone} className="btn small" />
          <button
            className={`btn small ${readAloud ? "" : "ghost"}`}
            onClick={() => setReadAloud((v) => !v)}
            aria-pressed={readAloud}
            title="Hear what others say, spoken in your language, on this device only"
          >
            {aloud.speaking ? "🔊 Reading…" : readAloud ? "🔊 Read aloud: on" : "🔈 Read aloud: off"}
          </button>
          <button className="btn ghost small" onClick={() => control({ type: "end_call" })} disabled={state.summarizing}>
            {state.summarizing ? "Summarising…" : "End & summarise"}
          </button>
          <button className="btn danger small" onClick={onLeave}>
            Leave
          </button>
        </div>
      </header>

      {readAloud && aloud.note && <p className="notice small">{aloud.note}</p>}
      {state.notices.map((n) => (
        <p key={n} className="notice small">
          {n}
        </p>
      ))}

      <Tiles people={state.people} languages={languages} />

      <div className="call-grid">
        <section className="panel">
          <h2>
            Conversation <span className="sub">in {langName(languages, viewerLang)}</span>
          </h2>
          <Feed turns={state.turns} viewerLang={viewerLang} languages={languages} highlight={state.lastIntervention} />
        </section>
        <aside>
          <IntakePanel intake={state.intake} />
        </aside>
      </div>

      {state.summary && <SummaryView summary={state.summary} languages={languages} />}
    </main>
  );
}

function Tiles({ people, languages }: { people: Participant[]; languages: Language[] }) {
  const lk = useParticipants();
  return (
    <div className="tiles">
      {lk.map((p) => {
        const info = people.find((x) => x.id === p.identity);
        const isAgent = p.isAgent || p.identity.startsWith("agent");
        return (
          <Tile
            key={p.identity}
            participant={p}
            label={isAgent ? "Kahiye" : (info?.name ?? p.name ?? p.identity)}
            role={isAgent ? "Kahiye" : info ? ROLE_LABEL[info.role] : "…"}
            lang={isAgent ? "speaks your language" : info ? langName(languages, info.lang) + (info.auto ? " (auto)" : "") : ""}
            agent={isAgent}
          />
        );
      })}
    </div>
  );
}

function Tile({ participant, label, role, lang, agent }: { participant: LkParticipant; label: string; role: string; lang: string; agent: boolean }) {
  const speaking = useIsSpeaking(participant);
  return (
    <div className={`tile ${speaking ? "speaking" : ""} ${agent ? "agent" : ""}`}>
      <div className="avatar">{agent ? "क" : label.slice(0, 1).toUpperCase()}</div>
      <div>
        <div className="tile-name">{label}</div>
        <div className="tile-meta">
          {role} · {lang}
        </div>
      </div>
    </div>
  );
}
