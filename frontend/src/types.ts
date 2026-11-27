export interface Place {
  label: string;
  lat: number;
  lon: number;
}

export interface Checkpoint {
  index: number;
  lat: number;
  lon: number;
  mile: number;
  segment_miles: number;
  eta: string;
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  level: number;
  label: string;
  drivers: string[];
  forecast_in_range: boolean;
}

export interface RouteSummary {
  miles_by_level: Record<string, number>;
  severe_miles: number;
  high_miles: number;
  no_travel_miles: number;
  avg_risk: number;
  worst_level: number;
  worst_label: string;
}

export interface Route {
  name: string;
  rank: number;
  recommended: boolean;
  distance_miles: number;
  duration_s: number;
  arrival: string;
  summary: RouteSummary;
  checkpoints: Checkpoint[];
  segments: { level: number; coords: [number, number][] }[];
}

export interface Heatmap {
  start: string;
  hours: number;
  points: { lat: number; lon: number; levels: number[] }[];
}

export interface PlanResult {
  routes: Route[];
  heatmap: Heatmap;
  recommendation: string;
  interval_miles: number;
}

export const LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const LEVEL_COLORS = ["#2e9e5b", "#e3c21f", "#f08a24", "#d6402f", "#7a1fa2"];
