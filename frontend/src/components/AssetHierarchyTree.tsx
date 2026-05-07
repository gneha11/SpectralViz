import { useEffect, useState } from "react";
import type { HierarchyNode } from "../api/client";
import { getHierarchy } from "../api/client";

type Props = {
  onSelectSensor: (assetMetadataId: string) => void;
  selectedId: string | null;
};

function TreeNodeView({
  node,
  depth,
  selectedId,
  onSelect,
}: {
  node: HierarchyNode;
  depth: number;
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const [open, setOpen] = useState(depth < 3);
  const isSensor = node.node_type.toLowerCase() === "sensor";
  const key = node.asset_metadata_id ?? node.id;
  const selected = selectedId === key;

  return (
    <div style={{ marginLeft: depth * 12 }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 6,
          padding: "2px 0",
          cursor: isSensor ? "pointer" : "default",
          background: selected ? "#dbeafe" : "transparent",
          borderRadius: 4,
        }}
      >
        {node.children.length > 0 && (
          <button
            type="button"
            aria-label={open ? "Collapse" : "Expand"}
            onClick={() => setOpen(!open)}
            style={{
              border: "1px solid #ccc",
              width: 22,
              height: 22,
              padding: 0,
              lineHeight: "20px",
              cursor: "pointer",
              background: "#fff",
            }}
          >
            {open ? "−" : "+"}
          </button>
        )}
        {node.children.length === 0 && <span style={{ width: 22 }} />}
        <span
          role={isSensor ? "button" : undefined}
          tabIndex={isSensor ? 0 : undefined}
          onClick={() => {
            if (isSensor && node.asset_metadata_id) {
              onSelect(node.asset_metadata_id);
            }
          }}
          onKeyDown={(e) => {
            if (isSensor && (e.key === "Enter" || e.key === " ") && node.asset_metadata_id) {
              e.preventDefault();
              onSelect(node.asset_metadata_id!);
            }
          }}
        >
          <strong>{node.node_type}</strong>: {node.label}
        </span>
      </div>
      {open &&
        node.children.map((ch) => (
          <TreeNodeView
            key={ch.id}
            node={ch}
            depth={depth + 1}
            selectedId={selectedId}
            onSelect={onSelect}
          />
        ))}
    </div>
  );
}

export function AssetHierarchyTree({ onSelectSensor, selectedId }: Props) {
  const [roots, setRoots] = useState<HierarchyNode[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    getHierarchy()
      .then((r) => setRoots(r.roots))
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (error) {
    return <div style={{ color: "#b91c1c" }}>Hierarchy error: {error}</div>;
  }

  if (loading) {
    return <p style={{ color: "#71717a", margin: 0 }}>Loading hierarchy…</p>;
  }

  if (roots.length === 0) {
    return (
      <p style={{ color: "#71717a", margin: 0, fontSize: 13 }}>
        No hierarchy rows returned. Check <code>SQL.hierarchy</code> matches your table columns, Fabric connectivity,
        and that the hierarchy table has non-null <code>sensorId</code> (or your configured join column).
      </p>
    );
  }

  return (
    <div style={{ overflow: "auto", maxHeight: "70vh" }}>
      {roots.map((n) => (
        <TreeNodeView
          key={n.id}
          node={n}
          depth={0}
          selectedId={selectedId}
          onSelect={onSelectSensor}
        />
      ))}
    </div>
  );
}
