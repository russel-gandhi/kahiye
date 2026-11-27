import type { KeyStatus, Language } from "./types";

// Same origin by default (Vite dev proxy / nginx). Set VITE_API_URL when the API is hosted elsewhere.
const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "";

async function getJSON<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) throw new Error(`${path} failed: ${r.status}`);
  return r.json() as Promise<T>;
}

export const api = {
  languages: () => getJSON<{ languages: Language[] }>("/api/languages").then((r) => r.languages),
  status: () => getJSON<{ keys: KeyStatus }>("/api/status").then((r) => r.keys),
  sample: () => getJSON<SampleData>("/api/sample"),

  async token(body: { room?: string; name: string; role: string; lang: string }) {
    const r = await fetch(`${BASE}/api/token`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? "Could not join");
    return (await r.json()) as { token: string; room: string; identity: string; url: string };
  },

  /** Returns an object URL for WAV audio, or throws with the server's reason ("key not set"). */
  async speak(text: string, lang: string): Promise<string> {
    const r = await fetch(`${BASE}/api/speak`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang }),
    });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? "Audio unavailable");
    return URL.createObjectURL(await r.blob());
  },
};

import type { Intake, Participant, Summary, Turn } from "./types";

export interface SampleData {
  title: string;
  note: string;
  participants: Participant[];
  steps: { turn: Turn; intake?: Record<string, { value: string; evidence: string[] }>; intervention?: string }[];
  summary: Summary;
}

export type { Intake };
