import { useEffect, useState } from "react";
import { Scale } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { useI18n } from "../hooks/useI18n";

function SubgroupTable({ title, axisData }) {
  const groups = Object.entries(axisData?.by_group || {});
  return (
    <div className="mg-card p-5 space-y-3 border-t-4 border-t-fuchsia-500">
      <h2 className="text-sm font-bold text-slate-900">{title}</h2>
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left border border-slate-200 rounded-lg overflow-hidden">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="p-2 border-b">Subgroup</th>
              <th className="p-2 border-b">n</th>
              <th className="p-2 border-b">Sensitivity (95% CI)</th>
              <th className="p-2 border-b">Specificity (95% CI)</th>
              <th className="p-2 border-b">FNR</th>
              <th className="p-2 border-b">FPR</th>
              <th className="p-2 border-b">Precision</th>
              <th className="p-2 border-b">ECE</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {groups.map(([grp, vals]) => {
              const sensCi = vals.confidence_intervals_95?.sensitivity || {};
              const specCi = vals.confidence_intervals_95?.specificity || {};
              return (
                <tr key={grp} className="hover:bg-fuchsia-50/30">
                  <td className="p-2 font-semibold">
                    {grp}
                    {vals.small_sample_warning && (
                      <span className="ml-1 text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-900">
                        n&lt;30
                      </span>
                    )}
                  </td>
                  <td className="p-2">{vals.count}</td>
                  <td className="p-2 text-emerald-700 font-semibold">
                    {(vals.recall * 100).toFixed(1)}%{" "}
                    {sensCi.lower != null &&
                      `(${(sensCi.lower * 100).toFixed(0)}–${(sensCi.upper * 100).toFixed(0)}%)`}
                  </td>
                  <td className="p-2 text-sky-700 font-semibold">
                    {vals.specificity != null ? `${(vals.specificity * 100).toFixed(1)}%` : "N/A"}{" "}
                    {specCi.lower != null &&
                      `(${(specCi.lower * 100).toFixed(0)}–${(specCi.upper * 100).toFixed(0)}%)`}
                  </td>
                  <td className="p-2 text-rose-700 font-semibold">
                    {(vals.false_negative_rate * 100).toFixed(1)}%
                  </td>
                  <td className="p-2">
                    {vals.false_positive_rate != null
                      ? `${(vals.false_positive_rate * 100).toFixed(1)}%`
                      : "N/A"}
                  </td>
                  <td className="p-2">{(vals.precision * 100).toFixed(1)}%</td>
                  <td className="p-2">{vals.calibration_ece}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function FairnessPage() {
  const { t } = useI18n();
  const [report, setReport] = useState(null);
  const [models, setModels] = useState([]);
  const [drift, setDrift] = useState(null);
  const [disease, setDisease] = useState("cardiovascular");
  const [error, setError] = useState("");

  useEffect(() => {
    api.fairnessReport().then(setReport).catch((err) => setError(err.message));
    api.listModelVersions().then(setModels).catch(() => {});
    api.fairnessDrift().then(setDrift).catch(() => {});
  }, []);

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-4 text-sm">
        Failed to load evaluation report: {error}
      </div>
    );
  }
  if (!report) {
    return <div className="text-sm text-slate-500 py-10">Loading Fairlearn audit & metrics...</div>;
  }

  const active = report.models[disease];
  const m = active.metrics;
  const cm = m.confusion_matrix.matrix;

  const sexChart = Object.entries(active.fairness.by_sex.by_group).map(([group, vals]) => ({
    group,
    Sensitivity: Number((vals.recall * 100).toFixed(1)),
    "False Negative Rate": Number((vals.false_negative_rate * 100).toFixed(1)),
    "False Positive Rate": Number(((vals.false_positive_rate || 0) * 100).toFixed(1))
  }));

  const ageChart = Object.entries(active.fairness.by_age_band.by_group).map(([group, vals]) => ({
    group,
    Sensitivity: Number((vals.recall * 100).toFixed(1)),
    "False Negative Rate": Number((vals.false_negative_rate * 100).toFixed(1)),
    "False Positive Rate": Number(((vals.false_positive_rate || 0) * 100).toFixed(1))
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("fairnessTitle")}
        subtitle={t("fairnessSubtitle")}
        icon={Scale}
        theme="violet"
        actions={
          <div className="flex gap-2 text-xs">
            {["cardiovascular", "diabetes"].map((key) => (
              <button
                key={key}
                type="button"
                onClick={() => setDisease(key)}
                className={`px-4 py-2 rounded-xl font-bold capitalize transition-all ${
                  disease === key
                    ? "bg-white text-violet-700 shadow-sm"
                    : "bg-white/15 text-white border border-white/25"
                }`}
              >
                {key} Model
              </button>
            ))}
          </div>
        }
      />

      {active.fairness.bias_disclaimer && (
        <div className="bg-gradient-to-r from-violet-50 to-fuchsia-50 border border-violet-200 rounded-2xl p-3.5 text-xs text-violet-950 font-medium">
          {active.fairness.bias_disclaimer}
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        <StatCard label="AUROC" value={m.auroc.toFixed(3)} tone="sky" />
        <StatCard label="AUPRC" value={m.auprc != null ? m.auprc.toFixed(3) : "N/A"} tone="indigo" />
        <StatCard label="Sensitivity" value={`${(m.recall * 100).toFixed(1)}%`} tone="emerald" />
        <StatCard
          label="Specificity"
          value={m.specificity != null ? `${(m.specificity * 100).toFixed(1)}%` : "N/A"}
          tone="sky"
        />
        <StatCard label="Precision" value={`${(m.precision * 100).toFixed(1)}%`} tone="violet" />
        <StatCard label="F1 Score" value={m.f1.toFixed(3)} tone="emerald" />
        <StatCard label="Calib ECE" value={m.calibration_ece.toFixed(4)} tone="amber" />
        <StatCard
          label="MAPIE 90%"
          value={`${(m.conformal_empirical_coverage * 100).toFixed(1)}%`}
          tone="rose"
        />
      </div>

      {(active.fairness.fairness_alerts?.length > 0 ||
        active.fairness.small_sample_warnings?.length > 0) && (
        <div className="bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-200 rounded-2xl p-4 space-y-1 text-xs text-amber-950">
          <div className="font-bold">Subgroup Disparity & Sample-Size Warnings:</div>
          {active.fairness.fairness_alerts?.map((al, i) => (
            <div key={`fa-${i}`}>• {al}</div>
          ))}
          {active.fairness.small_sample_warnings?.map((sw, i) => (
            <div key={`sw-${i}`}>• {sw}</div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SubgroupTable title="Subgroup Parity — Biological Sex" axisData={active.fairness.by_sex} />
        <SubgroupTable title="Subgroup Parity — Age Band" axisData={active.fairness.by_age_band} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="mg-card p-5">
          <h2 className="text-sm font-bold text-slate-900 mb-3">
            Calibration Curve (Predicted vs Observed Fraction)
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={m.calibration_curve}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="mean_predicted"
                  type="number"
                  domain={[0, 1]}
                  tickFormatter={(v) => `${Math.round(v * 100)}%`}
                  tick={{ fontSize: 11 }}
                />
                <YAxis
                  domain={[0, 1]}
                  tickFormatter={(v) => `${Math.round(v * 100)}%`}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip
                  formatter={(v) => `${(Number(v) * 100).toFixed(1)}%`}
                  labelFormatter={(l) => `Predicted: ${(Number(l) * 100).toFixed(1)}%`}
                />
                <ReferenceLine
                  segment={[
                    { x: 0, y: 0 },
                    { x: 1, y: 1 }
                  ]}
                  stroke="#94a3b8"
                  strokeDasharray="4 4"
                />
                <Line
                  type="monotone"
                  dataKey="fraction_positive"
                  name="Observed Positive Rate"
                  stroke="#7c3aed"
                  strokeWidth={3}
                  dot={{ r: 4, fill: "#7c3aed" }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mg-card p-5 space-y-4">
          <h2 className="text-sm font-bold text-slate-900">
            Held-Out Test Confusion Matrix (n = {active.splits.test_rows})
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs border border-slate-200 text-center rounded-xl overflow-hidden">
              <thead className="bg-slate-50">
                <tr>
                  <th className="p-3 border border-slate-200">Actual \ Predicted</th>
                  <th className="p-3 border border-slate-200">Pred Negative (0)</th>
                  <th className="p-3 border border-slate-200">Pred Positive (1)</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className="p-3 border border-slate-200 font-semibold bg-slate-50">
                    Actual Negative (0)
                  </td>
                  <td className="p-3 border border-slate-200 bg-emerald-50 font-bold text-emerald-900">
                    TN: {cm[0][0]}
                  </td>
                  <td className="p-3 border border-slate-200 bg-amber-50 font-bold text-amber-900">
                    FP: {cm[0][1]}
                  </td>
                </tr>
                <tr>
                  <td className="p-3 border border-slate-200 font-semibold bg-slate-50">
                    Actual Positive (1)
                  </td>
                  <td className="p-3 border border-slate-200 bg-rose-50 font-bold text-rose-900">
                    FN: {cm[1][0]}
                  </td>
                  <td className="p-3 border border-slate-200 bg-emerald-50 font-bold text-emerald-900">
                    TP: {cm[1][1]}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div className="text-xs text-slate-600">
            Model Version: <code className="text-violet-700 font-semibold">{active.model_version}</code> ·
            Brier Score: <strong>{m.brier_score}</strong> · Screening Threshold:{" "}
            <strong>{active.fairness.threshold}</strong>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="mg-card p-5">
          <h2 className="text-sm font-bold text-slate-900 mb-3">
            Fairness by Biological Sex (%)
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sexChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="group" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar dataKey="Sensitivity" fill="#10b981" radius={[6, 6, 0, 0]} />
                <Bar dataKey="False Negative Rate" fill="#f43f5e" radius={[6, 6, 0, 0]} />
                <Bar dataKey="False Positive Rate" fill="#f59e0b" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mg-card p-5">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Fairness by Age Band (%)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ageChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="group" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar dataKey="Sensitivity" fill="#10b981" radius={[6, 6, 0, 0]} />
                <Bar dataKey="False Negative Rate" fill="#f43f5e" radius={[6, 6, 0, 0]} />
                <Bar dataKey="False Positive Rate" fill="#f59e0b" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {drift && drift[disease] && (
        <div className="mg-card p-5 space-y-3 border-t-4 border-t-cyan-500">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <h2 className="text-sm font-bold text-slate-900">
              Cohort Data Drift Monitor ({disease})
            </h2>
            <span className="px-2.5 py-1 rounded-full text-[11px] font-bold uppercase bg-cyan-50 text-cyan-800 border border-cyan-200">
              {drift[disease].overall_status.replace("_", " ")} (n={drift[disease].sample_size})
            </span>
          </div>
          <p className="text-xs text-slate-600">{drift[disease].note}</p>
          {drift[disease].features?.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="p-2">Feature</th>
                    <th className="p-2">Train Mean (SD)</th>
                    <th className="p-2">Live Mean (SD)</th>
                    <th className="p-2">Shift |z|</th>
                    <th className="p-2">Tail Exceedance</th>
                    <th className="p-2">Drift Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {drift[disease].features.map((f) => (
                    <tr key={f.feature}>
                      <td className="p-2 font-semibold">{f.feature}</td>
                      <td className="p-2">
                        {f.train_mean} ({f.train_std})
                      </td>
                      <td className="p-2">
                        {f.live_mean} ({f.live_std})
                      </td>
                      <td className="p-2 font-mono">{f.standardized_shift_z}</td>
                      <td className="p-2">{(f.tail_exceedance_rate * 100).toFixed(1)}%</td>
                      <td className="p-2 uppercase font-bold text-[10px]">{f.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {models.length > 0 && (
        <div className="mg-card p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-900">Registered Model Versions</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="p-2">Disease</th>
                  <th className="p-2">Version</th>
                  <th className="p-2">Algorithm</th>
                  <th className="p-2">Status</th>
                  <th className="p-2">Active</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {models.map((mv) => (
                  <tr key={mv.id}>
                    <td className="p-2 capitalize font-semibold">{mv.disease}</td>
                    <td className="p-2 font-mono text-indigo-700">{mv.version}</td>
                    <td className="p-2">{mv.algorithm}</td>
                    <td className="p-2 uppercase">{mv.status}</td>
                    <td className="p-2">
                      <span
                        className={`px-2 py-0.5 rounded-full font-semibold ${
                          mv.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {mv.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
