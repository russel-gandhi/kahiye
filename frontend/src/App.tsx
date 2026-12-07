import { useEffect, useState } from "react";
import { api } from "./api";
import { Call } from "./Call";
import { Join, type Session } from "./Join";
import { PhoneCall } from "./Phone";
import { Sample } from "./Sample";
import type { KeyStatus, Language } from "./types";

type View = { name: "join" } | { name: "sample" } | { name: "call"; session: Session } | { name: "phone"; id: string };

const linkedCall = new URLSearchParams(location.search).get("call");

export default function App() {
  const [view, setView] = useState<View>(linkedCall ? { name: "phone", id: linkedCall } : { name: "join" });
  const [languages, setLanguages] = useState<Language[]>([]);
  const [keys, setKeys] = useState<KeyStatus | null>(null);
  const [apiDown, setApiDown] = useState(false);

  useEffect(() => {
    api.languages().then(setLanguages, () => setApiDown(true));
    api.status().then(setKeys, () => setApiDown(true));
  }, []);

  return (
    <>
      <header className="site-header">
        <a className="brand" href="/" aria-label="Kahiye home">
          <span className="brand-mark" aria-hidden="true"><i /><i /><i /><i /><i /></span>
          <span>Kahiye <span className="brand-native">कहिए</span></span>
        </a>
        <span className="header-note">Every voice, closer to care.</span>
        {view.name === "join" && <button className="btn ghost small" onClick={() => setView({ name: "sample" })}>Explore the sample <span aria-hidden="true">↗</span></button>}
        {view.name === "sample" && <span className="mode-label">Sample consultation</span>}
        {view.name === "call" && <span className="mode-label">Consultation room</span>}
        {view.name === "phone" && <span className="mode-label">Phone consultation</span>}
      </header>
      {apiDown && <p className="notice banner">Can't reach the Kahiye API. Is the backend running?</p>}
      {view.name === "join" && (
        <Join
          languages={languages}
          keys={keys}
          onJoin={(session) => setView({ name: "call", session })}
          onSample={() => setView({ name: "sample" })}
          onPhone={(id) => {
            history.replaceState(null, "", `?call=${encodeURIComponent(id)}`);
            setView({ name: "phone", id });
          }}
        />
      )}
      {view.name === "sample" && <Sample languages={languages} onExit={() => setView({ name: "join" })} />}
      {view.name === "call" && <Call session={view.session} languages={languages} onLeave={() => setView({ name: "join" })} />}
      {view.name === "phone" && (
        <PhoneCall
          id={view.id}
          languages={languages}
          onLeave={() => {
            history.replaceState(null, "", location.pathname);
            setView({ name: "join" });
          }}
        />
      )}
      <footer className="foot">
        <span>Har awaaz, doctor tak.</span>
        <span>Kahiye helps the conversation. Your doctor decides your care.</span>
      </footer>
    </>
  );
}
