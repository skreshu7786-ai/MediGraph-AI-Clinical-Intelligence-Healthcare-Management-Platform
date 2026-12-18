import { useEffect, useState } from "react";
import { Database, Download } from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { RiskBadge } from "../components/RiskBadge";
import { useI18n } from "../hooks/useI18n";

export function ResearchPage() {
  const { t } = useI18n();
  const [cohort, setCohort] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.researchCohort().then(setCohort).catch((err) => setError(err.message));
  }, []);

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-4 text-sm">
        Failed to load research cohort: {error}
      </div>
    );
  }
  if (!cohort) {
    return <div className="text-sm text-slate-500 py-10">Loading de-identified cohort...</div>;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("researchTitle")}
        subtitle={cohort.deidentification_policy}
        icon={Database}
        theme="emerald"
        actions={
          <button
            type="button"
            onClick={() => api.downloadCohortCsv().catch((e) => setError(e.message))}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-emerald-700 hover:bg-emerald-50 text-xs font-bold shadow-sm"
          >
            <Download className="w-4 h-4" />
            <span>{t("exportDeidentifiedCsv")}</span>
          </button>
        }
      />

      <div className="mg-card p-4 flex items-center gap-3 text-xs border-l-4 border-l-emerald-500">
        <Database className="w-5 h-5 text-emerald-600" />
        <span>
          <strong className="text-emerald-800">{cohort.total_subjects}</strong> consented,
          de-identified longitudinal subjects available for model analysis.
        </span>
      </div>

      <div className="mg-card overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Subject Alias</th>
              <th className="px-4 py-3">Age Band</th>
              <th className="px-4 py-3">Sex</th>
              <th className="px-4 py-3">Visits</th>
              <th className="px-4 py-3">Latest SBP</th>
              <th className="px-4 py-3">Latest Glucose</th>
              <th className="px-4 py-3">Latest HbA1c</th>
              <th className="px-4 py-3">Reliability</th>
              <th className="px-4 py-3">Risk Tier</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {cohort.subjects.length === 0 ? (
              <tr>
                <td colSpan={9} className="px-4 py-8 text-center text-slate-500">
                  No consented subjects available.
                </td>
              </tr>
            ) : (
              cohort.subjects.map((s) => (
                <tr key={s.subject_alias} className="hover:bg-emerald-50/40">
                  <td className="px-4 py-3 font-mono font-bold text-teal-800">{s.subject_alias}</td>
                  <td className="px-4 py-3">{s.age_band}</td>
                  <td className="px-4 py-3">{s.sex}</td>
                  <td className="px-4 py-3">{s.visit_count}</td>
                  <td className="px-4 py-3">{s.latest_systolic_bp ?? "N/A"}</td>
                  <td className="px-4 py-3">{s.latest_fasting_glucose ?? "N/A"}</td>
                  <td className="px-4 py-3">{s.latest_hba1c ?? "N/A"}</td>
                  <td className="px-4 py-3">{s.latest_reliability ?? "N/A"}</td>
                  <td className="px-4 py-3">
                    <RiskBadge tier={s.latest_risk_tier} size="sm" />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
