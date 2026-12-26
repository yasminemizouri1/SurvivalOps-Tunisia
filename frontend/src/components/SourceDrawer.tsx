import { useEffect, useRef } from "react";
import type { Citation, ScoreType } from "../types";

export interface SelectedCitation {
  citation: Citation;
  index: number;
}

const SCORE_LABELS: Record<ScoreType, string> = {
  cross_encoder: "Score Cross-Encoder (0 à 1)",
  rrf: "Score RRF (rang fusionné, sans reranker)",
  cosine: "Similarité cosinus",
};

interface Props {
  selected: SelectedCitation | null;
  onClose: () => void;
}

export function SourceDrawer({ selected, onClose }: Props) {
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!selected) return;
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selected, onClose]);

  const citation = selected?.citation;
  return (
    <aside className={selected ? "drawer open" : "drawer"} aria-label="Source citée" inert={!selected}>
      {citation && (
        <>
          <header>
            <h2>Source [{selected.index}]</h2>
            <button ref={closeRef} type="button" onClick={onClose}>
              Fermer
            </button>
          </header>
          <dl>
            <dt>Document</dt>
            <dd>{citation.doc_id}</dd>
            <dt>Page</dt>
            <dd>{citation.page}</dd>
            <dt>Catégorie</dt>
            <dd>{citation.category}</dd>
            <dt>{SCORE_LABELS[citation.score_type]}</dt>
            <dd>{citation.score.toFixed(citation.score_type === "rrf" ? 4 : 3)}</dd>
          </dl>
          <h3>Texte du passage</h3>
          <p className="chunk">{citation.text}</p>
        </>
      )}
    </aside>
  );
}
