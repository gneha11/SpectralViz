import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { FeatureSeries, RawWaveformBundle } from "../api/client";
import { getCalculatedFeatures } from "../api/client";
import { RawWaveformPanel } from "./RawWaveformPanel";

const RANGES = [7, 30, 60, 90] as const;

const MS_PER_DAY = 24 * 60 * 60 * 1000;

function formatAxisTick(ms: number): string {
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(ms);
}

function formatYAxisTick5(v: number | string): string {
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? n.toFixed(5) : String(v);
}

function formatTooltipLabel(ms: number): string {
  return new Intl.DateTimeFormat(undefined, {
    weekday: "short",
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
    timeZoneName: "short",
  }).format(ms);
}

type ChartRow = {
  /** ISO string from API (for raw drill-down) */
  ts: string;
  /** Unix ms for Recharts X */
  t: number;
  has_raw: boolean;
  [metric: string]: string | number | boolean | undefined;
};

function mergeForChart(series: FeatureSeries[]): ChartRow[] {
  const map = new Map<number, ChartRow>();
  for (const s of series) {
    for (const p of s.points) {
      const raw = p.ts as string;
      const t = Date.parse(raw);
      if (Number.isNaN(t)) {
        continue;
      }
      let row = map.get(t);
      if (!row) {
        row = { ts: raw, t, has_raw: false };
        map.set(t, row);
      }
      row[s.feature] = p.value;
      row.has_raw = row.has_raw || p.has_raw;
    }
  }
  return Array.from(map.values()).sort((a, b) => a.t - b.t);
}

type Props = {
  assetMetadataId: string | null;
  /** From config wide_feature_allowlist when layout is wide; drives checkboxes. */
  featureOptions: string[];
  calculatedLayout: string;
  /** Tri-axis raw modes for drill-down (from /api/v1/ui-settings). */
  rawWaveformSignalBundles: RawWaveformBundle[];
};

export function CalculatedFeaturesChart({
  assetMetadataId,
  featureOptions,
  calculatedLayout,
  rawWaveformSignalBundles,
}: Props) {
  const usePicklist = featureOptions.length > 0;
  const [featureText, setFeatureText] = useState("rmsHoriz_g,peakHoriz_g");
  const [selectedFeatures, setSelectedFeatures] = useState<string[]>([]);
  const [rangeDays, setRangeDays] = useState<number>(7);
  const [series, setSeries] = useState<FeatureSeries[]>([]);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [selectedRawTs, setSelectedRawTs] = useState<string | null>(null);

  const selectRawTimestamp = useCallback((ts: string) => {
    setSelectedRawTs(ts);
  }, []);

  const clearRawSelection = useCallback(() => {
    setSelectedRawTs(null);
  }, []);

  useEffect(() => {
    if (featureOptions.length === 0) {
      return;
    }
    setSelectedFeatures((prev) => {
      const allowed = new Set(featureOptions);
      if (prev.length === 0) {
        return featureOptions.slice(0, Math.min(3, featureOptions.length));
      }
      const kept = prev.filter((f) => allowed.has(f));
      return kept.length > 0 ? kept : featureOptions.slice(0, Math.min(3, featureOptions.length));
    });
  }, [featureOptions]);

  const effectiveFeatures = useMemo(() => {
    if (usePicklist) {
      return selectedFeatures;
    }
    return featureText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
  }, [usePicklist, selectedFeatures, featureText]);

  const xDomain = useMemo((): [number, number] => {
    const end = Date.now();
    const start = end - rangeDays * MS_PER_DAY;
    return [start, end];
  }, [rangeDays]);

  useEffect(() => {
    if (!assetMetadataId) {
      setSeries([]);
      return;
    }
    const feats = usePicklist
      ? selectedFeatures
      : featureText
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);
    if (feats.length === 0) {
      setErr(usePicklist ? "Select at least one feature below." : "Enter at least one feature name.");
      setSeries([]);
      return;
    }
    setLoading(true);
    setErr(null);
    getCalculatedFeatures({
      asset_metadata_id: assetMetadataId,
      features: feats,
      range_days: rangeDays,
    })
      .then((r) => setSeries(r.series))
      .catch((e: Error) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [assetMetadataId, usePicklist, selectedFeatures, featureText, rangeDays]);

  useEffect(() => {
    setSelectedRawTs(null);
  }, [assetMetadataId]);

  const chartData = useMemo(() => mergeForChart(series), [series]);
  const featureNames = useMemo(() => {
    const ks = new Set<string>();
    for (const row of chartData) {
      Object.keys(row).forEach((k) => {
        if (k !== "ts" && k !== "t" && k !== "has_raw") {
          ks.add(k);
        }
      });
    }
    return Array.from(ks);
  }, [chartData]);

  const colors = ["#2563eb", "#16a34a", "#ca8a04", "#9333ea"];

  const rawAvailabilityDot = useCallback(
    (props: { cx?: number; cy?: number; payload?: { ts?: string; has_raw?: boolean } }) => {
      const { cx = 0, cy = 0, payload } = props;
      if (!payload?.has_raw) {
        return <circle cx={cx} cy={cy} r={0} />;
      }
      const isSelected = Boolean(selectedRawTs && payload.ts === selectedRawTs);
      return (
        <circle
          cx={cx}
          cy={cy}
          r={isSelected ? 6 : 4.5}
          fill={isSelected ? "#2563eb" : "#0a0a0a"}
          stroke={isSelected ? "#ffffff" : "#fafafa"}
          strokeWidth={isSelected ? 2 : 1.5}
          style={{ cursor: "pointer" }}
          onClick={() => payload.ts && selectRawTimestamp(payload.ts)}
        />
      );
    },
    [selectRawTimestamp, selectedRawTs],
  );

  const toggleFeature = (name: string, checked: boolean) => {
    setSelectedFeatures((prev) => {
      if (checked) {
        return prev.includes(name) ? prev : [...prev, name];
      }
      return prev.filter((x) => x !== name);
    });
  };

  const refresh = () => {
    if (!assetMetadataId) {
      return;
    }
    if (effectiveFeatures.length === 0) {
      setErr(usePicklist ? "Select at least one feature below." : "Enter at least one feature name.");
      return;
    }
    setLoading(true);
    setErr(null);
    getCalculatedFeatures({
      asset_metadata_id: assetMetadataId,
      features: effectiveFeatures,
      range_days: rangeDays,
    })
      .then((r) => setSeries(r.series))
      .catch((e: Error) => setErr(e.message))
      .finally(() => setLoading(false));
  };

  if (!assetMetadataId) {
    return <p style={{ color: "#71717a" }}>Select a sensor in the tree to load calculated features.</p>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "flex-start" }}>
        {usePicklist ? (
          <fieldset
            style={{
              margin: 0,
              border: "1px solid #e4e4e7",
              borderRadius: 6,
              padding: "10px 12px",
              minWidth: 240,
            }}
          >
            <legend style={{ fontSize: 13, padding: "0 4px" }}>Features ({calculatedLayout})</legend>
            <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 200, overflowY: "auto" }}>
              {featureOptions.map((f) => (
                <label
                  key={f}
                  style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer", fontSize: 13 }}
                >
                  <input
                    type="checkbox"
                    checked={selectedFeatures.includes(f)}
                    onChange={(e) => toggleFeature(f, e.target.checked)}
                  />
                  <span style={{ fontFamily: "ui-monospace, monospace" }}>{f}</span>
                </label>
              ))}
            </div>
          </fieldset>
        ) : (
          <label>
            Features (comma-separated metric column names){" "}
            <input
              value={featureText}
              onChange={(e) => setFeatureText(e.target.value)}
              style={{ minWidth: 280 }}
              placeholder="e.g. rmsHoriz_g, peakHoriz_g"
            />
          </label>
        )}
        <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
          <label style={{ display: "flex", alignItems: "center", gap: 8, margin: 0, whiteSpace: "nowrap" }}>
            <span style={{ fontSize: 14 }}>Range</span>
            <select
              value={rangeDays}
              onChange={(e) => setRangeDays(Number(e.target.value))}
              style={{ minWidth: 140 }}
            >
              {RANGES.map((d) => (
                <option key={d} value={d}>
                  Last {d} days
                </option>
              ))}
            </select>
          </label>
          <button type="button" onClick={() => refresh()} disabled={loading}>
            {loading ? "Loading…" : "Refresh"}
          </button>
        </div>
      </div>
      {!usePicklist && calculatedLayout === "wide" && (
        <p style={{ margin: 0, fontSize: 12, color: "#b45309" }}>
          Wide layout is configured, but <code>wide_feature_allowlist</code> is empty in config. Add metric column names
          there to enable the checkbox list, or type column names above.
        </p>
      )}
      {err && <div style={{ color: "#b91c1c" }}>{err}</div>}
      {chartData.length === 0 && !loading && <p style={{ color: "#71717a" }}>No data in range.</p>}
      {chartData.length > 0 && (
        <div style={{ width: "100%", height: 400 }}>
          <ResponsiveContainer>
            <LineChart data={chartData} margin={{ top: 8, right: 16, left: 8, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis
                type="number"
                dataKey="t"
                domain={xDomain}
                scale="time"
                tickFormatter={formatAxisTick}
                minTickGap={28}
                angle={-35}
                textAnchor="end"
                height={70}
              />
              <YAxis tickFormatter={formatYAxisTick5} width={72} />
              <Tooltip
                labelFormatter={(label) => {
                  const ms = typeof label === "number" ? label : Number(label);
                  return Number.isFinite(ms) ? formatTooltipLabel(ms) : String(label);
                }}
                formatter={(value: number | string, name: string) => {
                  if (typeof value === "number" && Number.isFinite(value)) {
                    const s = value.toFixed(6);
                    return [s.replace(/\.?0+$/, "") || "0", name];
                  }
                  return [value, name];
                }}
              />
              <Legend />
              {featureNames.map((f, i) => (
                <Line
                  key={f}
                  type="monotone"
                  dataKey={f}
                  stroke={colors[i % colors.length]}
                  dot={rawAvailabilityDot}
                  activeDot={false}
                  connectNulls
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
      {chartData.length > 0 && (
        <RawWaveformPanel
          assetMetadataId={assetMetadataId}
          timestamp={selectedRawTs}
          signalBundles={rawWaveformSignalBundles}
          onClear={clearRawSelection}
        />
      )}
      <p style={{ margin: 0, fontSize: 12, color: "#52525b" }}>
        {chartData.length > 0
          ? `X-axis shows the full selected window (last ${rangeDays} days). Fewer points just means sparse rows in the lakehouse for this sensor. `
          : ""}
        Black dots mark raw availability; the selected point turns blue. Move along the line for the tooltip; click a
        dot to show the raw waveform in the panel above. There, drag the grey window on the lower strip to zoom the
        time range; the X axis uses the raw table time column when the API provides it.
      </p>
    </div>
  );
}
