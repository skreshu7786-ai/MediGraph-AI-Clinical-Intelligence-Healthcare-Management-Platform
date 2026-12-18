import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, Download, FileText, ShieldCheck, UserCheck } from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { RiskBadge } from "../components/RiskBadge";
import { useI18n } from "../hooks/useI18n";

export function PortalPage() {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [consentType, setConsentType] = useState("clinical_care");
  const [consentStatus, setConsentStatus] = useState("granted");
  const [commPref, setCommPref] = useState("portal_only");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  async function loadPortal() {
    setError("");
    try {
      const res = await api.portalSummary();
      setData(res);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadPortal();
  }, []);

  async function handleConsentSubmit(e) {
    e.preventDefault();
    setError("");
    setMsg("");
    try {
      await api.portalUpdateConsent({
        consent_type: consentType,
        status: consentStatus,
        communication_preference: commPref,
        notes: "Updated via Patient Portal"
      });
      setMsg("Consent and communication preferences saved.");
      await loadPortal();
    } catch (err) {
      setError(err.message);
    }
  }

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-4 text-sm">
        Failed to load portal: {error}
      </div>
    );
  }
  if (!data) {
    return <div className="text-sm text-slate-500 py-10">Loading your health portal...</div>;
  }
  if (!data.linked) {
    return (
      <div className="mg-card p-8 text-center space-y-2">
        <h1 className="text-lg font-bold text-slate-900">Patient Health Portal</h1>
        <p className="text-sm text-slate-600">{data.message}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${t("portalWelcome")}, ${data.patient.full_name}`}
        subtitle={`MRN: ${data.patient.mrn} · Age ${data.patient.age} · ${data.patient.sex} · Consent: ${data.patient.consent_status.toUpperCase()}`}
        icon={UserCheck}
        theme="sky"
        actions={
          <Link
            to="/communications"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-sky-700 hover:bg-sky-50 text-xs font-bold shadow-sm"
          >
            <CalendarClock className="w-4 h-4" />
            <span>
              Appointments & Messages ({data.unread_messages || 0} unread)
            </span>
          </Link>
        }
      />

      {msg && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl p-3 text-xs">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="mg-card p-5 space-y-3 border-t-4 border-t-sky-500">
          <h2 className="text-sm font-bold text-slate-900">Approved Clinical Summaries</h2>
          {data.approved_summaries.length === 0 ? (
            <p className="text-xs text-slate-500">No clinician-approved summaries released yet.</p>
          ) : (
            data.approved_summaries.map((s) => (
              <div
                key={s.audit_id}
                className="p-3 rounded-xl bg-sky-50/50 border border-sky-200 text-xs space-y-1"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold">Assessment #{s.audit_id}</span>
                  <RiskBadge tier={s.overall_risk_tier} size="sm" />
                </div>
                <div className="text-slate-600">{s.disclaimer}</div>
              </div>
            ))
          )}
        </div>

        <div className="mg-card p-5 space-y-3 border-t-4 border-t-emerald-500">
          <h2 className="text-sm font-bold text-slate-900">Released Lab Reports & Documents</h2>
          {data.released_documents.length === 0 ? (
            <p className="text-xs text-slate-500">No laboratory reports released yet.</p>
          ) : (
            data.released_documents.map((d) => (
              <div
                key={d.id}
                className="p-3 rounded-xl border border-slate-200 flex items-center justify-between text-xs"
              >
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-emerald-600" />
                  <div>
                    <div className="font-semibold">{d.title}</div>
                    <div className="text-slate-500">{d.category}</div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => api.downloadDocument(d.id, d.original_filename)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-700 font-semibold"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download</span>
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="mg-card p-5 space-y-3">
        <h2 className="text-sm font-bold text-slate-900">Recent Clinical Visits</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="p-2">Date</th>
                <th className="p-2">BP</th>
                <th className="p-2">Glucose</th>
                <th className="p-2">HbA1c</th>
                <th className="p-2">BMI</th>
                <th className="p-2">Notes / Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.visits.map((v) => (
                <tr key={v.id} className="hover:bg-sky-50/40">
                  <td className="p-2 font-semibold">{v.visit_date}</td>
                  <td className="p-2">
                    {v.systolic_bp}/{v.diastolic_bp}
                  </td>
                  <td className="p-2">{v.fasting_glucose ?? "N/A"}</td>
                  <td className="p-2">{v.hba1c ?? "N/A"}</td>
                  <td className="p-2">{v.bmi ?? "N/A"}</td>
                  <td className="p-2">{v.clinician_diagnosis || v.clinical_notes || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="mg-card p-5 space-y-3 border-t-4 border-t-violet-500">
        <h2 className="text-sm font-bold text-slate-900">Scheduled Appointments & Follow-Ups</h2>
        {!data.appointments || data.appointments.length === 0 ? (
          <p className="text-xs text-slate-500">No upcoming appointments scheduled.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            {data.appointments.map((ap) => (
              <div key={ap.id} className="p-3 rounded-xl bg-indigo-50/40 border border-indigo-200 space-y-1">
                <div className="font-semibold text-slate-900">
                  {ap.appointment_type.replace("_", " ")} ·{" "}
                  <span className="uppercase text-indigo-700">{ap.status}</span>
                </div>
                <div className="text-slate-600">
                  {new Date(ap.scheduled_at).toLocaleString()}
                </div>
                <div className="text-slate-700">{ap.reason}</div>
                <Link to="/communications" className="text-[11px] font-bold text-indigo-700 hover:underline inline-block">
                  Manage / Respond →
                </Link>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="mg-card p-5 space-y-3 border-t-4 border-t-violet-500">
        <h2 className="text-sm font-bold text-slate-900">Current & Historical Medications</h2>
        {!data.medications || data.medications.length === 0 ? (
          <p className="text-xs text-slate-500">No clinician prescriptions on record.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            {data.medications.map((m) => (
              <div key={m.id} className="p-3 rounded-xl bg-violet-50/40 border border-violet-200">
                <div className="font-semibold text-slate-900">
                  {m.medication_name} · {m.dosage} · {m.frequency}
                </div>
                <div className="text-slate-500">
                  Status: <span className="uppercase font-semibold">{m.status}</span> · Start:{" "}
                  {m.start_date}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <form
        onSubmit={handleConsentSubmit}
        className="mg-card p-5 space-y-3 text-xs border-t-4 border-t-indigo-500"
      >
        <div className="flex items-center gap-2 font-bold text-sm text-slate-900">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          <span>Manage Consent & Communication Preferences</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Consent Scope</label>
            <select
              value={consentType}
              onChange={(e) => setConsentType(e.target.value)}
              className="mg-input"
            >
              <option value="clinical_care">Clinical Care</option>
              <option value="ai_decision_support">AI Decision Support</option>
              <option value="deidentified_research">De-identified Research</option>
              <option value="communications">Appointment Communications</option>
            </select>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Status</label>
            <select
              value={consentStatus}
              onChange={(e) => setConsentStatus(e.target.value)}
              className="mg-input"
            >
              <option value="granted">Granted</option>
              <option value="withdrawn">Withdrawn</option>
            </select>
          </div>
          <div>
            <label className="block font-semibold text-slate-700 mb-1">Channel Preference</label>
            <select
              value={commPref}
              onChange={(e) => setCommPref(e.target.value)}
              className="mg-input"
            >
              <option value="portal_only">Portal Only</option>
              <option value="email">Email</option>
              <option value="sms">SMS</option>
              <option value="none">Do Not Contact</option>
            </select>
          </div>
          <button type="submit" className="mg-btn-primary">
            {t("savePreferences")}
          </button>
        </div>
      </form>
    </div>
  );
}
