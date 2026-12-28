import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef, useState } from "react";
import { useShelterRoutes } from "../hooks/useShelterRoutes";
import type { MapData, Place, Position, RiskLevel, ShelterRoute } from "../types";

const RISK_COLORS: Record<RiskLevel, string> = {
  faible: "#2e8b57",
  moyen: "#e69f00",
  eleve: "#d32f2f",
};
const RISK_LABELS: Record<RiskLevel, string> = { faible: "faible", moyen: "moyen", eleve: "élevé" };
const ROUTE_COLOR = "#1565c0";
const GREATER_TUNIS: L.LatLngBoundsExpression = [
  [36.72, 10.04],
  [36.96, 10.36],
];
const FAR_KM = 30;

const km = (value: number) => `${value.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} km`;

function popup(place: Place): HTMLElement {
  const box = document.createElement("div");
  const lines = [
    `${place.name} (fictif)`,
    `${place.governorate}, ${place.zone}`,
    place.kind === "abri"
      ? `${place.survivors} survivants / ${place.capacity} places`
      : `${place.capacity} lits`,
    `Risque : ${RISK_LABELS[place.risk_level]}`,
  ];
  // textContent : aucune donnée du serveur n'est interprétée comme du HTML
  for (const line of lines) box.appendChild(document.createElement("div")).textContent = line;
  return box;
}

/** Étapes à suivre, de ma position jusqu'à l'abri. */
function directions(route: ShelterRoute, data: MapData): string[] {
  const names = new Map(data.places.map((p) => [p.id, p.name]));
  const [first = "", ...rest] = route.path;
  const steps = [`Rejoindre ${names.get(first)} (${km(route.approach_km ?? 0)} à vol d'oiseau)`];
  let previous = first;
  for (const id of rest) {
    const road = data.roads.find(
      (r) =>
        (r.source === previous && r.target === id) || (r.source === id && r.target === previous),
    );
    steps.push(`Continuer vers ${names.get(id)}${road ? ` (${km(road.km)})` : ""}`);
    previous = id;
  }
  return steps;
}

interface Props {
  data: MapData;
  /** Itinéraire demandé depuis le chat. */
  path: string[];
  position: Position | null;
  onPosition: (position: Position) => void;
}

export function MapView({ data, path, position, onPosition }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);
  const { routes, error, loading } = useShelterRoutes(position);
  const chosen = routes.find((r) => r.shelter_id === selected);

  useEffect(() => {
    if (!containerRef.current) return;
    const map = L.map(containerRef.current).fitBounds(GREATER_TUNIS);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap",
      maxZoom: 17,
    }).addTo(map);
    map.on("click", (event) => onPosition({ lat: event.latlng.lat, lon: event.latlng.lng }));
    const controller = new AbortController();
    // contours des 24 gouvernorats : visibles même sans Internet
    fetch("/gouvernorats.geojson", { signal: controller.signal })
      .then((response) => response.json() as Promise<GeoJSON.FeatureCollection>)
      .then((shapes) => {
        L.geoJSON(shapes, {
          style: { color: "#667068", weight: 1, fillOpacity: 0.04 },
          onEachFeature: (feature, layer) => layer.bindTooltip(String(feature.properties?.name)),
        })
          .addTo(map)
          .bringToBack();
      })
      .catch(() => undefined);
    mapRef.current = map;
    layerRef.current = L.layerGroup().addTo(map);
    return () => {
      controller.abort();
      map.remove();
      mapRef.current = null;
    };
  }, [onPosition]);

  useEffect(() => {
    const layer = layerRef.current;
    if (!layer) return;
    layer.clearLayers();
    const places = new Map(data.places.map((p) => [p.id, p]));
    const point = (place: Place): L.LatLngTuple => [place.lat, place.lon];

    for (const road of data.roads) {
      const a = places.get(road.source);
      const b = places.get(road.target);
      if (!a || !b) continue;
      L.polyline([point(a), point(b)], { color: "#888", weight: 2, dashArray: "4 6" })
        .bindTooltip(km(road.km))
        .addTo(layer);
    }
    const shown = chosen ? chosen.path : path;
    const steps = shown.flatMap((id) => places.get(id) ?? []).map(point);
    const start = position && ([position.lat, position.lon] as L.LatLngTuple);
    if (chosen && start && steps[0]) {
      L.polyline([start, steps[0]], { color: ROUTE_COLOR, weight: 4, dashArray: "6 8" }).addTo(layer);
    }
    if (steps.length > 1) {
      L.polyline(steps, { color: ROUTE_COLOR, weight: 6 }).addTo(layer);
    }
    const framed = chosen && start ? [start, ...steps] : steps;
    if (framed.length > 1) mapRef.current?.fitBounds(L.latLngBounds(framed), { padding: [40, 40] });

    for (const place of data.places) {
      const infected = data.infected_zones.includes(place.zone);
      L.circleMarker(point(place), {
        radius: place.kind === "hopital" ? 11 : 8,
        color: infected ? "#000" : "#fff",
        weight: infected ? 4 : 2,
        fillColor: RISK_COLORS[place.risk_level],
        fillOpacity: 1,
        bubblingMouseEvents: false,
      })
        .bindTooltip(place.kind === "hopital" ? `✚ ${place.name}` : place.name)
        .bindPopup(popup(place))
        .addTo(layer);
    }
    if (start) {
      L.circleMarker(start, {
        radius: 9,
        color: "#fff",
        weight: 3,
        fillColor: ROUTE_COLOR,
        fillOpacity: 1,
      })
        .bindTooltip("Ma position", { permanent: true, direction: "top" })
        .addTo(layer);
    }
  }, [data, path, position, chosen]);

  const locate = () => {
    if (!("geolocation" in navigator)) {
      setLocationError("Géolocalisation indisponible : cliquez sur la carte.");
      return;
    }
    setLocating(true);
    setLocationError(null);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false);
        const here = { lat: coords.latitude, lon: coords.longitude };
        onPosition(here);
        mapRef.current?.setView([here.lat, here.lon], 12);
      },
      () => {
        setLocating(false);
        setLocationError("Position refusée ou introuvable : cliquez sur la carte.");
      },
      { enableHighAccuracy: true, timeout: 10_000 },
    );
  };

  const shelters = new Map(data.places.filter((p) => p.kind === "abri").map((p) => [p.id, p]));
  const rows: { place: Place; route?: ShelterRoute }[] = routes.length
    ? routes.flatMap((route) => {
        const place = shelters.get(route.shelter_id);
        return place ? [{ place, route }] : [];
      })
    : [...shelters.values()].map((place) => ({ place }));
  const nearest = routes[0]?.approach_km ?? 0;

  return (
    <div className="map-view">
      <div className="map-tools">
        <button type="button" className="primary" onClick={locate} disabled={locating}>
          {locating ? "Localisation..." : "📍 Utiliser ma position"}
        </button>
        <button type="button" onClick={() => mapRef.current?.setView([34.2, 9.6], 6)}>
          Tunisie
        </button>
        <button type="button" onClick={() => mapRef.current?.fitBounds(GREATER_TUNIS)}>
          Grand Tunis
        </button>
        <span className="legend">
          {Object.entries(RISK_COLORS).map(([level, color]) => (
            <span key={level}>
              <i style={{ background: color }} />
              risque {RISK_LABELS[level as RiskLevel]}
            </span>
          ))}
          <span>contour noir : zone infectée</span>
        </span>
      </div>
      {locationError && <p className="note error">{locationError}</p>}
      <div className="map-body">
        <div ref={containerRef} className="map" />
        <aside className="shelter-list" aria-label="Abris">
          <p className="hint">
            {loading
              ? "Calcul des itinéraires..."
              : position
                ? "Abris du plus proche au plus loin. Choisissez-en un."
                : "Donnez votre position (bouton ou clic sur la carte) pour voir comment rejoindre chaque abri."}
          </p>
          {error && <p className="note error">{error}</p>}
          {nearest > FAR_KM && (
            <p className="note error">
              Vous êtes à {km(nearest)} du réseau d'abris, limité au Grand Tunis.
            </p>
          )}
          <ul>
            {rows.map(({ place, route }) => (
              <li key={place.id}>
                <button
                  type="button"
                  aria-pressed={selected === place.id}
                  disabled={!route || route.path.length === 0}
                  onClick={() => setSelected(place.id)}
                >
                  <span className="shelter-name">
                    <i style={{ background: RISK_COLORS[place.risk_level] }} />
                    {place.name}
                  </span>
                  <strong>
                    {route ? (route.total_km === null ? "inaccessible" : km(route.total_km)) : ""}
                  </strong>
                  <small>
                    {place.zone} · {Math.max(place.capacity - place.survivors, 0)} places libres
                  </small>
                </button>
                {chosen?.shelter_id === place.id && (
                  <ol>
                    {directions(chosen, data).map((step) => (
                      <li key={step}>{step}</li>
                    ))}
                  </ol>
                )}
              </li>
            ))}
          </ul>
        </aside>
      </div>
    </div>
  );
}
