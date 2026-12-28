import type { ChatMessage } from "../types";

const TTFT_TARGET_MS = 500;

const duration = (ms: number | null) =>
  ms === null ? "…" : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;

/** Indicateurs de la dernière réponse. */
export function AnalyticsBar({ message }: { message: ChatMessage | undefined }) {
  const metrics = message?.metrics;
  // Seuls les scores Cross-Encoder sont entre 0 et 1 : une jauge RRF n'aurait pas de sens.
  const scores = message?.citations.filter((c) => c.score_type === "cross_encoder") ?? [];
  const average = scores.length ? scores.reduce((sum, c) => sum + c.score, 0) / scores.length : null;
  const ttft = metrics?.ttftMs ?? null;

  return (
    <section className="analytics" aria-label="Indicateurs de la dernière réponse">
      <div>
        <span>TTFT (objectif &lt; {TTFT_TARGET_MS} ms)</span>
        <strong className={ttft === null ? "" : ttft <= TTFT_TARGET_MS ? "good" : "slow"}>
          {duration(ttft)}
        </strong>
      </div>
      <div>
        <span>Latence totale</span>
        <strong>{duration(metrics?.totalMs ?? null)}</strong>
      </div>
      <div>
        <span>Dont recherche</span>
        <strong>{duration(metrics?.retrievalMs ?? null)}</strong>
      </div>
      <div>
        <span title="Moyenne des scores Cross-Encoder des passages. Ce n'est pas une probabilité que la réponse soit juste.">
          Pertinence moyenne des sources
        </span>
        <strong>{average === null ? "n/a" : `${Math.round(average * 100)} %`}</strong>
        <meter min={0} max={1} low={0.3} high={0.7} optimum={1} value={average ?? 0} />
      </div>
    </section>
  );
}
