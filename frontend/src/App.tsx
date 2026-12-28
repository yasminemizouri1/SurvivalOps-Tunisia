import { useCallback, useEffect, useRef, useState } from "react";
import { AnalyticsBar } from "./components/AnalyticsBar";
import { ChatInput } from "./components/ChatInput";
import { MessageBubble } from "./components/MessageBubble";
import { SourceDrawer, type SelectedCitation } from "./components/SourceDrawer";
import { useChatStream } from "./hooks/useChatStream";
import type { Citation } from "./types";

export function App() {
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
        <h1>SurvivalOps Tunisia</h1>
        <p>Assistant de gestion de crise, réponses sourcées à partir de guides officiels</p>
      </header>
      <AnalyticsBar message={messages.findLast((m) => m.role === "assistant")} />
      <main ref={listRef} className="messages">
        {messages.length === 0 && (
          <p className="empty">Exemple : « Comment rendre l'eau potable en urgence ? »</p>
        )}
        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} onCite={openSource} />
        ))}
      </main>
      <ChatInput isStreaming={isStreaming} onSend={send} onStop={stop} />
      <SourceDrawer selected={selected} onClose={closeSource} />
    </div>
  );
}
