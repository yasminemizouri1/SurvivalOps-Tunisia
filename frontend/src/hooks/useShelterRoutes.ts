import { useEffect, useState } from "react";
import type { Position, ShelterRoute } from "../types";

/** Itinéraires sûrs depuis ma position vers chaque abri. */
export function useShelterRoutes(position: Position | null) {
  const [routes, setRoutes] = useState<ShelterRoute[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!position) return;
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setRoutes([]);
    fetch("/api/v1/routes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(position),
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw new Error("Les itinéraires sont indisponibles.");
        return response.json() as Promise<ShelterRoute[]>;
      })
      .then(setRoutes)
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setError(reason instanceof Error ? reason.message : "Erreur inconnue.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [position]);

  return { routes, error, loading };
}
