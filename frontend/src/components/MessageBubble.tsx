import { memo, type ReactNode } from "react";
import type { ChatMessage, Citation } from "../types";

interface Props {
  message: ChatMessage;
  onCite: (citation: Citation, index: number) => void;
  onShowRoute: (path: string[]) => void;
}

/** Transforme les repères [1] ou [1, 2] du texte en pastilles cliquables. */
function withCitations(text: string, citations: Citation[], onCite: Props["onCite"]): ReactNode[] {
  return text.split(/(\[\d+(?:\s*,\s*\d+)*\])/g).map((part, position) => {
    if (!/^\[\d/.test(part)) return part;
    return (part.match(/\d+/g) ?? []).map((raw) => {
      const index = Number(raw);
      const citation = citations[index - 1];
      if (!citation) return `[${raw}]`;
      return (
        <button
          key={`${position}-${raw}`}
          type="button"
          className="pill"
          title={`${citation.doc_id}, page ${citation.page}`}
          onClick={() => onCite(citation, index)}
        >
          {index}
        </button>
      );
    });
  });
}

/** memo : pendant le streaming, seule la bulle en cours est redessinée. */
export const MessageBubble = memo(function MessageBubble({ message, onCite, onShowRoute }: Props) {
  if (message.role === "user") {
    return <article className="bubble user">{message.content}</article>;
  }
  return (
    <article className="bubble assistant" aria-busy={message.status === "streaming"}>
      {message.step && (
        <p className="step">
          <span className="spinner" aria-hidden="true" />
          {message.step}
        </p>
      )}
      {message.tool && (
        <p className="tool">
          {message.tool === "sql" ? "Calcul SQL, sans LLM" : "Graphe Neo4j, sans LLM"}
          {message.path.length > 1 && (
            <button type="button" onClick={() => onShowRoute(message.path)}>
              Voir sur la carte
            </button>
          )}
        </p>
      )}
      <div className="answer">
        {withCitations(message.content, message.citations, onCite)}
        {message.status === "streaming" && <span className="cursor" aria-hidden="true" />}
      </div>
      {message.status === "stopped" && <p className="note">Génération interrompue.</p>}
      {message.error && (
        <p className="note error" role="alert">
          {message.error}
        </p>
      )}
      {message.citations.length > 0 && (
        <ul className="sources">
          {message.citations.map((citation, i) => (
            <li key={`${citation.doc_id}-${citation.page}-${i}`}>
              <button type="button" onClick={() => onCite(citation, i + 1)}>
                <span className="pill">{i + 1}</span>
                {citation.doc_id}, p. {citation.page}
              </button>
            </li>
          ))}
        </ul>
      )}
    </article>
  );
});
