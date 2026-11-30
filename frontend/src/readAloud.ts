import { useRoomContext } from "@livekit/components-react";
import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { Participant, Turn } from "./types";

/**
 * Reads other people's lines aloud, in this viewer's language, on this device only.
 * Meant for patients who may not read: everyone else still gets captions.
 *
 * - Only new lines (not the history shown when joining late).
 * - Only lines spoken in another language that already have a translation into ours.
 * - One at a time, in order.
 * - The microphone is muted while reading, so the speaker output isn't picked up and
 *   transcribed as if this person had said it.
 */
export function useReadAloud(turns: Turn[], me: Participant | undefined, enabled: boolean) {
  const room = useRoomContext();
  const seen = useRef<Set<string> | null>(null);
  const queue = useRef<Promise<void>>(Promise.resolve());
  const [note, setNote] = useState<string | null>(null);
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
    if (!me) return;
    if (seen.current === null) {
      // First render with a known viewer: everything already on screen counts as read.
      seen.current = new Set(turns.map((t) => t.id));
      return;
    }
    for (const t of turns) {
      if (seen.current.has(t.id)) continue;
      seen.current.add(t.id);
      if (!enabled || t.speaker_id === me.id || t.lang === me.lang) continue;
      const text = t.translations[me.lang];
      if (!text) continue;
      queue.current = queue.current.then(() => play(text, me.lang));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [turns, me?.id, me?.lang, enabled]);

  async function play(text: string, lang: string) {
    let url: string;
    try {
      url = await api.speak(text, lang);
    } catch (e) {
      setNote(`Read aloud unavailable: ${(e as Error).message}`);
      return;
    }
    const lp = room.localParticipant;
    const micWasOn = lp.isMicrophoneEnabled;
    try {
      setSpeaking(true);
      if (micWasOn) await lp.setMicrophoneEnabled(false);
      const audio = new Audio(url);
      await new Promise<void>((resolve) => {
        audio.onended = () => resolve();
        audio.onerror = () => resolve();
        audio.play().catch(() => {
          setNote("Tap “Enable audio” to hear translations read aloud.");
          resolve();
        });
      });
    } finally {
      URL.revokeObjectURL(url);
      if (micWasOn) await lp.setMicrophoneEnabled(true);
      setSpeaking(false);
    }
  }

  return { note, speaking };
}
