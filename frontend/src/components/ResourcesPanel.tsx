import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { MapData, ResourceEntry } from "../types";

// mêmes besoins par personne et par jour que le calcul du serveur
const PER_PERSON_DAY: Record<string, number> = { eau: 3.785, nourriture: 1 };
const UNITS: Record<string, string> = { eau: "L", nourriture: "rations", medicaments: "kits" };
const API = "/api/v1/resources";

type Draft = { type: string; quantity: string; unit: string };
const EMPTY: Draft = { type: "eau", quantity: "", unit: "L" };

async function call(url: string, method: string, body?: unknown): Promise<void> {
  const response = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.ok) return;
  if (response.status === 422) throw new Error("Valeur refusée par le serveur.");
  throw new Error(`Le serveur a répondu ${response.status}.`);
}

export function ResourcesPanel({ data, onChange }: { data: MapData; onChange: () => void }) {
  const [entries, setEntries] = useState<ResourceEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<number | null>(null);
  const [confirming, setConfirming] = useState<number | null>(null);
  const [edit, setEdit] = useState<Draft>(EMPTY);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  // saisies pas encore enregistrées, par abri
  const [counts, setCounts] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    const response = await fetch(API);
    if (!response.ok) throw new Error(`Le serveur a répondu ${response.status}.`);
    setEntries((await response.json()) as ResourceEntry[]);
  }, []);

  useEffect(() => {
    load().catch((reason: Error) => setError(reason.message));
  }, [load]);

  const save = async (url: string, method: string, body?: Draft): Promise<boolean> => {
    setError(null);
    try {
      await call(url, method, body && { ...body, quantity: Number(body.quantity) });
      await load();
      onChange();
      return true;
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Erreur inconnue.");
      return false;
    }
  };

  const saveSurvivors = async (event: FormEvent, id: string) => {
    event.preventDefault();
    setError(null);
    try {
      await call(`/api/v1/shelters/${id}/survivors`, "PUT", { survivors: Number(counts[id]) });
      setCounts(({ [id]: _saved, ...others }) => others);
      onChange();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Erreur inconnue.");
    }
  };

  const add = async (event: FormEvent) => {
    event.preventDefault();
    if (await save(API, "POST", draft)) setDraft({ ...draft, quantity: "" });
  };

  const update = async (id: number) => {
    if (await save(`${API}/${id}`, "PUT", edit)) setEditing(null);
  };

  const fields = (value: Draft, set: (next: Draft) => void) => ({
    type: (
      <input
        aria-label="Type"
        list="types"
        value={value.type}
        required
        minLength={2}
        maxLength={40}
        onChange={(e) => {
          const type = e.target.value;
          set({ ...value, type, unit: UNITS[type] ?? value.unit });
        }}
      />
    ),
    quantity: (
      <input
        aria-label="Quantité"
        type="number"
        min={0}
        step="any"
        required
        value={value.quantity}
        placeholder="Quantité"
        onChange={(e) => set({ ...value, quantity: e.target.value })}
      />
    ),
    unit: (
      <input
        aria-label="Unité"
        value={value.unit}
        required
        maxLength={20}
        // unité imposée pour les types utilisés par les calculs
        readOnly={value.type in PER_PERSON_DAY}
        onChange={(e) => set({ ...value, unit: e.target.value })}
      />
    ),
  });

  const shelters = data.places.filter((place) => place.kind === "abri");
  const survivors = shelters.reduce((sum, s) => sum + s.survivors, 0);
  const added = fields(draft, setDraft);
  const edited = fields(edit, setEdit);

  return (
    <div className="resources">
      <datalist id="types">
        {Object.keys(UNITS).map((type) => (
          <option key={type} value={type} />
        ))}
      </datalist>

      <div className="cards">
        {data.resources.map((resource) => {
          const perDay = PER_PERSON_DAY[resource.type];
          const days = perDay && survivors ? resource.quantity / (perDay * survivors) : null;
          return (
            <div key={`${resource.type}-${resource.unit}`} className="card">
              <span>{resource.type}</span>
              <strong>
                {resource.quantity.toLocaleString("fr-FR")} {resource.unit}
              </strong>
              {days !== null && (
                <small className={days < 7 ? "danger" : days < 30 ? "slow" : "good"}>
                  {days.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} jours pour{" "}
                  {survivors} survivants
                </small>
              )}
            </div>
          );
        })}
      </div>

      <h2>Gérer les stocks</h2>
      {error && (
        <p className="note error" role="alert">
          {error}
        </p>
      )}
      <form className="add-form" onSubmit={add}>
        {added.type}
        {added.quantity}
        {added.unit}
        <button type="submit" className="primary">
          Ajouter
        </button>
      </form>
      <table>
        <thead>
          <tr>
            <th>Type</th>
            <th>Quantité</th>
            <th>Unité</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) =>
            editing === entry.id ? (
              <tr key={entry.id}>
                <td>{edited.type}</td>
                <td>{edited.quantity}</td>
                <td>{edited.unit}</td>
                <td className="actions">
                  <button type="button" className="primary" onClick={() => update(entry.id)}>
                    Enregistrer
                  </button>
                  <button type="button" onClick={() => setEditing(null)}>
                    Annuler
                  </button>
                </td>
              </tr>
            ) : (
              <tr key={entry.id}>
                <td>{entry.type}</td>
                <td>{entry.quantity.toLocaleString("fr-FR")}</td>
                <td>{entry.unit}</td>
                <td className="actions">
                  <button
                    type="button"
                    onClick={() => {
                      setEditing(entry.id);
                      setConfirming(null);
                      setEdit({ type: entry.type, quantity: String(entry.quantity), unit: entry.unit });
                    }}
                  >
                    Modifier
                  </button>
                  {confirming === entry.id ? (
                    <button
                      type="button"
                      className="stop"
                      onClick={() => save(`${API}/${entry.id}`, "DELETE")}
                      onBlur={() => setConfirming(null)}
                    >
                      Confirmer
                    </button>
                  ) : (
                    <button type="button" onClick={() => setConfirming(entry.id)}>
                      Supprimer
                    </button>
                  )}
                </td>
              </tr>
            ),
          )}
        </tbody>
      </table>

      <h2>Abris</h2>
      <table>
        <thead>
          <tr>
            <th>Abri</th>
            <th>Gouvernorat</th>
            <th>Survivants</th>
            <th>Risque</th>
          </tr>
        </thead>
        <tbody>
          {shelters.map((shelter) => (
            <tr key={shelter.id}>
              <td>{shelter.name}</td>
              <td>{shelter.governorate}</td>
              <td>
                <form className="count-form" onSubmit={(e) => saveSurvivors(e, shelter.id)}>
                  <input
                    aria-label={`Survivants, ${shelter.name}`}
                    type="number"
                    min={0}
                    max={10000}
                    step={1}
                    required
                    value={counts[shelter.id] ?? shelter.survivors}
                    onChange={(e) => setCounts({ ...counts, [shelter.id]: e.target.value })}
                  />
                  <span>/ {shelter.capacity}</span>
                  {shelter.id in counts && (
                    <button type="submit" className="primary">
                      Enregistrer
                    </button>
                  )}
                  {shelter.survivors > shelter.capacity && <small className="danger">surpeuplé</small>}
                </form>
              </td>
              <td>{shelter.risk_level === "eleve" ? "élevé" : shelter.risk_level}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
