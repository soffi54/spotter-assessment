import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource } from "maplibre-gl";
import type { Feature, FeatureCollection, Point } from "geojson";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useMemo, useRef } from "react";
import { LEVEL_COLORS, LEVEL_NAMES, type Heatmap, type Route } from "./types";

interface Props {
  routes: Route[];
  selected: number;
  heatmap: Heatmap | null;
  hour: number;
  showHeat: boolean;
  onSelect: (i: number) => void;
}

// Vite does not resolve maplibre v6's internal worker URL in production builds.
maplibregl.setWorkerUrl(workerUrl);

const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
const levelColor: maplibregl.ExpressionSpecification = [
  "match", ["get", "level"],
  0, LEVEL_COLORS[0], 1, LEVEL_COLORS[1], 2, LEVEL_COLORS[2], 3, LEVEL_COLORS[3], LEVEL_COLORS[4],
];

const fmtTime = (iso: string) =>
  new Date(iso).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

export default function MapView({ routes, selected, heatmap, hour, showHeat, onSelect }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const ready = useRef(false);
  const pending = useRef<(() => void)[]>([]);
  const latest = useRef({ routes, onSelect });
  latest.current = { routes, onSelect };

  // Static geometry only changes when the plan or selection changes.
  const geo = useMemo(() => {
    const others: Feature[] = [];
    const sel: Feature[] = [];
    const cps: Feature[] = [];
    routes.forEach((r, ri) => {
      if (ri === selected) {
        r.segments.forEach((s) =>
          sel.push({ type: "Feature", properties: { level: s.level }, geometry: { type: "LineString", coordinates: s.coords } }));
        r.checkpoints.forEach((c) =>
          cps.push({
            type: "Feature",
            properties: {
              level: c.level,
              html: `<b>${r.name}, mile ${c.mile.toFixed(0)}</b><br>${fmtTime(c.eta)}<br>` +
                `<b style="color:${LEVEL_COLORS[c.level]}">${c.label}</b>${c.drivers.length ? " (" + c.drivers.join(", ") + ")" : ""}<br>` +
                `Wind ${c.wind_mph} mph, rain ${c.rain_in_hr} in/hr, snow ${c.snow_in_hr} in/hr` +
                (c.forecast_in_range ? "" : "<br><i>Beyond forecast range; using last available hour</i>"),
            },
            geometry: { type: "Point", coordinates: [c.lon, c.lat] },
          }));
      } else {
        others.push({
          type: "Feature",
          properties: { ri },
          geometry: { type: "LineString", coordinates: r.segments.flatMap((s) => s.coords) },
        });
      }
    });
    return {
      others: { type: "FeatureCollection", features: others } as FeatureCollection,
      sel: { type: "FeatureCollection", features: sel } as FeatureCollection,
      cps: { type: "FeatureCollection", features: cps } as FeatureCollection,
    };
  }, [routes, selected]);

  const heatData = useMemo<FeatureCollection>(() => {
    if (!heatmap) return EMPTY;
    return {
      type: "FeatureCollection",
      features: heatmap.points.map((p) => ({
        type: "Feature",
        properties: { level: p.levels[hour] ?? 0 },
        geometry: { type: "Point", coordinates: [p.lon, p.lat] },
      })),
    };
  }, [heatmap, hour]);

  useEffect(() => {
    const m = new maplibregl.Map({
      container: el.current!,
      center: [-96, 38],
      zoom: 3.4,
      style: {
        version: 8,
        sources: {
          osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "&copy; OpenStreetMap contributors" },
        },
        layers: [{ id: "osm", type: "raster", source: "osm" }],
      },
    });
    map.current = m;
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    m.on("load", () => {
      for (const id of ["heat", "others", "sel", "cps"]) m.addSource(id, { type: "geojson", data: EMPTY });
      m.addLayer({
        id: "heat", type: "heatmap", source: "heat",
        paint: {
          "heatmap-weight": ["interpolate", ["linear"], ["get", "level"], 0, 0.2, 1, 0.4, 2, 0.6, 3, 0.85, 4, 1],
          "heatmap-intensity": 1.2,
          "heatmap-radius": ["interpolate", ["exponential", 2], ["zoom"], 3, 18, 6, 55, 9, 140],
          "heatmap-opacity": 0.75,
          "heatmap-color": [
            "interpolate", ["linear"], ["heatmap-density"],
            0, "rgba(46,158,91,0)", 0.15, "rgba(46,158,91,0.55)", 0.4, "rgba(227,194,31,0.7)",
            0.65, "rgba(240,138,36,0.8)", 0.85, "rgba(214,64,47,0.88)", 1, "rgba(122,31,162,0.95)",
          ],
        },
      });
      m.addLayer({ id: "others", type: "line", source: "others",
        paint: { "line-color": "#6b7280", "line-width": 4, "line-opacity": 0.65, "line-dasharray": [2, 1] } });
      m.addLayer({ id: "others-hit", type: "line", source: "others", paint: { "line-width": 14, "line-opacity": 0 } });
      m.addLayer({ id: "sel-casing", type: "line", source: "sel",
        paint: { "line-color": "#111827", "line-width": 9 }, layout: { "line-cap": "round", "line-join": "round" } });
      m.addLayer({ id: "sel", type: "line", source: "sel",
        paint: { "line-color": levelColor, "line-width": 5.5 }, layout: { "line-cap": "round", "line-join": "round" } });
      m.addLayer({ id: "cps", type: "circle", source: "cps",
        paint: { "circle-radius": 6, "circle-color": levelColor, "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });

      m.on("click", "others-hit", (e) => {
        const ri = e.features?.[0]?.properties?.ri;
        if (typeof ri === "number") latest.current.onSelect(ri);
      });
      m.on("click", "cps", (e) => {
        const f = e.features?.[0];
        if (!f) return;
        new maplibregl.Popup({ offset: 10 })
          .setLngLat((f.geometry as Point).coordinates as [number, number])
          .setHTML(f.properties!.html as string)
          .addTo(m);
      });
      for (const id of ["cps", "others-hit"]) {
        m.on("mouseenter", id, () => (m.getCanvas().style.cursor = "pointer"));
        m.on("mouseleave", id, () => (m.getCanvas().style.cursor = ""));
      }
      ready.current = true;
      pending.current.splice(0).forEach((fn) => fn());
    });
    return () => {
      ready.current = false;
      pending.current = [];
      m.remove();
    };
  }, []);

  const withMap = (fn: (m: maplibregl.Map) => void) => {
    const m = map.current;
    if (!m) return;
    if (ready.current) fn(m);
    else pending.current.push(() => fn(m));
  };

  useEffect(() => {
    withMap((m) => {
      (m.getSource("others") as GeoJSONSource).setData(geo.others);
      (m.getSource("sel") as GeoJSONSource).setData(geo.sel);
      (m.getSource("cps") as GeoJSONSource).setData(geo.cps);
    });
  }, [geo]);

  // Only the heat source is touched while scrubbing the slider.
  useEffect(() => {
    withMap((m) => (m.getSource("heat") as GeoJSONSource).setData(heatData));
  }, [heatData]);

  useEffect(() => {
    withMap((m) => m.setLayoutProperty("heat", "visibility", showHeat ? "visible" : "none"));
  }, [showHeat]);

  // Fit the view when a new plan arrives (not on route re-selection).
  useEffect(() => {
    if (!routes.length) return;
    const b = new maplibregl.LngLatBounds();
    routes.forEach((r) => r.segments.forEach((s) => s.coords.forEach((c) => b.extend(c))));
    withMap((m) => m.fitBounds(b, { padding: { top: 60, bottom: 100, left: 40, right: 40 }, duration: 800 }));
  }, [routes]);

  return (
    <div className="map-wrap">
      <div ref={el} className="map" />
      <div className="legend">
        {LEVEL_NAMES.map((n, i) => (
          <span key={n}><i style={{ background: LEVEL_COLORS[i] }} />{n}</span>
        ))}
      </div>
    </div>
  );
}
