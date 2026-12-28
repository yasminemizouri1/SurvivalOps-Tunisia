import { useCallback, useEffect, useRef, useState } from "react";
import { AnalyticsBar } from "./components/AnalyticsBar";
import { ChatInput } from "./components/ChatInput";
import { MapView } from "./components/MapView";
import { MessageBubble } from "./components/MessageBubble";
import { ResourcesPanel } from "./components/ResourcesPanel";
import { SourceDrawer, type SelectedCitation } from "./components/SourceDrawer";
import { useChatStream } from "./hooks/useChatStream";
import { useMapData } from "./hooks/useMapData";
import type { Citation, Position } from "./types";

const TABS = { chat: "Assistant", map: "Carte", resources: "Ressources" } as const;
type Tab = keyof typeof TABS;

const EMERGENCY = [
  ["Protection civile", "198"],
  ["SAMU", "190"],
  ["Police", "197"],
  ["Garde nationale", "193"],
] as const;

export function App() {
  const [tab, setTab] = useState<Tab>("chat");
  const [path, setPath] = useState<string[]>([]);
  const [position, setPosition] = useState<Position | null>(null);
  const { data, error, reload } = useMapData(tab !== "chat");
  const showRoute = useCallback((steps: string[]) => {
    setPath(steps);
    setTab("map");
  }, []);
  const { messages, isStreaming, send, stop } = useChatStream();
  const [selected, setSelected] = useState<SelectedCitation | null>(null);
  const listRef = useRef<HTMLElement>(null);

  const openSource = useCallback((citation: Citation, index: number) => setSelected({ citation, index }), []);
  const closeSource = useCallback(() => setSelected(null), []);

  // Une nouvelle question ramène toujours en bas.
  useEffect(() => {
    const list = listRef.current;
    if (list) list.scrollTop = list.scrollHeight;
  }, [messages.length]);

  // Suit la réponse, sauf si l'utilisateur est remonté dans l'historique.
  useEffect(() => {
    const list = listRef.current;
    if (list && list.scrollHeight - list.scrollTop - list.clientHeight < 200) {
      list.scrollTop = list.scrollHeight;
    }
  }, [messages]);

  return (
    <div className="app">
      <header className="title">
        <div>
          <h1>SurvivalOps Tunisia</h1>
          <p>Assistant de gestion de crise, réponses sourcées à partir de guides officiels</p>
        </div>
        <ul className="emergency" aria-label="Numéros d'urgence en Tunisie">
          {EMERGENCY.map(([name, number]) => (
            <li key={number}>
              <a href={`tel:${number}`}>
                <span>{name}</span>
                <strong>{number}</strong>
              </a>
            </li>
          ))}
        </ul>
      </header>
      <nav className="tabs" aria-label="Vues">
        {(Object.keys(TABS) as Tab[]).map((key) => (
          <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}>
            {TABS[key]}
          </button>
        ))}
      </nav>
      {/* le chat reste monté pour garder la conversation et le flux en cours */}
      <div className="chat" hidden={tab !== "chat"}>
        <AnalyticsBar message={messages.findLast((m) => m.role === "assistant")} />
        <main ref={listRef} className="messages">
          {messages.length === 0 && (
            <p className="empty">
              Exemples : « Comment rendre l'eau potable ? », « Eau pour 150 survivants pendant 30
              jours », « Chemin de l'abri Alpha à l'hôpital B »
            </p>
          )}
          {messages.map((message) => (
            <MessageBubble
              key={message.id}
              message={message}
              onCite={openSource}
              onShowRoute={showRoute}
            />
          ))}
        </main>
        <ChatInput isStreaming={isStreaming} onSend={send} onStop={stop} />
      </div>
      {tab !== "chat" && (
        <>
          {data && <p className="fiction">{data.notice}</p>}
          {error && <p className="note error">{error}</p>}
          {!data && !error && <p className="note">Chargement...</p>}
          {data && tab === "map" && (
            <MapView data={data} path={path} position={position} onPosition={setPosition} />
          )}
          {data && tab === "resources" && <ResourcesPanel data={data} onChange={reload} />}
        </>
      )}
      <SourceDrawer selected={selected} onClose={closeSource} />
    </div>
  );
}
