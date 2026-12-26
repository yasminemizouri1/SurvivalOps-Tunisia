export type RagMode = "rerank" | "hybrid";

export type ScoreType = "cross_encoder" | "rrf" | "cosine";

export interface Citation {
  doc_id: string;
  page: number;
  category: string;
  score: number;
  snippet: string;
  text: string;
  score_type: ScoreType;
}

/** Événements SSE émis par l'API (voir backend/api/schemas.py). */
export type StreamEvent =
  | { type: "status"; message: string; session_id?: string }
  | { type: "sources"; citations: Citation[] }
  | { type: "token"; content: string }
  | {
      type: "done";
      session_id: string;
      total_latency_ms: number;
      retrieval_ms?: number;
      ttft_ms?: number;
    }
  | { type: "error"; message: string };

export interface Metrics {
  /** Mesuré dans le navigateur, de l'envoi au premier token. */
  ttftMs: number | null;
  totalMs: number | null;
  /** Durée de la recherche, mesurée par le serveur. */
  retrievalMs: number | null;
}

export type MessageStatus = "streaming" | "done" | "stopped" | "error";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  status: MessageStatus;
  step: string | null;
  error: string | null;
  citations: Citation[];
  metrics: Metrics;
}
