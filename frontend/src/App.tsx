import { useEffect, useState } from "react";
import type { UiSettings } from "./api/client";
import { getUiSettings } from "./api/client";
import { AssetHierarchyTree } from "./components/AssetHierarchyTree";
import { CalculatedFeaturesChart } from "./components/CalculatedFeaturesChart";

export function App() {
  const [selectedSensor, setSelectedSensor] = useState<string | null>(null);
  const [ui, setUi] = useState<UiSettings | null>(null);

  useEffect(() => {
    getUiSettings()
      .then(setUi)
      .catch(() =>
        setUi({
          calculated_layout: "long",
          calculated_feature_options: [],
          raw_waveform_column_options: [],
          raw_waveform_signal_bundles: [{ id: "acceleration", label: "Acceleration (g)" }],
        }),
      );
  }, []);

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header
        style={{
          padding: "12px 20px",
          background: "#18181b",
          color: "#fafafa",
          fontWeight: 600,
        }}
      >
        SpectralViz — Lakehouse waveform explorer
      </header>
      <div style={{ display: "flex", flex: 1, minHeight: 0 }}>
        <aside
          style={{
            width: 400,
            flexShrink: 0,
            borderRight: "1px solid #e4e4e7",
            padding: 16,
            background: "#fff",
          }}
        >
          <h2 style={{ marginTop: 0, fontSize: 16 }}>Asset hierarchy</h2>
          <AssetHierarchyTree onSelectSensor={setSelectedSensor} selectedId={selectedSensor} />
        </aside>
        <main style={{ flex: 1, padding: 16, overflow: "auto" }}>
          <h2 style={{ marginTop: 0, fontSize: 16 }}>Calculated features</h2>
          {ui === null ? (
            <p style={{ color: "#71717a" }}>Loading settings…</p>
          ) : (
            <CalculatedFeaturesChart
              assetMetadataId={selectedSensor}
              featureOptions={ui.calculated_feature_options}
              calculatedLayout={ui.calculated_layout}
              rawWaveformSignalBundles={ui.raw_waveform_signal_bundles ?? []}
            />
          )}
        </main>
      </div>
    </div>
  );
}
