import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check, CheckCircle2, MessageSquare, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { useI18n } from "../hooks/useI18n";

const SEVERITY_BADGE = {
  critical: "bg-gradient-to-r from-rose-500 to-pink-600 text-white border-rose-400",
  high: "bg-gradient-to-r from-amber-500 to-orange-500 text-white border-amber-400",
  medium: "bg-sky-100 text-sky-900 border-sky-300",
  low: "bg-slate-100 text-slate-700 border-slate-200"
};

const BORDER_ACCENT = {
  critical: "border-l-4 border-l-rose-500",
  high: "border-l-4 border-l-amber-500",
  medium: "border-l-4 border-l-sky-500",
  low: "border-l-4 border-l-slate-400"
};

export function AlertsPage() {
  const { t } = useI18n();
  const [alerts, setAlerts] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [commentById, setCommentById] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  async function loadAlerts() {
    setLoading(true);
    setError("");
    try {
      const data = await api.listAlerts({
        status: statusFilter,
        severity: severityFilter
      });
      setAlerts(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAlerts();
  }, [statusFilter, severityFilter]);

  async function handleAction(alertId, action) {
    setError("");
    setMsg("");
    const comment = commentById[alertId] || null;
    try {
      if (action === "ack") {
        await api.acknowledgeAlert(alertId, comment);
        setMsg(`Alert #${alertId} acknowledged.`);
      } else if (action === "resolve") {
        await api.resolveAlert(alertId, comment);
        setMsg(`Alert #${alertId} resolved.`);
      } else if (action === "escalate") {
        await api.escalateAlert(alertId, comment);
        setMsg(`Alert #${alertId} escalated to care leads.`);
      } else if (action === "comment") {
        if (!comment || !comment.trim()) {
          setError("Enter a comment before submitting.");
          return;
        }
        await api.commentAlert(alertId, comment);
        setMsg(`Comment added to Alert #${alertId}.`);
      }
      setCommentById((prev) => ({ ...prev, [alertId]: "" }));
      await loadAlerts();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("alertsTitle")}
        subtitle={t("alertsSubtitle")}
        icon={ShieldAlert}
        theme="rose"
        actions={
          <div className="flex flex-wrap gap-2 text-xs">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-2 rounded-xl bg-white/95 text-slate-900 font-semibold border border-white/40"
            >
              <option value="">{t("allStatuses")}</option>
              <option value="open">Open</option>
              <option value="acknowledged">Acknowledged</option>
              <option value="resolved">Resolved</option>
            </select>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="px-3 py-2 rounded-xl bg-white/95 text-slate-900 font-semibold border border-white/40"
            >
              <option value="">{t("allSeverities")}</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <button
              type="button"
              onClick={() =>
                api
                  .runAlertEscalations()
                  .then((r) => {
                    setMsg(`Escalated ${r.escalated_count} unacknowledged high/critical alerts.`);
                    return loadAlerts();
                  })
                  .catch((e) => setError(e.message))
              }
              className="px-3 py-2 rounded-xl bg-white text-rose-700 font-bold shadow-sm hover:bg-rose-50"
            >
              Run Auto-Escalation
            </button>
          </div>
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

      {loading ? (
        <div className="text-sm text-slate-500 py-8">Loading clinical alerts...</div>
      ) : alerts.length === 0 ? (
        <div className="mg-card p-8 text-center text-sm text-slate-500">
          No clinical alerts match the current filter.
        </div>
      ) : (
        <div className="space-y-4">
          {alerts.map((al) => (
            <div
              key={al.id}
              className={`mg-card p-5 space-y-3 ${BORDER_ACCENT[al.severity] || BORDER_ACCENT.low}`}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <ShieldAlert className="w-4 h-4 text-rose-600" />
                    <span className="font-bold text-slate-900 text-sm">{al.title}</span>
                    <span
                      className={`text-[10px] font-bold uppercase px-2.5 py-0.5 rounded-full border ${
                        SEVERITY_BADGE[al.severity] || SEVERITY_BADGE.low
                      }`}
                    >
                      {al.severity}
                    </span>
                    <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-800 uppercase">
                      {al.status}
                    </span>
                    {al.escalation_level > 0 && (
                      <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-rose-100 text-rose-800 uppercase">
                        Escalated L{al.escalation_level}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-700">{al.message}</p>
                  <div className="text-[11px] text-slate-500">
                    Patient:{" "}
                    <Link
                      to={`/patients/${al.patient_id}`}
                      className="text-sky-700 font-semibold hover:underline"
                    >
                      {al.patient_name || `#${al.patient_id}`}
                    </Link>{" "}
                    · Type: {al.alert_type} · Created: {new Date(al.created_at).toLocaleString()}
                  </div>
                </div>

                {al.status !== "resolved" && (
                  <div className="flex flex-wrap gap-2 text-xs">
                    {al.status === "open" && (
                      <button
                        type="button"
                        onClick={() => handleAction(al.id, "ack")}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-sky-300 bg-sky-50 text-sky-800 font-semibold hover:bg-sky-100"
                      >
                        <Check className="w-3.5 h-3.5" />
                        <span>{t("acknowledge")}</span>
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleAction(al.id, "escalate")}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-800 font-semibold hover:bg-amber-100"
                    >
                      <span>Escalate</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleAction(al.id, "resolve")}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 text-white font-semibold shadow-sm"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>{t("resolve")}</span>
                    </button>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap gap-2 text-xs">
                <input
                  value={commentById[al.id] || ""}
                  onChange={(e) =>
                    setCommentById((prev) => ({ ...prev, [al.id]: e.target.value }))
                  }
                  placeholder="Add clinical review or resolution comment..."
                  className="mg-input flex-1 min-w-[200px]"
                />
                <button
                  type="button"
                  onClick={() => handleAction(al.id, "comment")}
                  className="mg-btn-secondary"
                >
                  <MessageSquare className="w-3.5 h-3.5" />
                  <span>{t("logComment")}</span>
                </button>
              </div>

              {al.history?.length > 0 && (
                <div className="border-t border-slate-100 pt-2 space-y-1">
                  <div className="text-[11px] font-semibold text-slate-500 uppercase">
                    Alert Audit Trail
                  </div>
                  {al.history.map((h) => (
                    <div key={h.id} className="text-[11px] text-slate-600">
                      <span className="font-semibold uppercase text-indigo-700">{h.action}</span> by{" "}
                      {h.actor_email} ({new Date(h.created_at).toLocaleString()})
                      {h.comment ? ` — "${h.comment}"` : ""}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
