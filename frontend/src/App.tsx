import { useEffect, useState } from "react";
import { api } from "./api";
import { Call } from "./Call";
import { Join, type Session } from "./Join";
import { Sample } from "./Sample";
import type { KeyStatus, Language } from "./types";

type View = { name: "join" } | { name: "sample" } | { name: "call"; session: Session };

export default function App() {
  const [view, setView] = useState<View>({ name: "join" });
  const [languages, setLanguages] = useState<Language[]>([]);
  const [keys, setKeys] = useState<KeyStatus | null>(null);
  const [apiDown, setApiDown] = useState(false);

  useEffect(() => {
    api.languages().then(setLanguages, () => setApiDown(true));
    api.status().then(setKeys, () => setApiDown(true));
  }, []);

  return (
    <>
      {apiDown && <p className="notice banner">Can't reach the Kahiye API. Is the backend running?</p>}
      {view.name === "join" && (
        <Join
          languages={languages}
          keys={keys}
          onJoin={(session) => setView({ name: "call", session })}
          onSample={() => setView({ name: "sample" })}
        />
      )}
      {view.name === "sample" && <Sample languages={languages} onExit={() => setView({ name: "join" })} />}
      {view.name === "call" && <Call session={view.session} languages={languages} onLeave={() => setView({ name: "join" })} />}
      <footer className="foot">
        Kahiye never diagnoses or prescribes. It listens, asks, translates and summarises; the doctor decides.
      </footer>
    </>
  );
}
