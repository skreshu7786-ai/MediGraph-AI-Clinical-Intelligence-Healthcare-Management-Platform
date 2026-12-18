import { useEffect, useState } from "react";
import { CheckCircle2, ClipboardCheck, MessageSquarePlus, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { RiskBadge } from "../components/RiskBadge";
import { useI18n } from "../hooks/useI18n";

export function AuditPage() {
  const { t } = useI18n();
  const [tab, setTab] = useState("predictions");
  const [audits, setAudits] = useState([]);
  const [events, setEvents] = useState([]);
  const [riskFilter, setRiskFilter] = useState("");
  const [reviewFilter, setReviewFilter] = useState("");
  const [actionFilter, setActionFilter] = useState("");

  const [selectedId, setSelectedId] = useState(null);
  const [agreement, setAgreement] = useState("agree");
  const [notes, setNotes] = useState("");
  const [outcome, setOutcome] = useState("");
  const [followUp, setFollowUp] = useState("");
  const [error, setError] = useState("");

  async function loadAudits() {
    setError("");
    try {
      const data = await api.listAudits({
        riskTier: riskFilter,
        reviewStatus: reviewFilter
      });
      setAudits(data);
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadEvents() {
    setError("");
    try {
      const data = await api.listAuditEvents({ action_type: actionFilter });
      setEvents(data);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    if (tab === "predictions") loadAudits();
    else loadEvents();
  }, [tab, riskFilter, reviewFilter, actionFilter]);

  async function handleSubmitFeedback(e) {
    e.preventDefault();
    if (!selectedId) return;
    setError("");
    try {
      await api.submitFeedback(selectedId, {
        agreement,
        clinical_notes: notes || null,
        observed_outcome: outcome || null,
        follow_up_decision: followUp || null
      });
      setSelectedId(null);
      setNotes("");
      setOutcome("");
      setFollowUp("");
      await loadAudits();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("auditTitle")}
        subtitle={t("auditSubtitle")}
        icon={ClipboardCheck}
        theme="amber"
        actions={
          <div className="flex gap-2 text-xs">
            <button
              type="button"
              onClick={() => setTab("predictions")}
              className={`px-3.5 py-2 rounded-xl font-bold transition-all ${
                tab === "predictions"
                  ? "bg-white text-amber-700 shadow-sm"
                  : "bg-white/15 text-white border border-white/25"
              }`}
            >
              {t("predictionAudits")}
            </button>
            <button
              type="button"
              onClick={() => setTab("events")}
              className={`px-3.5 py-2 rounded-xl font-bold inline-flex items-center gap-1.5 transition-all ${
                tab === "events"
                  ? "bg-white text-amber-700 shadow-sm"
                  : "bg-white/15 text-white border border-white/25"
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>{t("auditEventTrail")}</span>
            </button>
          </div>
        }
      />

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-xs">
          {error}
        </div>
      )}

      {tab === "predictions" && (
        <>
          <div className="mg-card p-3 flex flex-wrap gap-3 text-xs">
            <select
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="px-3 py-1.5 border border-slate-200 rounded-xl bg-white"
            >
              <option value="">All Risk Tiers</option>
              <option value="High">High</option>
              <option value="Medium">Medium</option>
              <option value="Low">Low</option>
            </select>
            <select
              value={reviewFilter}
              onChange={(e) => setReviewFilter(e.target.value)}
              className="px-3 py-1.5 border border-slate-200 rounded-xl bg-white"
            >
              <option value="">All Review Statuses</option>
              <option value="pending">Pending</option>
              <option value="accepted">Accepted</option>
              <option value="disagreed">Disagreed</option>
              <option value="reviewed">Reviewed</option>
            </select>
          </div>

          {selectedId && (
            <form
              onSubmit={handleSubmitFeedback}
              className="mg-card border-t-4 border-t-amber-500 p-5 space-y-3"
            >
              <div className="text-sm font-bold text-slate-900">
                Append Clinician Feedback for Audit #{selectedId}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Agreement</label>
                  <select
                    value={agreement}
                    onChange={(e) => setAgreement(e.target.value)}
                    className="mg-input"
                  >
                    <option value="agree">Agree with risk assessment</option>
                    <option value="uncertain">Uncertain / request info</option>
                    <option value="disagree">Disagree with risk assessment</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Observed Outcome</label>
                  <input
                    value={outcome}
                    onChange={(e) => setOutcome(e.target.value)}
                    placeholder="e.g. Repeat HbA1c & ABPM ordered"
                    className="mg-input"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Follow-Up Decision</label>
                  <input
                    value={followUp}
                    onChange={(e) => setFollowUp(e.target.value)}
                    placeholder="Cardiology referral / lifestyle plan"
                    className="mg-input"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Clinical Reasoning</label>
                  <input
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Clinical rationale..."
                    className="mg-input"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedId(null)}
                  className="mg-btn-secondary text-xs"
                >
                  Cancel
                </button>
                <button type="submit" className="mg-btn-primary text-xs">
                  Append Feedback
                </button>
              </div>
            </form>
          )}

          <div className="mg-card overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Audit</th>
                  <th className="px-4 py-3">Status & Risk</th>
                  <th className="px-4 py-3">Model Probabilities</th>
                  <th className="px-4 py-3">Reliability / Model</th>
                  <th className="px-4 py-3">Clinician Feedback</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-xs">
                {audits.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                      No prediction audits match filters.
                    </td>
                  </tr>
                ) : (
                  audits.map((a) => (
                    <tr key={a.id} className="hover:bg-amber-50/30 align-top">
                      <td className="px-4 py-3">
                        <div className="font-bold text-slate-900">#{a.id}</div>
                        <div className="text-sky-700 font-medium">
                          Patient #{a.patient_id ?? "Inline"}
                        </div>
                        <div className="text-slate-400">
                          {new Date(a.created_at).toLocaleString()}
                        </div>
                      </td>
                      <td className="px-4 py-3 space-y-1">
                        <RiskBadge tier={a.overall_risk_tier} size="sm" />
                        <div className="text-slate-600">
                          {a.status} · Review: <strong className="capitalize">{a.review_status}</strong>
                          {a.is_what_if_simulation ? " · What-If" : ""}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        <div>
                          CVD:{" "}
                          <strong className="text-rose-700">
                            {a.cvd_probability != null
                              ? `${(a.cvd_probability * 100).toFixed(1)}%`
                              : "N/A"}
                          </strong>
                        </div>
                        <div>
                          Diabetes:{" "}
                          <strong className="text-indigo-700">
                            {a.diabetes_probability != null
                              ? `${(a.diabetes_probability * 100).toFixed(1)}%`
                              : "N/A"}
                          </strong>
                        </div>
                      </td>
                      <td className="px-4 py-3 space-y-1">
                        <div className="font-semibold">Reliability: {a.reliability_score}/100</div>
                        <div className="text-[11px] text-slate-500">{a.model_version}</div>
                        {a.is_ood && (
                          <span className="inline-block px-2 py-0.5 rounded-full bg-purple-100 text-purple-800 font-semibold">
                            OOD Flag
                          </span>
                        )}
                        {a.early_warning_triggered && (
                          <span className="inline-block px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 font-semibold ml-1">
                            3+ Worsening
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 space-y-1">
                        {a.feedback_entries.length === 0 ? (
                          <span className="text-slate-400">Pending clinician review</span>
                        ) : (
                          a.feedback_entries.map((fb) => (
                            <div
                              key={fb.id}
                              className="p-2 rounded-xl bg-emerald-50 border border-emerald-200 text-slate-700"
                            >
                              <div className="font-semibold flex items-center gap-1 text-emerald-900">
                                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                                <span className="uppercase">{fb.agreement}</span>
                              </div>
                              {fb.follow_up_decision && <div>Decision: {fb.follow_up_decision}</div>}
                              {fb.observed_outcome && <div>Outcome: {fb.observed_outcome}</div>}
                              {fb.clinical_notes && (
                                <div className="text-slate-500">{fb.clinical_notes}</div>
                              )}
                            </div>
                          ))
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => setSelectedId(a.id)}
                          className="mg-btn-secondary text-xs py-1.5 px-2.5"
                        >
                          <MessageSquarePlus className="w-3.5 h-3.5 text-amber-600" />
                          <span>{t("addFeedback")}</span>
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === "events" && (
        <div className="space-y-4">
          <div className="mg-card p-3 flex gap-2 text-xs">
            <input
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              placeholder="Filter by action type (e.g. prediction_run, visit_revised)..."
              className="mg-input max-w-sm"
            />
          </div>
          <div className="mg-card overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {events.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                      No audit events recorded.
                    </td>
                  </tr>
                ) : (
                  events.map((ev) => (
                    <tr key={ev.id} className="hover:bg-amber-50/30">
                      <td className="px-4 py-3 text-slate-500">
                        {new Date(ev.created_at).toLocaleString()}
                      </td>
                      <td className="px-4 py-3 font-medium">{ev.user_email || "system"}</td>
                      <td className="px-4 py-3 font-mono font-semibold text-indigo-700">
                        {ev.action_type}
                      </td>
                      <td className="px-4 py-3">
                        {ev.resource_type} #{ev.resource_id ?? "-"}
                      </td>
                      <td className="px-4 py-3 text-slate-600">{JSON.stringify(ev.details)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
