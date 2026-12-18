import { useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

export function CounterfactualChart({ counterfactualData, title }) {
  const sweeps = counterfactualData?.sweeps || [];
  const [selectedIdx, setSelectedIdx] = useState(0);
  const active = sweeps[selectedIdx] || sweeps[0];

  if (!active) {
    return null;
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <h4 className="text-sm font-semibold text-slate-900">{title}</h4>
        <div className="flex flex-wrap gap-1">
          {sweeps.map((sw, idx) => (
            <button
              key={sw.feature}
              type="button"
              onClick={() => setSelectedIdx(idx)}
              className={`px-2.5 py-1 rounded-md text-xs font-medium border ${
                idx === selectedIdx
                  ? "bg-sky-600 text-white border-sky-600"
                  : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
              }`}
            >
              {sw.label.split("(")[0].trim()}
            </button>
          ))}
        </div>
      </div>

      <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-2.5 py-1.5 mb-3">
        {counterfactualData.notice}
      </p>

      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={active.points} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis
              dataKey="value"
              tick={{ fontSize: 11 }}
              label={{ value: active.label, position: "insideBottom", offset: -4, fontSize: 11 }}
            />
            <YAxis
              domain={[0, 1]}
              tickFormatter={(v) => `${Math.round(v * 100)}%`}
              tick={{ fontSize: 11 }}
            />
            <Tooltip
              formatter={(v) => [`${(Number(v) * 100).toFixed(1)}%`, "Model Probability"]}
              labelFormatter={(l) => `${active.label}: ${l}`}
            />
            <ReferenceLine y={0.3} stroke="#d97706" strokeDasharray="4 4" />
            <ReferenceLine y={0.65} stroke="#e11d48" strokeDasharray="4 4" />
            <Line
              type="monotone"
              dataKey="predicted_probability"
              stroke="#0284c7"
              strokeWidth={2.5}
              dot={{ r: 3 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-600">
        <span>
          Current value: <strong>{active.current_value ?? "N/A"}</strong> {active.unit}
        </span>
        <span>
          Baseline probability:{" "}
          <strong>{(active.baseline_probability * 100).toFixed(1)}%</strong>
        </span>
        <span>
          Lowest along sweep:{" "}
          <strong>{(active.min_observed_probability * 100).toFixed(1)}%</strong> at{" "}
          {active.min_observed_value} {active.unit}
        </span>
      </div>
    </div>
  );
}
