import { useState, type FormEvent } from "react";
import { planTrip } from "./api";
import MapView from "./MapView";
import PlaceInput from "./PlaceInput";
import { LEVEL_COLORS, LEVEL_NAMES, type PlanResult, type Place, type Route } from "./types";

const pad = (n: number) => String(n).padStart(2, "0");
const toLocalInput = (d: Date) =>
  `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const defaultDeparture = () => {
  const d = new Date(Date.now() + 3600_000);
  d.setMinutes(0, 0, 0);
  return toLocalInput(d);
};
const fmtDuration = (s: number) => `${Math.floor(s / 3600)}h ${pad(Math.round((s % 3600) / 60))}m`;
const fmtTime = (iso: string) =>
  new Date(iso).toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" });

function RiskBar({ route }: { route: Route }) {
  const total = Object.values(route.summary.miles_by_level).reduce((a, b) => a + b, 0) || 1;
  return (
    <div className="riskbar" title="Miles at each risk level">
      {LEVEL_NAMES.map((n, i) => {
        const mi = route.summary.miles_by_level[n] ?? 0;
        return mi > 0 ? <span key={n} style={{ width: `${(mi / total) * 100}%`, background: LEVEL_COLORS[i] }} /> : null;
      })}
    </div>
  );
}

export default function App() {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departure, setDeparture] = useState(defaultDeparture);
  const [load, setLoad] = useState("35000");
  const [interval, setIntervalMiles] = useState(25);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<PlanResult | null>(null);
  const [selected, setSelected] = useState(0);
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (!origin || !destination) return setError("Pick an origin and a destination from the suggestions.");
    const lbs = Number(load);
    if (!Number.isFinite(lbs) || lbs < 0 || lbs > 200_000) return setError("Load weight must be 0 to 200,000 lb.");
    const when = new Date(departure);
    if (Number.isNaN(when.getTime())) return setError("Enter a valid departure time.");
    setLoading(true);
    try {
      const res = await planTrip({
        origin, destination, departure: when.toISOString(), load_lbs: lbs, interval_miles: interval,
      });
      setResult(res);
      setSelected(0); // routes arrive best-first
      setHour(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  const route = result?.routes[selected];
  const heatTime = result
    ? new Date(new Date(result.heatmap.start).getTime() + hour * 3600_000).toLocaleString([], {
        weekday: "short", month: "short", day: "numeric", hour: "numeric",
      })
    : "";

  return (
    <div className="app">
      <aside className="panel">
        <h1>Spotter <small>weather-aware truck routing</small></h1>
        <form onSubmit={submit}>
          <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
          <PlaceInput label="Destination" value={destination} onChange={setDestination} />
          <div className="row">
            <label className="field">
              <span>Departure</span>
              <input type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} required />
            </label>
            <label className="field">
              <span>Load (lb)</span>
              <input type="number" min={0} max={200000} step={500} value={load} onChange={(e) => setLoad(e.target.value)} required />
            </label>
          </div>
          <label className="field">
            <span>Weather checkpoint every</span>
            <select value={interval} onChange={(e) => setIntervalMiles(Number(e.target.value))}>
              {[10, 25, 50].map((n) => <option key={n} value={n}>{n} miles</option>)}
            </select>
          </label>
          <button disabled={loading}>{loading ? "Checking weather along 3 routes..." : "Find safest route"}</button>
          {error && <p className="error" role="alert">{error}</p>}
        </form>

        {result && route && (
          <>
            <p className="reco">{result.recommendation}</p>
            <div className="routes">
              {result.routes.map((r, i) => (
                <button key={r.name} className={`route ${i === selected ? "on" : ""}`} onClick={() => setSelected(i)}>
                  <div className="route-head">
                    <b>{r.name}</b>
                    {r.recommended && <em>Recommended</em>}
                    <span className="worst" style={{ background: LEVEL_COLORS[r.summary.worst_level] }}>
                      worst: {r.summary.worst_label}
                    </span>
                  </div>
                  <div className="meta">
                    {r.distance_miles} mi &middot; {fmtDuration(r.duration_s)} &middot; arrive {fmtTime(r.arrival)}
                  </div>
                  <RiskBar route={r} />
                  <div className="meta">
                    Severe {r.summary.severe_miles} mi &middot; High {r.summary.high_miles} mi &middot; avg risk {r.summary.avg_risk}
                  </div>
                </button>
              ))}
            </div>

            <h2>{route.name} checkpoints</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Mile</th><th>ETA</th><th>Wind</th><th>Rain</th><th>Snow</th><th>Risk</th></tr>
                </thead>
                <tbody>
                  {route.checkpoints.map((c) => (
                    <tr key={c.index}>
                      <td>{c.mile.toFixed(0)}</td>
                      <td>{fmtTime(c.eta)}</td>
                      <td>{c.wind_mph}</td>
                      <td>{c.rain_in_hr}</td>
                      <td>{c.snow_in_hr}</td>
                      <td><span className="chip" style={{ background: LEVEL_COLORS[c.level] }}>{c.label}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="note">Wind in mph, rain in inches/hr, snow in inches/hr. Routes are car-network routes (free OSRM), not truck-restricted.</p>
          </>
        )}
      </aside>

      <main className="stage">
        <MapView
          routes={result?.routes ?? []}
          selected={selected}
          heatmap={result?.heatmap ?? null}
          hour={hour}
          showHeat={showHeat}
          onSelect={setSelected}
        />
        {result && (
          <div className="slider">
            <div className="slider-top">
              <label><input type="checkbox" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} /> Weather heatmap</label>
              <b>{hour === 0 ? "Now" : `+${hour} h`} &middot; {heatTime}</b>
            </div>
            <input
              type="range" min={0} max={result.heatmap.hours - 1} step={1} value={hour}
              onChange={(e) => setHour(Number(e.target.value))}
              aria-label="Forecast hour"
            />
            <div className="ticks"><span>Now</span><span>+12h</span><span>+24h</span><span>+36h</span><span>+48h</span></div>
          </div>
        )}
      </main>
    </div>
  );
}
