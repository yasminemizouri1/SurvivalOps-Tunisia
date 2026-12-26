import { useState, type FormEvent } from "react";
import type { RagMode } from "../types";

interface Props {
  isStreaming: boolean;
  onSend: (prompt: string, mode: RagMode) => void;
  onStop: () => void;
}

const DEFAULT_MODE: RagMode = import.meta.env.VITE_DEFAULT_MODE === "hybrid" ? "hybrid" : "rerank";

export function ChatInput({ isStreaming, onSend, onStop }: Props) {
  const [prompt, setPrompt] = useState("");
  const [mode, setMode] = useState<RagMode>(DEFAULT_MODE);
  const valid = prompt.trim().length >= 3;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!valid || isStreaming) return;
    onSend(prompt.trim(), mode);
    setPrompt("");
  };

  return (
    <form className="input" onSubmit={submit}>
      <input
        value={prompt}
        onChange={(event) => setPrompt(event.target.value)}
        placeholder="Posez votre question (3 à 1000 caractères)"
        aria-label="Question"
        maxLength={1000}
      />
      <select value={mode} onChange={(event) => setMode(event.target.value as RagMode)} aria-label="Mode de recherche">
        <option value="rerank">Hybride + reranker</option>
        <option value="hybrid">Hybride (rapide)</option>
      </select>
      {isStreaming ? (
        <button key="stop" type="button" className="stop" onClick={onStop}>
          Stop
        </button>
      ) : (
        <button key="send" type="submit" disabled={!valid}>
          Envoyer
        </button>
      )}
    </form>
  );
}
