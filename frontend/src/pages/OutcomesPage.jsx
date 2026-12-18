import { useEffect, useState } from "react";
import { Download, HeartPulse, Plus } from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { useAuth } from "../hooks/useAuth";
import { useI18n } from "../hooks/useI18n";

export function OutcomesPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const [disease, setDisease] = useState("cardiovascular");
  const [perf, setPerf] = useState(null);
  const [outcomes, setOutcomes] = useState([]);
  const [audits, setAudits] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    audit_id: "",
    follow_up_date: new Date().toISOString().slice(0, 10),
    outcome_status: "no_event",
    target_disease: "cardiovascular",
    clinician_assessment: "",
    supporting_observations: "",
    follow_up_notes: ""
  });
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const canRecord = user?.role !== "researcher";

  async function loadAll(target = disease) {
    setError("");
    try {
      const [pRes, oRes] = await Promise.all([
        api.outcomePerformance(target),
        api.listOutcomes()
      ]);
      setPerf(pRes);
      setOutcomes(oRes);
      if (canRecord) {
        const aList = await api.listAudits({ limit: 50 });
        setAudits(aList.filter((a) => a.patient_id != null && a.status === "completed"));
      }
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadAll(disease);
  }, [disease]);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setMsg("");
    try {
      await api.recordOutcome({
        ...form,
        audit_id: Number(form.audit_id)
      });
      setMsg("Clinical outcome recorded.");
      setShowForm(false);
      setForm({
        ...form,
        clinician_assessment: "",
        supporting_observations: "",
        follow_up_notes: ""
      });
      await loadAll(disease);
    } catch (err) {
      setError(err.message);
    }
  }

  const m = perf?.metrics;

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("outcomesTitle")}
        subtitle={t("outcomesSubtitle")}
        icon={HeartPulse}
        theme="emerald"
        actions={
          <>
            <button
              type="button"
              onClick={() => api.downloadOutcomesCsv().catch((e) => setError(e.message))}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 border border-white/25 text-white text-xs font-semibold backdrop-blur-sm"
            >
              <Download className="w-4 h-4" />
              <span>{t("exportCsv")}</span>
            </button>
            {canRecord && (
              <button
                type="button"
                onClick={() => setShowForm((v) => !v)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-emerald-700 hover:bg-emerald-50 text-xs font-bold shadow-sm"
              >
                <Plus className="w-4 h-4" />
                <span>{t("recordOutcome")}</span>
              </button>
            )}
          </>
        }
      />

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-xs">
          {error}
        </div>
      )}
      {msg && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl p-3 text-xs">
          {msg}
        </div>
      )}

      {showForm && canRecord && (
        <form onSubmit={handleSubmit} className="mg-card p-5 space-y-4 text-xs border-t-4 border-t-emerald-500">
          <div className="font-bold text-sm text-slate-900 flex items-center gap-2">
            <HeartPulse className="w-4 h-4 text-emerald-600" />
            <span>Record Observed Clinical Outcome</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Linked Assessment</label>
              <select
                required
                value={form.audit_id}
                onChange={(e) => setForm({ ...form, audit_id: e.target.value })}
                className="mg-input"
              >
                <option value="">Select Assessment...</option>
                {audits.map((a) => (
                  <option key={a.id} value={a.id}>
                    Audit #{a.id} (Patient #{a.patient_id} · {a.overall_risk_tier})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Target Disease</label>
              <select
                value={form.target_disease}
                onChange={(e) => setForm({ ...form, target_disease: e.target.value })}
                className="mg-input"
              >
                <option value="cardiovascular">Cardiovascular</option>
                <option value="diabetes">Diabetes / Metabolic</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Observed Status</label>
              <select
                value={form.outcome_status}
                onChange={(e) => setForm({ ...form, outcome_status: e.target.value })}
                className="mg-input"
              >
                <option value="event_occurred">Event Occurred (Positive)</option>
                <option value="no_event">No Event Observed (Negative)</option>
                <option value="pending">Pending Follow-Up</option>
                <option value="lost_to_follow_up">Lost to Follow-Up</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Follow-Up Date</label>
              <input
                type="date"
                required
                value={form.follow_up_date}
                onChange={(e) => setForm({ ...form, follow_up_date: e.target.value })}
                className="mg-input"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block font-semibold text-slate-700 mb-1">Clinician Assessment</label>
              <input
                required
                value={form.clinician_assessment}
                onChange={(e) => setForm({ ...form, clinician_assessment: e.target.value })}
                placeholder="Confirmed clinical diagnosis or stability..."
                className="mg-input"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block font-semibold text-slate-700 mb-1">
                Supporting Observations / Labs
              </label>
              <input
                value={form.supporting_observations}
                onChange={(e) => setForm({ ...form, supporting_observations: e.target.value })}
                placeholder="OGTT / ECG / Cardiology consult..."
                className="mg-input"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowForm(false)} className="mg-btn-secondary">
              {t("cancel")}
            </button>
            <button type="submit" className="mg-btn-primary">
              {t("saveOutcome")}
            </button>
          </div>
        </form>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs text-slate-600 font-medium">{perf?.note}</div>
        <div className="flex gap-2 text-xs">
          {["cardiovascular", "diabetes"].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDisease(d)}
              className={`px-4 py-2 rounded-xl font-bold capitalize transition-all ${
                disease === d
                  ? "bg-gradient-to-r from-emerald-600 to-teal-600 text-white shadow-sm"
                  : "bg-white text-slate-700 border border-slate-200"
              }`}
            >
              {d}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        <StatCard label="Resolved" value={perf?.resolved_count ?? 0} tone="emerald" />
        <StatCard label="Pending / Lost" value={perf?.pending_or_lost_count ?? 0} tone="amber" />
        <StatCard
          label="Sensitivity"
          value={m ? `${(m.sensitivity * 100).toFixed(1)}%` : "N/A"}
          tone="sky"
        />
        <StatCard
          label="Specificity"
          value={m ? `${(m.specificity * 100).toFixed(1)}%` : "N/A"}
          tone="indigo"
        />
        <StatCard
          label="Precision"
          value={m ? `${(m.precision * 100).toFixed(1)}%` : "N/A"}
          tone="violet"
        />
        <StatCard
          label="AUROC"
          value={m?.auroc != null ? m.auroc.toFixed(3) : "N/A"}
          tone="emerald"
        />
        <StatCard
          label="AUPRC"
          value={m?.auprc != null ? m.auprc.toFixed(3) : "N/A"}
          tone="sky"
        />
        <StatCard
          label="Brier Score"
          value={m ? m.brier_score.toFixed(4) : "N/A"}
          tone="rose"
        />
      </div>

      <div className="mg-card overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Follow-Up Date</th>
              <th className="px-4 py-3">Audit / Patient</th>
              <th className="px-4 py-3">Disease</th>
              <th className="px-4 py-3">Outcome Status</th>
              <th className="px-4 py-3">Clinician Assessment</th>
              <th className="px-4 py-3">Recorded By</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {outcomes.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No follow-up outcomes recorded yet.
                </td>
              </tr>
            ) : (
              outcomes.map((o) => (
                <tr key={o.id} className="hover:bg-emerald-50/40">
                  <td className="px-4 py-3 font-semibold">{o.follow_up_date}</td>
                  <td className="px-4 py-3 text-indigo-700 font-medium">
                    Audit #{o.audit_id} · Patient #{o.patient_id}
                  </td>
                  <td className="px-4 py-3 capitalize">{o.target_disease}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`px-2.5 py-0.5 rounded-full font-bold ${
                        o.outcome_status === "event_occurred"
                          ? "bg-rose-100 text-rose-800"
                          : o.outcome_status === "no_event"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {o.outcome_status}
                    </span>
                  </td>
                  <td className="px-4 py-3">{o.clinician_assessment}</td>
                  <td className="px-4 py-3 text-slate-500">{o.recorded_by_email}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
