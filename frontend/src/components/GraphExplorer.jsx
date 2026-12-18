import { useMemo, useState } from "react";
import { BookOpen, ExternalLink } from "lucide-react";

const LABEL_COLORS = {
  Biomarker: { fill: "#0284c7", badge: "bg-sky-100 text-sky-800" },
  RiskFactor: { fill: "#d97706", badge: "bg-amber-100 text-amber-900" },
  Pathway: { fill: "#7c3aed", badge: "bg-violet-100 text-violet-900" },
  Condition: { fill: "#e11d48", badge: "bg-rose-100 text-rose-900" },
  Symptom: { fill: "#ea580c", badge: "bg-orange-100 text-orange-900" },
  Guideline: { fill: "#059669", badge: "bg-emerald-100 text-emerald-900" },
  MonitoringConcept: { fill: "#0d9488", badge: "bg-teal-100 text-teal-900" }
};

export function GraphExplorer({ graphData }) {
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);

  const nodes = graphData?.nodes || [];
  const edges = graphData?.edges || [];

  const layout = useMemo(() => {
    const visibleNodes = nodes.slice(0, 28);
    const width = 760;
    const height = 400;
    const cx = width / 2;
    const cy = height / 2;
    const positions = {};

    const seeds = visibleNodes.filter((n) => n.is_seed);
    const others = visibleNodes.filter((n) => !n.is_seed);

    seeds.forEach((n, i) => {
      const angle = (2 * Math.PI * i) / Math.max(seeds.length, 1);
      const r = seeds.length === 1 ? 0 : 70;
      positions[n.id] = { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) };
    });

    others.forEach((n, i) => {
      const angle = (2 * Math.PI * i) / Math.max(others.length, 1);
      const rx = i % 2 === 0 ? 290 : 190;
      const ry = i % 2 === 0 ? 160 : 120;
      positions[n.id] = { x: cx + rx * Math.cos(angle), y: cy + ry * Math.sin(angle) };
    });

    const nodeMap = Object.fromEntries(visibleNodes.map((n) => [n.id, n]));
    const visibleEdges = edges.filter((e) => positions[e.source_id] && positions[e.target_id]);
    return { width, height, visibleNodes, visibleEdges, positions, nodeMap };
  }, [nodes, edges]);

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h4 className="text-sm font-semibold text-slate-900">
            Interactive Clinical Knowledge Graph ({graphData?.hops || 2}-Hop Discovery)
          </h4>
          <p className="text-xs text-slate-500">
            Click any relationship line or list item to inspect literature source, citation, and
            evidence confidence.
          </p>
        </div>
        <div className="text-[11px] px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-medium">
          {nodes.length} nodes · {edges.length} evidence edges ({graphData?.backend})
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {Object.entries(LABEL_COLORS).map(([lbl, cfg]) => (
          <span key={lbl} className={`text-[11px] font-medium px-2 py-0.5 rounded-full ${cfg.badge}`}>
            {lbl}
          </span>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 border border-slate-200 rounded-lg bg-slate-50 overflow-hidden">
          {layout.visibleNodes.length === 0 ? (
            <div className="h-80 flex items-center justify-center text-xs text-slate-500">
              No graph nodes matched traversal seeds.
            </div>
          ) : (
            <svg viewBox={`0 0 ${layout.width} ${layout.height}`} className="w-full h-96">
              {layout.visibleEdges.map((edge) => {
                const p1 = layout.positions[edge.source_id];
                const p2 = layout.positions[edge.target_id];
                const isSelected = selectedEdge?.id === edge.id;
                return (
                  <g
                    key={edge.id}
                    className="cursor-pointer"
                    onClick={() => {
                      setSelectedEdge(edge);
                      setSelectedNode(null);
                    }}
                  >
                    <line
                      x1={p1.x}
                      y1={p1.y}
                      x2={p2.x}
                      y2={p2.y}
                      stroke="transparent"
                      strokeWidth={12}
                    />
                    <line
                      x1={p1.x}
                      y1={p1.y}
                      x2={p2.x}
                      y2={p2.y}
                      stroke={isSelected ? "#0284c7" : "#94a3b8"}
                      strokeWidth={isSelected ? 3 : 1.5}
                      strokeOpacity={isSelected ? 1 : 0.75}
                    />
                  </g>
                );
              })}

              {layout.visibleNodes.map((node) => {
                const pos = layout.positions[node.id];
                const style = LABEL_COLORS[node.label] || { fill: "#475569" };
                const isSel = selectedNode?.id === node.id;
                return (
                  <g
                    key={node.id}
                    transform={`translate(${pos.x}, ${pos.y})`}
                    className="cursor-pointer"
                    onClick={() => {
                      setSelectedNode(node);
                      setSelectedEdge(null);
                    }}
                  >
                    <circle
                      r={node.is_seed ? 13 : 9}
                      fill={style.fill}
                      stroke={isSel ? "#0f172a" : "#ffffff"}
                      strokeWidth={isSel ? 3 : 2}
                    />
                    <text
                      y={21}
                      textAnchor="middle"
                      className="text-[9px] font-medium fill-slate-800 pointer-events-none"
                    >
                      {node.name.length > 22 ? `${node.name.slice(0, 20)}…` : node.name}
                    </text>
                  </g>
                );
              })}
            </svg>
          )}
        </div>

        <div className="border border-slate-200 rounded-lg p-3 bg-slate-50 flex flex-col max-h-96">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-800 pb-2 border-b border-slate-200">
            <BookOpen className="w-4 h-4 text-sky-600" />
            <span>Evidence & Provenance Inspector</span>
          </div>

          {selectedEdge ? (
            <div className="mt-3 space-y-2 text-xs">
              <div className="font-semibold text-sky-800">
                {layout.nodeMap[selectedEdge.source_id]?.name || selectedEdge.source_id} —[
                {selectedEdge.type}]→{" "}
                {layout.nodeMap[selectedEdge.target_id]?.name || selectedEdge.target_id}
              </div>
              <p className="text-slate-700">{selectedEdge.mechanism}</p>
              <div className="bg-white rounded border border-slate-200 p-2 space-y-1">
                <div>
                  <span className="text-slate-500">Source:</span>{" "}
                  <strong>{selectedEdge.source}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Citation:</span> {selectedEdge.citation}
                </div>
                <div>
                  <span className="text-slate-500">Evidence Level:</span>{" "}
                  {selectedEdge.evidence_level}
                </div>
                <div>
                  <span className="text-slate-500">Confidence:</span>{" "}
                  <strong>{(Number(selectedEdge.confidence) * 100).toFixed(0)}%</strong>
                </div>
              </div>
            </div>
          ) : selectedNode ? (
            <div className="mt-3 space-y-2 text-xs">
              <span
                className={`inline-block px-2 py-0.5 rounded-full font-medium ${
                  LABEL_COLORS[selectedNode.label]?.badge || "bg-slate-200"
                }`}
              >
                {selectedNode.label} ({selectedNode.id})
              </span>
              <div className="font-semibold text-slate-900 text-sm">{selectedNode.name}</div>
              <p className="text-slate-700">{selectedNode.description}</p>
              {selectedNode.feature_key && (
                <div className="text-slate-500">
                  Linked Model Feature: <code>{selectedNode.feature_key}</code>
                </div>
              )}
            </div>
          ) : (
            <div className="mt-2 flex-1 overflow-y-auto space-y-1.5 pr-1">
              {edges.slice(0, 12).map((edge) => (
                <button
                  key={edge.id}
                  type="button"
                  onClick={() => setSelectedEdge(edge)}
                  className="w-full text-left p-2 rounded bg-white border border-slate-200 hover:border-sky-400 transition-colors text-[11px]"
                >
                  <div className="font-semibold text-slate-800 flex items-center justify-between gap-1">
                    <span className="truncate">{edge.type}</span>
                    <span className="text-sky-700 shrink-0">
                      {(Number(edge.confidence) * 100).toFixed(0)}%
                    </span>
                  </div>
                  <div className="text-slate-600 truncate">
                    {edge.source} · {edge.citation}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
