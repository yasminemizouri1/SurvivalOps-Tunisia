export type RagMode = "rerank" | "hybrid";

export type ScoreType = "cross_encoder" | "rrf" | "cosine";

export type Tool = "rag" | "sql" | "graph";

export type RiskLevel = "faible" | "moyen" | "eleve";

export interface Place {
  id: string;
  name: string;
  kind: "abri" | "hopital";
  governorate: string;
  zone: string;
  lat: number;
  lon: number;
  capacity: number;
  survivors: number;
  risk_level: RiskLevel;
}

export interface MapData {
  notice: string;
  infected_zones: string[];
  places: Place[];
  roads: { source: string; target: string; km: number }[];
  resources: { type: string; unit: string; quantity: number }[];
}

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
  | { type: "tool"; tool: Tool; path: string[] }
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
  /** Outil SQL ou graphe utilisé à la place de la recherche documentaire. */
  tool: Tool | null;
  path: string[];
  metrics: Metrics;
}

export interface Position {
  lat: number;
  lon: number;
}

export interface ShelterRoute {
  shelter_id: string;
  /** Vide : aucun itinéraire sûr. */
  path: string[];
  approach_km: number | null;
  total_km: number | null;
}

export interface ResourceEntry {
  id: number;
  type: string;
  quantity: number;
  unit: string;
}
