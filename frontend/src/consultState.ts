import type { Intake, KeyStatus, Participant, Summary, Turn } from "./types";

/** Live consultation state, built from the events the backend sends (web room or phone call). */
export interface State {
  turns: Turn[];
  intake: Intake | null;
  people: Participant[];
  keys: KeyStatus | null;
  notices: string[];
  summary: Summary | null;
  summarizing: boolean;
  lastIntervention: string | null;
  latencies: number[]; // phone: ms from someone finishing a line to it being sent to every other caller
  bargeIns: number; // phone: times a caller talked over the voice and it stopped
}

export type Event =
  | { type: "turn"; turn: Turn; intervention?: string }
  | { type: "history"; turns: Turn[] }
  | { type: "intake"; intake: Intake }
  | { type: "participants"; participants: Participant[] }
  | { type: "status"; keys: KeyStatus }
  | { type: "notice"; text: string }
  | { type: "summary_pending" }
  | ({ type: "summary" } & Summary)
  | { type: "metric"; turn: string; ms: number }
  | { type: "metrics"; metrics: { turn: string; ms: number }[] }
  | { type: "barge_in"; speaker_id: string };

export const initial: State = {
  turns: [],
  intake: null,
  people: [],
  keys: null,
  notices: [],
  summary: null,
  summarizing: false,
  lastIntervention: null,
  latencies: [],
  bargeIns: 0,
};

export function reduce(s: State, e: Event): State {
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
    case "metric":
      return { ...s, latencies: [...s.latencies, e.ms] };
    case "metrics":
      return { ...s, latencies: e.metrics.map((m) => m.ms) };
    case "barge_in":
      return { ...s, bargeIns: s.bargeIns + 1 };
    default:
      return s;
  }
}

export function median(xs: number[]): number | null {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
}
