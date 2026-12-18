import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";

export function ShapChart({ title, contributions = [] }) {
  const data = contributions.slice(0, 8).map((c) => ({
    name: c.label,
    shap: c.shap_value,
    value: c.value
  }));

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4">
      <div className="flex items-center justify-between mb-3">
        <h4 className="text-sm font-semibold text-slate-900">{title}</h4>
        <span className="text-[11px] text-slate-500">SHAP log-odds contribution</span>
      </div>
      {data.length === 0 ? (
        <div className="text-xs text-slate-500 py-8 text-center">No attribution data.</div>
      ) : (
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data}
              layout="vertical"
              margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" tick={{ fontSize: 11 }} />
              <YAxis
                dataKey="name"
                type="category"
                width={150}
                tick={{ fontSize: 11, fill: "#334155" }}
              />
              <ReferenceLine x={0} stroke="#64748b" />
              <Tooltip
                formatter={(val, _, item) => [
                  `${Number(val) >= 0 ? "+" : ""}${val} (val: ${item.payload.value ?? "missing"})`,
                  "SHAP"
                ]}
              />
              <Bar dataKey="shap" radius={[4, 4, 4, 4]}>
                {data.map((entry, idx) => (
                  <Cell key={idx} fill={entry.shap >= 0 ? "#e11d48" : "#059669"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      <div className="mt-2 flex items-center gap-4 text-[11px] text-slate-600">
        <span className="inline-flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-sm bg-rose-600 inline-block" /> Increases risk
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-sm bg-emerald-600 inline-block" /> Lowers risk
        </span>
      </div>
    </div>
  );
}
