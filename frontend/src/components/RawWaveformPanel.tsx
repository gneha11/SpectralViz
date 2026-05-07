import { useEffect, useMemo, useState } from "react";
import {
  Brush,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { RawWaveformBundle, RawWaveformTrace } from "../api/client";
import { getRawWaveform } from "../api/client";

const STROKES = ["#2563eb", "#16a34a", "#ca8a04"];

function defaultBundleId(bundles: RawWaveformBundle[]): string {
  const accel = bundles.find((b) => b.id === "acceleration");
  if (accel) {
    return accel.id;
  }
  return bundles[0]?.id ?? "acceleration";
}

function formatYAxisTick5(v: number | string): string {
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? n.toFixed(5) : String(v);
}

function formatRelTick(v: number): string {
  if (!Number.isFinite(v)) {
    return String(v);
  }
  const abs = Math.abs(v);
  if (abs >= 1e6) {
    return `${(v / 1e6).toFixed(3)}e6`;
  }
  if (abs >= 1e3) {
    return `${(v / 1e3).toFixed(3)}k`;
  }
  if (abs >= 100) {
    return v.toFixed(2);
  }
  if (abs >= 1) {
    return v.toFixed(3);
  }
  return v.toFixed(6);
}

type RelMeta = { times: number[]; column: string };

type Props = {
  assetMetadataId: string;
  timestamp: string | null;
  signalBundles: RawWaveformBundle[];
  onClear?: () => void;
};

export function RawWaveformPanel({ assetMetadataId, timestamp, signalBundles, onClear }: Props) {
  const [selectedBundle, setSelectedBundle] = useState("");
  const [traces, setTraces] = useState<RawWaveformTrace[]>([]);
  const [relMeta, setRelMeta] = useState<RelMeta>({ times: [], column: "" });
  const [signalBundleUsed, setSignalBundleUsed] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [viewLo, setViewLo] = useState(0);
  const [viewHi, setViewHi] = useState(0);

  useEffect(() => {
    if (!assetMetadataId || !timestamp) {
      return;
    }
    const preferred = defaultBundleId(signalBundles);
    setSelectedBundle((prev) => {
      if (prev && signalBundles.some((b) => b.id === prev)) {
        return prev;
      }
      return preferred;
    });
  }, [assetMetadataId, timestamp, signalBundles]);

  useEffect(() => {
    if (!assetMetadataId || !timestamp) {
      setTraces([]);
      setRelMeta({ times: [], column: "" });
      setErr(null);
      setSignalBundleUsed(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setErr(null);
    const bundle = selectedBundle.trim() || defaultBundleId(signalBundles);
    getRawWaveform(assetMetadataId, timestamp, { signal_bundle: bundle })
      .then((r) => {
        const list = r.traces?.length
          ? r.traces
          : r.samples?.length
            ? [{ column: r.value_column ?? "y", label: "Signal", samples: r.samples }]
            : [];
        setTraces(list);
        setRelMeta({
          times: r.relative_sample_times ?? [],
          column: (r.relative_time_column ?? "").trim(),
        });
        setSignalBundleUsed(r.signal_bundle ?? (list.length > 1 ? bundle : null));
      })
      .catch((e: Error) => {
        setErr(e.message);
        setTraces([]);
        setRelMeta({ times: [], column: "" });
        setSignalBundleUsed(null);
      })
      .finally(() => setLoading(false));
  }, [assetMetadataId, timestamp, selectedBundle, signalBundles]);

  const chartData = useMemo(() => {
    const len = traces.length ? Math.max(...traces.map((t) => t.samples.length)) : 0;
    const times = relMeta.times;
    const useRel = times.length === len && len > 0;
    return Array.from({ length: len }, (_, i) => {
      const row: Record<string, number | string> = {
        i,
        rel: useRel ? (times[i] as number) : i,
      };
      for (const tr of traces) {
        row[tr.column] = tr.samples[i] as number;
      }
      return row;
    });
  }, [traces, relMeta.times]);

  const useRelAxis = useMemo(() => {
    const len = chartData.length;
    return relMeta.times.length === len && len > 0;
  }, [chartData.length, relMeta.times]);

  const xAxisKey = useRelAxis ? "rel" : "i";
  const xAxisLabel = useRelAxis ? relMeta.column || "time" : "Sample #";

  const maxLen = chartData.length;

  useEffect(() => {
    if (maxLen <= 0) {
      return;
    }
    setViewLo(0);
    setViewHi(maxLen - 1);
  }, [maxLen, timestamp]);

  const visibleChartData = useMemo(() => {
    if (maxLen === 0) {
      return [];
    }
    const lo = Math.max(0, Math.min(viewLo, maxLen - 1));
    const hi = Math.max(lo, Math.min(viewHi, maxLen - 1));
    return chartData.slice(lo, hi + 1);
  }, [chartData, maxLen, viewLo, viewHi]);

  const yDomain = useMemo((): [number, number] | undefined => {
    if (!visibleChartData.length || !traces.length) {
      return undefined;
    }
    let mn = Infinity;
    let mx = -Infinity;
    for (const row of visibleChartData) {
      for (const tr of traces) {
        const v = row[tr.column];
        if (typeof v === "number" && Number.isFinite(v)) {
          mn = Math.min(mn, v);
          mx = Math.max(mx, v);
        }
      }
    }
    if (!Number.isFinite(mn) || !Number.isFinite(mx)) {
      return undefined;
    }
    const pad = Math.max(1e-9, (mx - mn) * 0.08);
    return [mn - pad, mx + pad];
  }, [visibleChartData, traces]);

  const resetZoom = () => {
    if (maxLen <= 0) {
      return;
    }
    setViewLo(0);
    setViewHi(maxLen - 1);
  };

  const lo = maxLen > 0 ? Math.max(0, Math.min(viewLo, maxLen - 1)) : 0;
  const hi = maxLen > 0 ? Math.max(lo, Math.min(viewHi, maxLen - 1)) : 0;
  const currentSpan = maxLen > 0 ? hi - lo + 1 : 0;
  const atFullZoom = maxLen > 0 && lo === 0 && hi === maxLen - 1;

  const onBrushChange = (e: { startIndex?: number; endIndex?: number }) => {
    if (e?.startIndex != null && e?.endIndex != null) {
      setViewLo(e.startIndex);
      setViewHi(e.endIndex);
    }
  };

  const bundleLabel = signalBundles.find((b) => b.id === (signalBundleUsed ?? selectedBundle))?.label;
  const showBundlePicker = signalBundles.length > 1 && Boolean(timestamp);
  const navLineKey = traces[0]?.column;

  return (
    <section
      aria-label="Raw waveform"
      style={{
        border: "1px solid #e4e4e7",
        borderRadius: 8,
        padding: 16,
        background: "#fafafa",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 8,
          marginBottom: 12,
        }}
      >
        <h2 style={{ margin: 0, fontSize: 16 }}>
          Raw waveform
          {timestamp ? (
            <span style={{ fontWeight: 400, color: "#52525b", fontSize: 14 }}> @ {timestamp}</span>
          ) : null}
          {bundleLabel && timestamp ? (
            <span style={{ fontWeight: 400, color: "#52525b", fontSize: 14 }}> — {bundleLabel}</span>
          ) : null}
        </h2>
        {timestamp && onClear ? (
          <button type="button" onClick={onClear}>
            Clear selection
          </button>
        ) : null}
      </div>

      {!timestamp && (
        <p style={{ margin: 0, color: "#71717a", fontSize: 14 }}>
          Click a black dot on the chart above to load raw samples for that instant. Changing the selection updates this
          panel in place.
        </p>
      )}

      {timestamp && showBundlePicker && (
        <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 14, marginBottom: 12 }}>
          <span style={{ fontWeight: 600 }}>Physical quantity</span>
          <select
            value={selectedBundle}
            onChange={(e) => setSelectedBundle(e.target.value)}
            style={{ minWidth: 280, padding: "6px 8px" }}
          >
            {signalBundles.map((b) => (
              <option key={b.id} value={b.id}>
                {b.label}
              </option>
            ))}
          </select>
        </label>
      )}

      {timestamp && loading && <p style={{ margin: 0, color: "#71717a" }}>Loading samples…</p>}
      {timestamp && err && <p style={{ margin: 0, color: "#b91c1c" }}>{err}</p>}
      {timestamp && !loading && !err && traces.length > 0 && navLineKey && (
        <>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              flexWrap: "wrap",
              marginBottom: 8,
            }}
          >
            <button type="button" onClick={resetZoom} disabled={atFullZoom}>
              Reset zoom
            </button>
            {maxLen > 0 ? (
              <span style={{ fontSize: 12, color: "#71717a" }}>
                {useRelAxis ? (
                  <>
                    Window: {formatRelTick(chartData[lo]?.rel as number)} → {formatRelTick(chartData[hi]?.rel as number)}{" "}
                    ({currentSpan.toLocaleString()} samples)
                  </>
                ) : (
                  <>
                    Indices {lo}–{hi} ({currentSpan.toLocaleString()} of {maxLen.toLocaleString()} samples)
                  </>
                )}
              </span>
            ) : null}
          </div>

          <div style={{ width: "100%", minHeight: 320 }}>
            <ResponsiveContainer width="100%" height={360}>
              <LineChart data={visibleChartData} margin={{ top: 8, right: 16, left: 8, bottom: 24 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  type="number"
                  dataKey={xAxisKey}
                  domain={["dataMin", "dataMax"]}
                  tickFormatter={useRelAxis ? formatRelTick : (v) => String(v)}
                  minTickGap={16}
                  label={{ value: xAxisLabel, position: "insideBottom", offset: -18 }}
                />
                <YAxis
                  domain={yDomain ?? ["auto", "auto"]}
                  allowDataOverflow
                  tickFormatter={formatYAxisTick5}
                  width={80}
                />
                <Tooltip
                  labelFormatter={(v) => (useRelAxis ? `${xAxisLabel}: ${formatRelTick(Number(v))}` : `Sample: ${v}`)}
                  formatter={(v: number, name: string) => [typeof v === "number" ? v.toFixed(5) : v, name]}
                />
                <Legend />
                {traces.map((tr, idx) => (
                  <Line
                    key={tr.column}
                    type="monotone"
                    dataKey={tr.column}
                    name={tr.label}
                    stroke={STROKES[idx % STROKES.length]}
                    dot={false}
                    strokeWidth={1}
                    connectNulls
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>

          <p style={{ margin: "8px 0 4px", fontSize: 12, color: "#64748b" }}>
            Drag the shaded window on the strip below to choose the time range (zoom).
          </p>
          <ResponsiveContainer width="100%" height={88}>
            <LineChart data={chartData} margin={{ top: 4, right: 16, left: 8, bottom: 2 }}>
              <XAxis
                dataKey={xAxisKey}
                tick={{ fontSize: 10 }}
                tickFormatter={useRelAxis ? formatRelTick : (v) => String(v)}
                minTickGap={24}
                height={22}
              />
              <YAxis hide width={0} />
              <Line
                type="monotone"
                dataKey={navLineKey}
                stroke="#94a3b8"
                dot={false}
                strokeWidth={1}
                isAnimationActive={false}
                connectNulls
              />
              <Brush
                dataKey={navLineKey}
                height={22}
                stroke="#475569"
                fill="#cbd5e1"
                travellerWidth={8}
                startIndex={viewLo}
                endIndex={viewHi}
                onChange={onBrushChange}
              />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}
      {timestamp && !loading && !err && traces.length === 0 && (
        <p style={{ margin: 0, color: "#71717a" }}>No samples returned.</p>
      )}
      {timestamp && !loading && !err && traces.length > 0 && (
        <p style={{ margin: "12px 0 0", color: "#52525b", fontSize: 12 }}>
          {maxLen.toLocaleString()} samples × {traces.length} {traces.length === 1 ? "series" : "axes"} (
          {traces.map((t) => t.column).join(", ")})
        </p>
      )}
    </section>
  );
}
