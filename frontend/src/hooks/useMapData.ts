import { useCallback, useEffect, useState } from "react";
import type { MapData } from "../types";

/** Charge le scénario et les stocks à l'ouverture de la carte ; reload() après une modification. */
export function useMapData(active: boolean) {
  const [data, setData] = useState<MapData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setError(null);
    fetch("/api/v1/map", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`Le serveur a répondu ${response.status}.`);
        return response.json() as Promise<MapData>;
      })
      .then(setData)
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setError(reason instanceof Error ? reason.message : "Erreur inconnue.");
        }
      });
    return () => controller.abort();
  }, [active, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { data, error, reload };
}
