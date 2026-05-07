/**
 * In dev (`vite`), always use relative `/api/...` so the Vite proxy hits your local backend.
 * If `VITE_API_BASE_URL` is set globally (e.g. to another host), it would bypass the proxy
 * and you can see a stale or different API — often mistaken for "mock" hierarchy data.
 */
const base = import.meta.env.DEV ? "" : (import.meta.env.VITE_API_BASE_URL ?? "");

function url(path: string): string {
  if (base) {
    return `${base.replace(/\/$/, "")}${path}`;
  }
  return path;
}

export async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetch(url(path), { cache: "no-store" });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export type HierarchyNode = {
  id: string;
  parent_id: string | null;
  node_type: string;
  label: string;
  asset_metadata_id: string | null;
  children: HierarchyNode[];
};

export type HierarchyResponse = { roots: HierarchyNode[] };

export type SeriesPoint = { ts: string; value: number; has_raw: boolean };

export type FeatureSeries = { feature: string; points: SeriesPoint[] };

export type CalculatedFeaturesResponse = {
  asset_metadata_id: string;
  range_days: number;
  series: FeatureSeries[];
};

export type RawWaveformTrace = { column: string; label: string; samples: number[] };

export type RawWaveformResponse = {
  asset_metadata_id: string;
  timestamp: string;
  sample_rate_hz: number | null;
  /** Raw table relative time column (e.g. time), one value per sample; drives X when length matches traces. */
  relative_time_column?: string;
  relative_sample_times?: number[];
  signal_bundle?: string | null;
  traces: RawWaveformTrace[];
  samples: number[];
  value_column?: string | null;
};

export type RawWaveformColumnOption = { column: string; label: string; group?: string };

export type RawWaveformBundle = { id: string; label: string };

export type UiSettings = {
  calculated_layout: string;
  calculated_feature_options: string[];
  raw_waveform_column_options: RawWaveformColumnOption[];
  raw_waveform_signal_bundles: RawWaveformBundle[];
};

export function getUiSettings() {
  return fetchJson<UiSettings>("/api/v1/ui-settings");
}

export function getHierarchy() {
  return fetchJson<HierarchyResponse>("/api/v1/hierarchy");
}

export function getCalculatedFeatures(params: {
  asset_metadata_id: string;
  features: string[];
  range_days: number;
}) {
  const q = new URLSearchParams({
    asset_metadata_id: params.asset_metadata_id,
    features: params.features.join(","),
    range_days: String(params.range_days),
  });
  return fetchJson<CalculatedFeaturesResponse>(`/api/v1/calculated-features?${q}`);
}

export function getRawWaveform(
  asset_metadata_id: string,
  timestamp: string,
  opts?: { signal_bundle?: string; value_column?: string },
) {
  const q = new URLSearchParams();
  q.set("asset_metadata_id", asset_metadata_id);
  q.set("timestamp", timestamp);
  if (opts?.value_column) {
    q.set("value_column", opts.value_column);
  } else {
    q.set("signal_bundle", opts?.signal_bundle ?? "acceleration");
  }
  return fetchJson<RawWaveformResponse>(`/api/v1/raw-waveform?${q.toString()}`);
}
