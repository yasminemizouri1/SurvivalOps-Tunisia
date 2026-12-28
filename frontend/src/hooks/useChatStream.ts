import { fetchEventSource } from "@microsoft/fetch-event-source";
import { useCallback, useEffect, useRef, useState } from "react";
import type { ChatMessage, RagMode, StreamEvent } from "../types";

/** Les tokens sont accumulés puis affichés au plus 20 fois par seconde. */
const FLUSH_MS = 50;

function newMessage(role: ChatMessage["role"], content: string): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role,
    content,
    status: role === "user" ? "done" : "streaming",
    step: null,
    error: null,
    citations: [],
    tool: null,
    path: [],
    metrics: { ttftMs: null, totalMs: null, retrievalMs: null },
  };
}

export function useChatStream() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);
  const sessionRef = useRef<string | null>(null);

  const stop = useCallback(() => controllerRef.current?.abort(), []);

  // Coupe la connexion si le composant disparaît.
  useEffect(() => stop, [stop]);

  const send = useCallback(async (prompt: string, mode: RagMode) => {
    if (controllerRef.current) return;
    const controller = new AbortController();
    controllerRef.current = controller;
    setIsStreaming(true);

    const answer = newMessage("assistant", "");
    setMessages((previous) => [...previous, newMessage("user", prompt), answer]);

    const update = (change: (message: ChatMessage) => ChatMessage) =>
      setMessages((previous) => previous.map((m) => (m.id === answer.id ? change(m) : m)));

    const started = performance.now();
    const elapsed = () => Math.round(performance.now() - started);
    let buffer = "";
    let timer: number | undefined;
    let firstToken = true;
    let finished = false;

    const flush = () => {
      window.clearTimeout(timer);
      timer = undefined;
      if (!buffer) return;
      const chunk = buffer;
      buffer = "";
      update((m) => ({ ...m, content: m.content + chunk }));
    };

    const handle = (event: StreamEvent) => {
      switch (event.type) {
        case "status":
          if (event.session_id) sessionRef.current = event.session_id;
          update((m) => ({ ...m, step: event.message }));
          break;
        case "sources":
          update((m) => ({ ...m, citations: event.citations }));
          break;
        case "tool":
          update((m) => ({ ...m, tool: event.tool, path: event.path }));
          break;
        case "token":
          if (firstToken) {
            firstToken = false;
            const ttftMs = elapsed();
            update((m) => ({ ...m, step: null, metrics: { ...m.metrics, ttftMs } }));
          }
          buffer += event.content;
          timer ??= window.setTimeout(flush, FLUSH_MS);
          break;
        case "done":
          finished = true;
          flush();
          update((m) => ({
            ...m,
            status: "done",
            step: null,
            metrics: {
              ...m.metrics,
              totalMs: event.total_latency_ms,
              retrievalMs: event.retrieval_ms ?? null,
            },
          }));
          break;
        case "error":
          throw new Error(event.message);
      }
    };

    try {
      await fetchEventSource("/api/v1/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, mode, session_id: sessionRef.current }),
        signal: controller.signal,
        // Sans cela, masquer l'onglet relancerait la requête (et consommerait le quota LLM).
        openWhenHidden: true,
        async onopen(response) {
          if (!response.ok) throw new Error(`Le serveur a répondu ${response.status}.`);
        },
        onmessage(message) {
          if (message.data) handle(JSON.parse(message.data) as StreamEvent);
        },
        onclose() {
          if (!finished) throw new Error("Connexion fermée avant la fin de la réponse.");
        },
        onerror(error) {
          throw error; // pas de nouvelle tentative automatique
        },
      });
      // fetchEventSource se résout aussi quand le signal est annulé.
      if (controller.signal.aborted && !finished) {
        flush();
        update((m) => ({
          ...m,
          status: "stopped",
          step: null,
          metrics: { ...m.metrics, totalMs: elapsed() },
        }));
      }
    } catch (error) {
      flush();
      const text =
        error instanceof TypeError
          ? "Serveur injoignable. Vérifiez que l'API est lancée."
          : error instanceof Error
            ? error.message
            : "Erreur inconnue.";
      update((m) => ({ ...m, status: "error", step: null, error: text }));
    } finally {
      controller.abort();
      controllerRef.current = null;
      setIsStreaming(false);
    }
  }, []);

  return { messages, isStreaming, send, stop };
}
