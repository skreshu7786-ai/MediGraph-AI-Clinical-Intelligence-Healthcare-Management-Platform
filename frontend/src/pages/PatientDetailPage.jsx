import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Cpu,
  Download,
  Edit3,
  FileText,
  GitCompare,
  History,
  Play,
  Plus,
  ShieldAlert,
  Sparkles,
  Upload,
  User
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { api } from "../api/client";
import { CounterfactualChart } from "../components/CounterfactualChart";
import { GraphExplorer } from "../components/GraphExplorer";
import { PageHeader } from "../components/PageHeader";
import { RiskBadge } from "../components/RiskBadge";
import { ShapChart } from "../components/ShapChart";
import { useI18n } from "../hooks/useI18n";
import { validateUploadFile, validateVisitMeasurements } from "../utils/validation";

const WHAT_IF_FIELDS = [
  { key: "systolic_bp", label: "Systolic BP (mmHg)" },
  { key: "diastolic_bp", label: "Diastolic BP (mmHg)" },
  { key: "heart_rate", label: "Heart Rate (bpm)" },
  { key: "bmi", label: "BMI (kg/m²)" },
  { key: "fasting_glucose", label: "Fasting Glucose (mg/dL)" },
  { key: "hba1c", label: "HbA1c (%)" },
  { key: "ldl_cholesterol", label: "LDL Cholesterol (mg/dL)" },
  { key: "hdl_cholesterol", label: "HDL Cholesterol (mg/dL)" }
];

const INITIAL_VISIT = {
  visit_date: new Date().toISOString().slice(0, 10),
  systolic_bp: 134,
  diastolic_bp: 84,
  heart_rate: 76,
  respiratory_rate: 16,
  body_temperature: 36.7,
  oxygen_saturation: 98,
  height_cm: 170,
  weight_kg: 78,
  bmi: "",
  fasting_glucose: 112,
  hba1c: 6.1,
  total_cholesterol: 210,
  ldl_cholesterol: 130,
  hdl_cholesterol: 48,
  triglycerides: 165,
  creatinine: 0.95,
  chest_pain_type: 0,
  exercise_angina: 0,
  st_depression: 0.2,
  symptoms: "",
  clinician_diagnosis: "",
  clinical_notes: ""
};

export function PatientDetailPage() {
  const { id } = useParams();
  const { t } = useI18n();
  const [tab, setTab] = useState("workspace");
  const [patient, setPatient] = useState(null);
  const [visits, setVisits] = useState([]);
  const [temporal, setTemporal] = useState(null);
  const [conditions, setConditions] = useState([]);
  const [allergies, setAllergies] = useState([]);
  const [medications, setMedications] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [labExtractions, setLabExtractions] = useState([]);
  const [labEditValues, setLabEditValues] = useState({});
  const [fhirBundle, setFhirBundle] = useState(null);

  const [prediction, setPrediction] = useState(null);
  const [whatIf, setWhatIf] = useState({});
  const [diffFrom, setDiffFrom] = useState("");
  const [diffTo, setDiffTo] = useState("");
  const [diffResult, setDiffResult] = useState(null);

  const [showAddVisit, setShowAddVisit] = useState(false);
  const [editingVisitId, setEditingVisitId] = useState(null);
  const [changeReason, setChangeReason] = useState("");
  const [newVisit, setNewVisit] = useState(INITIAL_VISIT);
  const [visitWarning, setVisitWarning] = useState("");
  const [revisionsByVisit, setRevisionsByVisit] = useState({});

  const [condForm, setCondForm] = useState({ condition_name: "", icd10_code: "", status: "active" });
  const [allergyForm, setAllergyForm] = useState({ allergen: "", reaction: "", severity: "moderate" });
  const [medForm, setMedForm] = useState({
    medication_name: "",
    generic_name: "",
    dosage: "",
    frequency: "",
    route: "oral",
    indication: "",
    start_date: new Date().toISOString().slice(0, 10),
    acknowledge_allergy_risk: false
  });

  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadCategory, setUploadCategory] = useState("lab_report");
  const [uploadReleased, setUploadReleased] = useState(false);
  const [uploadFile, setUploadFile] = useState(null);

  const [feedbackMsg, setFeedbackMsg] = useState("");
  const [agreement, setAgreement] = useState("agree");
  const [fbNotes, setFbNotes] = useState("");
  const [fbFollowUp, setFbFollowUp] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function loadAll() {
    setError("");
    try {
      const [p, vList, temp, conds, algs, meds, docs, labsExt] = await Promise.all([
        api.getPatient(id),
        api.listVisits(id),
        api.temporalAnalysis(id).catch(() => null),
        api.listConditions(id).catch(() => []),
        api.listAllergies(id).catch(() => []),
        api.listMedications(id).catch(() => []),
        api.listDocuments(id).catch(() => []),
        api.listLabExtractions(id).catch(() => [])
      ]);
      setPatient(p);
      setVisits(vList);
      setTemporal(temp);
      setConditions(conds);
      setAllergies(algs);
      setMedications(meds);
      setDocuments(docs);
      setLabExtractions(labsExt);

      if (vList.length > 0) {
        const latest = vList[vList.length - 1];
        const initOverrides = {};
        WHAT_IF_FIELDS.forEach(({ key }) => {
          initOverrides[key] = latest[key] ?? "";
        });
        setWhatIf(initOverrides);
        if (vList.length >= 2) {
          setDiffFrom(String(vList[0].id));
          setDiffTo(String(latest.id));
        }
      }
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadAll();
  }, [id]);

  async function runPredict({ useWhatIf = false, forcePredict = false } = {}) {
    setBusy(true);
    setError("");
    setFeedbackMsg("");
    try {
      let overrides = null;
      if (useWhatIf) {
        overrides = {};
        WHAT_IF_FIELDS.forEach(({ key }) => {
          const val = whatIf[key];
          overrides[key] = val === "" || val === null ? null : Number(val);
        });
      }
      const res = await api.predict({
        patient_id: Number(id),
        what_if_overrides: overrides,
        force_predict: forcePredict,
        include_counterfactuals: true,
        include_graph: true,
        graph_hops: 2
      });
      setPrediction(res);
      if (!useWhatIf) {
        await loadAll();
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveVisit(e) {
    e.preventDefault();
    setError("");
    const valWarn = validateVisitMeasurements(newVisit);
    if (valWarn && !valWarn.startsWith("Warning:")) {
      setError(valWarn);
      return;
    }
    setVisitWarning(valWarn || "");

    const payload = { ...newVisit };
    const textKeys = new Set(["visit_date", "clinical_notes", "symptoms", "clinician_diagnosis"]);
    Object.keys(payload).forEach((k) => {
      if (!textKeys.has(k)) {
        payload[k] = payload[k] === "" || payload[k] === null ? null : Number(payload[k]);
      } else if (k !== "visit_date" && payload[k] === "") {
        payload[k] = null;
      }
    });

    try {
      if (editingVisitId) {
        if (!changeReason || changeReason.trim().length < 3) {
          setError("Provide a clinical reason for editing this historical visit.");
          return;
        }
        await api.updateVisit(id, editingVisitId, { ...payload, change_reason: changeReason.trim() });
      } else {
        await api.createVisit(id, payload);
      }
      setShowAddVisit(false);
      setEditingVisitId(null);
      setChangeReason("");
      setNewVisit(INITIAL_VISIT);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  function startEditVisit(v) {
    setEditingVisitId(v.id);
    setShowAddVisit(true);
    setChangeReason("");
    setNewVisit({
      visit_date: v.visit_date,
      systolic_bp: v.systolic_bp ?? "",
      diastolic_bp: v.diastolic_bp ?? "",
      heart_rate: v.heart_rate ?? "",
      respiratory_rate: v.respiratory_rate ?? "",
      body_temperature: v.body_temperature ?? "",
      oxygen_saturation: v.oxygen_saturation ?? "",
      height_cm: v.height_cm ?? "",
      weight_kg: v.weight_kg ?? "",
      bmi: v.bmi ?? "",
      fasting_glucose: v.fasting_glucose ?? "",
      hba1c: v.hba1c ?? "",
      total_cholesterol: v.total_cholesterol ?? "",
      ldl_cholesterol: v.ldl_cholesterol ?? "",
      hdl_cholesterol: v.hdl_cholesterol ?? "",
      triglycerides: v.triglycerides ?? "",
      creatinine: v.creatinine ?? "",
      chest_pain_type: v.chest_pain_type ?? 0,
      exercise_angina: v.exercise_angina ?? 0,
      st_depression: v.st_depression ?? 0,
      symptoms: v.symptoms || "",
      clinician_diagnosis: v.clinician_diagnosis || "",
      clinical_notes: v.clinical_notes || ""
    });
    setTab("visits");
  }

  async function loadRevisions(visitId) {
    try {
      const revs = await api.listVisitRevisions(id, visitId);
      setRevisionsByVisit((prev) => ({ ...prev, [visitId]: revs }));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleComputeDiff() {
    if (!diffFrom || !diffTo) return;
    try {
      const res = await api.twinDiff(id, diffFrom, diffTo);
      setDiffResult(res);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleQuickFeedback(e) {
    e.preventDefault();
    if (!prediction?.audit_id) return;
    try {
      await api.submitFeedback(prediction.audit_id, {
        agreement,
        clinical_notes: fbNotes || null,
        follow_up_decision: fbFollowUp || null,
        observed_outcome: "Clinician reviewed in decision-support workspace"
      });
      setFeedbackMsg(`Clinical review saved to Audit #${prediction.audit_id}.`);
      setFbNotes("");
      setFbFollowUp("");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAddCondition(e) {
    e.preventDefault();
    try {
      await api.addCondition(id, condForm);
      setCondForm({ condition_name: "", icd10_code: "", status: "active" });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAddAllergy(e) {
    e.preventDefault();
    try {
      await api.addAllergy(id, allergyForm);
      setAllergyForm({ allergen: "", reaction: "", severity: "moderate" });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAddMedication(e) {
    e.preventDefault();
    setError("");
    try {
      await api.addMedication(id, medForm);
      setMedForm({
        medication_name: "",
        generic_name: "",
        dosage: "",
        frequency: "",
        route: "oral",
        indication: "",
        start_date: new Date().toISOString().slice(0, 10),
        acknowledge_allergy_risk: false
      });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDiscontinueMedication(medId) {
    setError("");
    try {
      await api.updateMedication(id, medId, {
        status: "discontinued",
        end_date: new Date().toISOString().slice(0, 10)
      });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleUploadDoc(e) {
    e.preventDefault();
    setError("");
    const fileErr = validateUploadFile(uploadFile);
    if (fileErr) {
      setError(fileErr);
      return;
    }
    const fd = new FormData();
    fd.append("file", uploadFile);
    fd.append("title", uploadTitle);
    fd.append("category", uploadCategory);
    fd.append("is_released_to_patient", String(uploadReleased));
    try {
      await api.uploadDocument(id, fd);
      setUploadTitle("");
      setUploadFile(null);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleExtractLab(docId) {
    setError("");
    try {
      const ext = await api.extractLabDocument(docId);
      setLabEditValues((prev) => ({ ...prev, [ext.id]: ext.extracted_values || {} }));
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleVerifyLab(extId, action, latestVisitId) {
    setError("");
    try {
      const raw = labEditValues[extId] || {};
      const cleaned = {};
      Object.entries(raw).forEach(([k, v]) => {
        if (v !== "" && v !== null && v !== undefined && !Number.isNaN(Number(v))) {
          cleaned[k] = Number(v);
        }
      });
      await api.verifyLabExtraction(extId, {
        action,
        corrected_values: cleaned,
        apply_to_visit_id: action === "verify" && latestVisitId ? latestVisitId : null,
        create_new_visit_date:
          action === "verify" && !latestVisitId ? new Date().toISOString().slice(0, 10) : null,
        reviewer_notes: "Clinician verified in workspace"
      });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadFhir() {
    setTab("fhir");
    try {
      const [pat, obs, cond, meds] = await Promise.all([
        api.getFhirPatient(id),
        api.getFhirObservations(id),
        api.getFhirConditions(id),
        api.getFhirMedications(id)
      ]);
      setFhirBundle({
        patient: pat,
        observations: obs,
        conditions: cond,
        medicationRequests: meds
      });
    } catch (err) {
      setError(err.message);
    }
  }

  if (!patient) {
    return (
      <div className="py-10 text-sm text-slate-500">
        {error ? `Error: ${error}` : "Loading patient digital twin..."}
      </div>
    );
  }

  const latestVisit = visits[visits.length - 1];
  const trendData = visits.map((v, idx) => ({
    label: `V${idx + 1} (${v.visit_date})`,
    SBP: v.systolic_bp,
    Glucose: v.fasting_glucose,
    LDL: v.ldl_cholesterol
  }));

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/patients"
          className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:underline mb-2"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>{t("backToPatients")}</span>
        </Link>

        <PageHeader
          title={patient.full_name}
          subtitle={`MRN: ${patient.mrn || patient.external_code} · Age ${patient.age} · ${
            patient.sex === 1 ? "Male" : "Female"
          } · ${visits.length} visit(s) · Consent: ${patient.consent_status}`}
          icon={User}
          theme="indigo"
          badge={<RiskBadge tier={prediction?.overall_risk_tier || patient.latest_risk_tier} />}
          actions={
            <>
              <button
                type="button"
                onClick={() =>
                  api.downloadPatientPdf(id, patient.external_code).catch((e) => setError(e.message))
                }
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 border border-white/25 text-white text-xs font-semibold backdrop-blur-sm"
              >
                <Download className="w-4 h-4" />
                <span>{t("exportPdf")}</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setEditingVisitId(null);
                  setNewVisit(INITIAL_VISIT);
                  setShowAddVisit((v) => !v);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 border border-white/25 text-white text-xs font-semibold backdrop-blur-sm"
              >
                <Plus className="w-4 h-4" />
                <span>{t("recordVisit")}</span>
              </button>
              <button
                type="button"
                disabled={busy || visits.length === 0}
                onClick={() => runPredict({ useWhatIf: false, forcePredict: false })}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-indigo-700 hover:bg-indigo-50 text-xs font-bold shadow-sm disabled:opacity-60"
              >
                <Play className="w-4 h-4" />
                <span>{busy ? t("analyzing") : t("runRiskAssessment")}</span>
              </button>
            </>
          }
        />
      </div>

      {/* Sub-navigation Pill Tabs */}
      <div className="mg-card p-2 flex flex-wrap gap-2 text-xs">
        {[
          ["workspace", t("tabWorkspace")],
          ["visits", `${t("tabVisits")} (${visits.length})`],
          ["history", `${t("tabHistory")} (${conditions.length + allergies.length})`],
          ["documents", `${t("tabDocuments")} (${documents.length})`]
        ].map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => setTab(k)}
            className={`px-3.5 py-2 rounded-xl font-bold transition-all ${
              tab === k
                ? "bg-gradient-to-r from-sky-600 to-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {label}
          </button>
        ))}
        <button
          type="button"
          onClick={loadFhir}
          className={`px-3.5 py-2 rounded-xl font-bold transition-all ${
            tab === "fhir"
              ? "bg-gradient-to-r from-sky-600 to-indigo-600 text-white shadow-sm"
              : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          {t("tabFhir")}
        </button>
      </div>

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-xs">
          {error}
        </div>
      )}
      {visitWarning && (
        <div className="bg-amber-50 border border-amber-200 text-amber-900 rounded-xl p-3 text-xs">
          {visitWarning}
        </div>
      )}

      {showAddVisit && (
        <form
          onSubmit={handleSaveVisit}
          className="mg-card p-5 space-y-4 border-t-4 border-t-sky-500"
        >
          <h2 className="text-sm font-bold text-slate-900">
            {editingVisitId ? `Revise Clinical Visit #${editingVisitId}` : "Record New Clinical Visit"}
          </h2>
          {editingVisitId && (
            <div className="text-xs">
              <label className="block font-semibold text-rose-800 mb-1">
                Reason for Revision (Required for Traceability)
              </label>
              <input
                required
                value={changeReason}
                onChange={(e) => setChangeReason(e.target.value)}
                placeholder="e.g. Corrected laboratory transcription error"
                className="mg-input border-rose-300"
              />
            </div>
          )}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Visit Date</label>
              <input
                type="date"
                required
                value={newVisit.visit_date}
                onChange={(e) => setNewVisit({ ...newVisit, visit_date: e.target.value })}
                className="mg-input"
              />
            </div>
            {[
              ["systolic_bp", "Systolic BP (mmHg)"],
              ["diastolic_bp", "Diastolic BP (mmHg)"],
              ["heart_rate", "Heart Rate (bpm)"],
              ["respiratory_rate", "Resp Rate (/min)"],
              ["body_temperature", "Temp (°C)"],
              ["oxygen_saturation", "SpO2 (%)"],
              ["height_cm", "Height (cm)"],
              ["weight_kg", "Weight (kg)"],
              ["bmi", "BMI (auto if empty)"],
              ["fasting_glucose", "Fasting Glucose"],
              ["hba1c", "HbA1c (%)"],
              ["ldl_cholesterol", "LDL Cholesterol"],
              ["hdl_cholesterol", "HDL Cholesterol"],
              ["total_cholesterol", "Total Cholesterol"],
              ["triglycerides", "Triglycerides"],
              ["creatinine", "Creatinine"]
            ].map(([key, label]) => (
              <div key={key}>
                <label className="block font-semibold text-slate-700 mb-1">{label}</label>
                <input
                  type="number"
                  step="any"
                  value={newVisit[key] ?? ""}
                  onChange={(e) => setNewVisit({ ...newVisit, [key]: e.target.value })}
                  className="mg-input"
                />
              </div>
            ))}
            <div className="sm:col-span-2">
              <label className="block font-semibold text-slate-700 mb-1">Symptoms</label>
              <input
                value={newVisit.symptoms}
                onChange={(e) => setNewVisit({ ...newVisit, symptoms: e.target.value })}
                className="mg-input"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block font-semibold text-slate-700 mb-1">
                Clinician Diagnosis / Impression
              </label>
              <input
                value={newVisit.clinician_diagnosis}
                onChange={(e) => setNewVisit({ ...newVisit, clinician_diagnosis: e.target.value })}
                className="mg-input"
              />
            </div>
            <div className="sm:col-span-4">
              <label className="block font-semibold text-slate-700 mb-1">Clinical Notes</label>
              <input
                value={newVisit.clinical_notes}
                onChange={(e) => setNewVisit({ ...newVisit, clinical_notes: e.target.value })}
                className="mg-input"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setShowAddVisit(false);
                setEditingVisitId(null);
              }}
              className="mg-btn-secondary text-xs"
            >
              Cancel
            </button>
            <button type="submit" className="mg-btn-primary text-xs">
              {editingVisitId ? "Save Revision" : "Save Visit & Update Twin"}
            </button>
          </div>
        </form>
      )}

      {tab === "workspace" && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 mg-card p-5 space-y-3 border-t-4 border-t-sky-500">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">
                  Longitudinal Biomarker Trajectory ({visits.length} visits)
                </h2>
                {latestVisit && (
                  <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                    Reliability: {latestVisit.reliability_score}/100
                  </span>
                )}
              </div>
              {visits.length === 0 ? (
                <div className="text-xs text-slate-500 py-10 text-center">
                  No visits recorded yet. Click "Record Visit" to begin longitudinal tracking.
                </div>
              ) : (
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trendData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <Line type="monotone" dataKey="SBP" stroke="#f43f5e" strokeWidth={2.5} />
                      <Line type="monotone" dataKey="Glucose" stroke="#0284c7" strokeWidth={2.5} />
                      <Line type="monotone" dataKey="LDL" stroke="#f59e0b" strokeWidth={2.5} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}

              {temporal && temporal.visit_count > 0 && (
                <div className="pt-2 border-t border-slate-100 grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                  {["systolic_bp", "fasting_glucose", "hba1c", "bmi"].map((m) => {
                    const info = temporal.measures?.[m];
                    if (!info) return null;
                    return (
                      <div key={m} className="p-2.5 rounded-xl bg-sky-50/70 border border-sky-200">
                        <div className="font-bold text-sky-900">{m}</div>
                        <div className="text-slate-700">
                          Curr: {info.current ?? "N/A"} | Slope: {info.slope}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Futuristic Gradient Digital Twin What-If Card */}
            <div className="rounded-2xl bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white p-5 space-y-3 shadow-lg">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-lg bg-cyan-500/20 border border-cyan-400/30 flex items-center justify-center">
                  <Cpu className="w-4 h-4 text-cyan-300" />
                </div>
                <h2 className="text-sm font-bold">{t("whatIfTitle")}</h2>
              </div>
              <p className="text-[11px] text-indigo-200/80">
                Adjust twin values to simulate model behavior without altering persisted visits.
              </p>
              <div className="grid grid-cols-2 gap-2 text-xs">
                {WHAT_IF_FIELDS.map(({ key, label }) => (
                  <div key={key}>
                    <label className="block text-[10px] font-medium text-indigo-200 mb-0.5">
                      {label}
                    </label>
                    <input
                      type="number"
                      step="any"
                      value={whatIf[key] ?? ""}
                      onChange={(e) => setWhatIf({ ...whatIf, [key]: e.target.value })}
                      className="w-full px-2.5 py-1.5 border border-white/15 bg-white/10 text-white rounded-lg text-xs focus:outline-none focus:ring-1 focus:ring-cyan-400"
                    />
                  </div>
                ))}
              </div>
              <button
                type="button"
                disabled={busy || visits.length === 0}
                onClick={() => runPredict({ useWhatIf: true, forcePredict: false })}
                className="w-full py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 to-sky-500 hover:from-cyan-400 hover:to-sky-400 text-white text-xs font-bold flex items-center justify-center gap-1.5 shadow-md disabled:opacity-60"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>{t("simulateWhatIf")}</span>
              </button>
            </div>
          </div>

          {prediction && (
            <div className="space-y-6">
              <div
                className={`rounded-2xl border p-4 shadow-sm ${
                  prediction.reliability.is_safe_to_predict
                    ? "bg-gradient-to-r from-emerald-50 to-teal-50 border-emerald-200"
                    : "bg-gradient-to-r from-rose-50 to-orange-50 border-rose-300"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <ShieldAlert
                      className={`w-5 h-5 ${
                        prediction.reliability.is_safe_to_predict
                          ? "text-emerald-700"
                          : "text-rose-700"
                      }`}
                    />
                    <div>
                      <div className="text-sm font-bold text-slate-900">
                        Data Reliability Score: {prediction.reliability.score}/100 (
                        {prediction.reliability.tier.toUpperCase()})
                      </div>
                      <div className="text-xs text-slate-700">{prediction.reliability.summary}</div>
                    </div>
                  </div>
                  {prediction.status === "low_reliability_warning" && (
                    <button
                      type="button"
                      onClick={() =>
                        runPredict({
                          useWhatIf: prediction.is_what_if_simulation,
                          forcePredict: true
                        })
                      }
                      className="px-3.5 py-1.5 rounded-xl bg-rose-700 text-white text-xs font-bold hover:bg-rose-800"
                    >
                      Override Gate & Compute Anyway
                    </button>
                  )}
                </div>
                {prediction.reliability.issues?.length > 0 && (
                  <ul className="mt-2 space-y-1 text-xs text-rose-900 list-disc pl-5">
                    {prediction.reliability.issues.map((issue, idx) => (
                      <li key={idx}>
                        <strong>{issue.field}</strong> ({issue.severity}): {issue.message} (-
                        {issue.deduction} pts)
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {prediction.early_risk_patterns?.early_warning_triggered && (
                <div className="bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-300 rounded-2xl p-4 space-y-2">
                  <div className="flex items-center gap-2 text-sm font-bold text-amber-950">
                    <AlertTriangle className="w-5 h-5 text-amber-700" />
                    <span>Early Multi-Indicator Deterioration Alert</span>
                  </div>
                  <p className="text-xs text-amber-900">{prediction.early_risk_patterns.summary}</p>
                </div>
              )}

              {prediction.predictions && (
                <>
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {["cardiovascular", "diabetes"].map((key) => {
                      const pr = prediction.predictions[key];
                      const pct = Math.round(pr.calibrated_probability * 100);
                      const barColor =
                        pr.risk_tier === "High"
                          ? "from-rose-500 to-pink-600"
                          : pr.risk_tier === "Medium"
                          ? "from-amber-500 to-orange-500"
                          : "from-emerald-500 to-teal-500";
                      return (
                        <div key={key} className="mg-card p-5 space-y-3 border-t-4 border-t-indigo-500">
                          <div className="flex items-center justify-between">
                            <h3 className="text-sm font-bold text-slate-900 capitalize">
                              {key} Risk Estimate
                            </h3>
                            <RiskBadge tier={pr.risk_tier} />
                          </div>
                          <div className="text-3xl font-extrabold text-slate-900">
                            {(pr.calibrated_probability * 100).toFixed(1)}%
                          </div>
                          <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                            <div
                              className={`h-full bg-gradient-to-r ${barColor}`}
                              style={{ width: `${Math.min(100, Math.max(4, pct))}%` }}
                            />
                          </div>
                          <div className="text-xs text-slate-600 space-y-1">
                            <div>
                              90% Conformal Interval:{" "}
                              <strong>
                                {(pr.probability_interval.lower * 100).toFixed(1)}% –{" "}
                                {(pr.probability_interval.upper * 100).toFixed(1)}%
                              </strong>
                            </div>
                            <div>Confidence: {pr.confidence_label}</div>
                            <div>
                              Model: <code className="text-indigo-700">{prediction.model_version}</code>
                            </div>
                          </div>
                          <div
                            className={`text-xs px-2.5 py-1.5 rounded-xl border ${
                              pr.ood.is_ood
                                ? "bg-purple-50 border-purple-200 text-purple-900 font-semibold"
                                : "bg-slate-50 border-slate-200 text-slate-600"
                            }`}
                          >
                            OOD Status: {pr.ood.is_ood ? "FLAGGED" : "In-Distribution"} (max |z| ={" "}
                            {pr.ood.max_abs_z})
                          </div>
                        </div>
                      );
                    })}

                    <div className="mg-card p-5 space-y-2 border-t-4 border-t-violet-500">
                      <h3 className="text-sm font-bold text-slate-900">
                        Decision Support Insights & Limitations
                      </h3>
                      <ul className="text-xs text-slate-700 space-y-1.5 list-disc pl-4">
                        {prediction.decision_support_insights.map((ins, i) => (
                          <li key={i}>{ins}</li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <ShapChart
                      title="Cardiovascular SHAP Feature Attributions"
                      contributions={prediction.explanations.cardiovascular.top_contributions}
                    />
                    <ShapChart
                      title="Diabetes SHAP Feature Attributions"
                      contributions={prediction.explanations.diabetes.top_contributions}
                    />
                  </div>

                  {prediction.counterfactuals && (
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                      <CounterfactualChart
                        title="Cardiovascular Counterfactual Sensitivity"
                        counterfactualData={prediction.counterfactuals.cardiovascular}
                      />
                      <CounterfactualChart
                        title="Diabetes Counterfactual Sensitivity"
                        counterfactualData={prediction.counterfactuals.diabetes}
                      />
                    </div>
                  )}

                  {prediction.knowledge_graph && (
                    <GraphExplorer graphData={prediction.knowledge_graph} />
                  )}

                  <form
                    onSubmit={handleQuickFeedback}
                    className="mg-card p-5 space-y-3 border-t-4 border-t-emerald-500"
                  >
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-bold text-slate-900">
                        Clinician Decision & Feedback (Audit #{prediction.audit_id})
                      </h3>
                      {feedbackMsg && (
                        <span className="text-xs font-bold text-emerald-700">{feedbackMsg}</span>
                      )}
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-xs">
                      <select
                        value={agreement}
                        onChange={(e) => setAgreement(e.target.value)}
                        className="mg-input"
                      >
                        <option value="agree">Agree</option>
                        <option value="uncertain">Uncertain</option>
                        <option value="disagree">Disagree</option>
                      </select>
                      <input
                        value={fbFollowUp}
                        onChange={(e) => setFbFollowUp(e.target.value)}
                        placeholder="Follow-up decision (e.g. ABPM, Repeat HbA1c)"
                        className="mg-input"
                      />
                      <input
                        value={fbNotes}
                        onChange={(e) => setFbNotes(e.target.value)}
                        placeholder="Clinical reasoning..."
                        className="mg-input"
                      />
                      <button type="submit" className="mg-btn-primary">
                        {t("submitReview")}
                      </button>
                    </div>
                  </form>
                </>
              )}
            </div>
          )}
        </>
      )}

      {tab === "visits" && (
        <div className="space-y-6">
          <div className="mg-card overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Vitals</th>
                  <th className="px-4 py-3">Labs</th>
                  <th className="px-4 py-3">Reliability</th>
                  <th className="px-4 py-3">Impression / Notes</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {visits.map((v) => (
                  <tr key={v.id} className="align-top hover:bg-sky-50/40">
                    <td className="px-4 py-3 font-semibold text-indigo-700">{v.visit_date}</td>
                    <td className="px-4 py-3">
                      BP: {v.systolic_bp}/{v.diastolic_bp} · HR: {v.heart_rate ?? "-"} · BMI:{" "}
                      {v.bmi ?? "-"}
                    </td>
                    <td className="px-4 py-3">
                      Glu: {v.fasting_glucose ?? "-"} · HbA1c: {v.hba1c ?? "-"} · LDL:{" "}
                      {v.ldl_cholesterol ?? "-"}
                    </td>
                    <td className="px-4 py-3 font-bold">{v.reliability_score}/100</td>
                    <td className="px-4 py-3">
                      {v.clinician_diagnosis && (
                        <div className="font-semibold">{v.clinician_diagnosis}</div>
                      )}
                      <div className="text-slate-600">{v.clinical_notes || "-"}</div>
                      {revisionsByVisit[v.id] && (
                        <div className="mt-2 p-2.5 rounded-xl bg-amber-50/60 border border-amber-200 space-y-1">
                          <div className="font-semibold text-amber-950">Revision History:</div>
                          {revisionsByVisit[v.id].length === 0 ? (
                            <div className="text-slate-500">No edits recorded.</div>
                          ) : (
                            revisionsByVisit[v.id].map((r) => (
                              <div key={r.id} className="text-[11px] text-slate-700">
                                • {r.editor_email} ({new Date(r.created_at).toLocaleString()}):{" "}
                                <em>{r.change_reason}</em> — changed{" "}
                                {Object.keys(r.new_values_json).join(", ")}
                              </div>
                            ))
                          )}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right space-x-1 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => startEditVisit(v)}
                        className="mg-btn-secondary py-1 px-2 text-xs"
                      >
                        <Edit3 className="w-3 h-3" />
                        <span>Revise</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => loadRevisions(v.id)}
                        className="mg-btn-secondary py-1 px-2 text-xs"
                      >
                        <History className="w-3 h-3" />
                        <span>History</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {visits.length >= 2 && (
            <div className="mg-card p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <GitCompare className="w-4 h-4 text-sky-600" />
                  <span>Digital Health Twin Visit-to-Visit Diff</span>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <select
                    value={diffFrom}
                    onChange={(e) => setDiffFrom(e.target.value)}
                    className="px-3 py-1.5 border border-slate-200 rounded-xl bg-white"
                  >
                    {visits.map((v, i) => (
                      <option key={v.id} value={v.id}>
                        Visit {i + 1} ({v.visit_date})
                      </option>
                    ))}
                  </select>
                  <span>→</span>
                  <select
                    value={diffTo}
                    onChange={(e) => setDiffTo(e.target.value)}
                    className="px-3 py-1.5 border border-slate-200 rounded-xl bg-white"
                  >
                    {visits.map((v, i) => (
                      <option key={v.id} value={v.id}>
                        Visit {i + 1} ({v.visit_date})
                      </option>
                    ))}
                  </select>
                  <button type="button" onClick={handleComputeDiff} className="mg-btn-primary py-1.5">
                    Compare Twins
                  </button>
                </div>
              </div>

              {diffResult && (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left border border-slate-200 rounded-xl overflow-hidden">
                    <thead className="bg-slate-50">
                      <tr>
                        <th className="p-2 border-b">Biomarker / Field</th>
                        <th className="p-2 border-b">Before</th>
                        <th className="p-2 border-b">After</th>
                        <th className="p-2 border-b">Delta</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {diffResult.changes.map((c) => (
                        <tr key={c.field}>
                          <td className="p-2 font-medium">{c.field}</td>
                          <td className="p-2">{c.before ?? "N/A"}</td>
                          <td className="p-2">{c.after ?? "N/A"}</td>
                          <td className="p-2 font-bold text-indigo-700">
                            {c.delta != null ? `${c.delta >= 0 ? "+" : ""}${c.delta}` : c.direction}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {tab === "history" && (
        <div className="space-y-6 text-xs">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="mg-card p-5 space-y-4 border-t-4 border-t-sky-500">
              <h2 className="text-sm font-bold text-slate-900">Documented Medical Conditions</h2>
              <form onSubmit={handleAddCondition} className="flex flex-wrap gap-2">
                <input
                  required
                  value={condForm.condition_name}
                  onChange={(e) => setCondForm({ ...condForm, condition_name: e.target.value })}
                  placeholder="Condition name"
                  className="mg-input flex-1"
                />
                <input
                  value={condForm.icd10_code}
                  onChange={(e) => setCondForm({ ...condForm, icd10_code: e.target.value })}
                  placeholder="ICD-10 (e.g. I10)"
                  className="mg-input w-32"
                />
                <button type="submit" className="mg-btn-primary">
                  Add
                </button>
              </form>
              <div className="space-y-2">
                {conditions.length === 0 ? (
                  <div className="text-slate-500">No conditions documented.</div>
                ) : (
                  conditions.map((c) => (
                    <div key={c.id} className="p-3 rounded-xl bg-sky-50/50 border border-sky-200">
                      <div className="font-semibold">
                        {c.condition_name} {c.icd10_code ? `(${c.icd10_code})` : ""}
                      </div>
                      <div className="text-slate-500 uppercase">{c.status}</div>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="mg-card p-5 space-y-4 border-t-4 border-t-rose-500">
              <h2 className="text-sm font-bold text-slate-900">Recorded Allergies</h2>
              <form onSubmit={handleAddAllergy} className="flex flex-wrap gap-2">
                <input
                  required
                  value={allergyForm.allergen}
                  onChange={(e) => setAllergyForm({ ...allergyForm, allergen: e.target.value })}
                  placeholder="Allergen"
                  className="mg-input flex-1"
                />
                <input
                  value={allergyForm.reaction}
                  onChange={(e) => setAllergyForm({ ...allergyForm, reaction: e.target.value })}
                  placeholder="Reaction"
                  className="mg-input w-32"
                />
                <select
                  value={allergyForm.severity}
                  onChange={(e) => setAllergyForm({ ...allergyForm, severity: e.target.value })}
                  className="mg-input w-28"
                >
                  <option value="mild">Mild</option>
                  <option value="moderate">Moderate</option>
                  <option value="severe">Severe</option>
                </select>
                <button type="submit" className="mg-btn-primary">
                  Add
                </button>
              </form>
              <div className="space-y-2">
                {allergies.length === 0 ? (
                  <div className="text-slate-500">No allergies documented.</div>
                ) : (
                  allergies.map((a) => (
                    <div key={a.id} className="p-3 rounded-xl bg-rose-50 border border-rose-200">
                      <div className="font-semibold text-rose-900">
                        {a.allergen} ({a.severity})
                      </div>
                      {a.reaction && <div className="text-rose-800">{a.reaction}</div>}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          <div className="mg-card p-5 space-y-4 border-t-4 border-t-indigo-500">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <h2 className="text-sm font-bold text-slate-900">
                Medications & Prescriptions ({medications.length})
              </h2>
              <span className="text-[11px] text-slate-500">
                Automatic allergy cross-check runs on every clinician prescription entry.
              </span>
            </div>
            <form onSubmit={handleAddMedication} className="grid grid-cols-1 sm:grid-cols-6 gap-2 items-end">
              <input
                required
                value={medForm.medication_name}
                onChange={(e) => setMedForm({ ...medForm, medication_name: e.target.value })}
                placeholder="Medication name (e.g. Metformin)"
                className="mg-input sm:col-span-2"
              />
              <input
                required
                value={medForm.dosage}
                onChange={(e) => setMedForm({ ...medForm, dosage: e.target.value })}
                placeholder="Dosage (e.g. 500 mg)"
                className="mg-input"
              />
              <input
                required
                value={medForm.frequency}
                onChange={(e) => setMedForm({ ...medForm, frequency: e.target.value })}
                placeholder="Frequency (e.g. BID)"
                className="mg-input"
              />
              <input
                type="date"
                required
                value={medForm.start_date}
                onChange={(e) => setMedForm({ ...medForm, start_date: e.target.value })}
                className="mg-input"
              />
              <button type="submit" className="mg-btn-primary">
                Record Rx
              </button>
              <label className="sm:col-span-6 inline-flex items-center gap-1.5 text-[11px] text-slate-600">
                <input
                  type="checkbox"
                  checked={medForm.acknowledge_allergy_risk}
                  onChange={(e) =>
                    setMedForm({ ...medForm, acknowledge_allergy_risk: e.target.checked })
                  }
                />
                Override/acknowledge documented allergy warning after clinical review
              </label>
            </form>
            <div className="space-y-2">
              {medications.length === 0 ? (
                <div className="text-slate-500">No medications recorded.</div>
              ) : (
                medications.map((m) => (
                  <div
                    key={m.id}
                    className="p-3 rounded-xl border border-slate-200 flex items-center justify-between gap-3 flex-wrap bg-slate-50/50"
                  >
                    <div>
                      <div className="font-semibold text-slate-900">
                        {m.medication_name} · {m.dosage} · {m.frequency} ({m.route})
                      </div>
                      <div className="text-slate-500">
                        Status: <span className="font-semibold uppercase">{m.status}</span> · Start:{" "}
                        {m.start_date} {m.end_date ? `· End: ${m.end_date}` : ""} · Prescribed by{" "}
                        {m.prescribed_by_email}
                      </div>
                      {m.allergy_warning && (
                        <div className="mt-1 text-rose-700 font-semibold">{m.allergy_warning}</div>
                      )}
                    </div>
                    {m.status === "active" && (
                      <button
                        type="button"
                        onClick={() => handleDiscontinueMedication(m.id)}
                        className="px-3 py-1.5 rounded-lg bg-rose-50 text-rose-700 font-semibold hover:bg-rose-100"
                      >
                        Discontinue
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "documents" && (
        <div className="space-y-6 text-xs">
          <form
            onSubmit={handleUploadDoc}
            className="mg-card p-5 grid grid-cols-1 sm:grid-cols-5 gap-3 items-end border-t-4 border-t-emerald-500"
          >
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Document Title</label>
              <input
                required
                value={uploadTitle}
                onChange={(e) => setUploadTitle(e.target.value)}
                placeholder="Lipid Panel Lab Report"
                className="mg-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Category</label>
              <select
                value={uploadCategory}
                onChange={(e) => setUploadCategory(e.target.value)}
                className="mg-input"
              >
                <option value="lab_report">Lab Report</option>
                <option value="medical_document">Medical Document</option>
                <option value="prescription">Prescription</option>
                <option value="discharge_summary">Discharge Summary</option>
                <option value="imaging">Imaging Report</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">
                File (PDF/PNG/JPG/CSV/TXT)
              </label>
              <input
                type="file"
                required
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="w-full text-[11px]"
              />
            </div>
            <label className="inline-flex items-center gap-1.5 pb-2 font-medium">
              <input
                type="checkbox"
                checked={uploadReleased}
                onChange={(e) => setUploadReleased(e.target.checked)}
              />
              Release to Patient Portal
            </label>
            <button type="submit" className="mg-btn-primary">
              <Upload className="w-4 h-4" />
              <span>Upload</span>
            </button>
          </form>

          <div className="mg-card divide-y divide-slate-200">
            {documents.length === 0 ? (
              <div className="p-8 text-center text-slate-500">No medical documents uploaded yet.</div>
            ) : (
              documents.map((d) => (
                <div key={d.id} className="p-4 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <FileText className="w-5 h-5 text-emerald-600" />
                    <div>
                      <div className="font-semibold text-slate-900">{d.title}</div>
                      <div className="text-slate-500">
                        {d.category} · {d.original_filename} · {(d.file_size_bytes / 1024).toFixed(1)} KB ·
                        Uploaded by {d.uploaded_by_email} ·{" "}
                        {d.is_released_to_patient ? "Released to Portal" : "Clinician Only"}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleExtractLab(d.id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-indigo-50 text-indigo-700 font-semibold hover:bg-indigo-100"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      <span>Extract Labs (OCR)</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => api.downloadDocument(d.id, d.original_filename)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-emerald-50 text-emerald-700 font-semibold"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>Download</span>
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          {labExtractions.length > 0 && (
            <div className="mg-card p-5 space-y-4 border-t-4 border-t-amber-500">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h3 className="text-sm font-bold text-slate-900">
                  OCR / Lab Extraction Staging & Reference-Range Review ({labExtractions.length})
                </h3>
                <span className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 px-2.5 py-1 rounded-full font-semibold">
                  OCR values are never committed until verified by a clinician
                </span>
              </div>
              {labExtractions.map((ext) => {
                const editMap = labEditValues[ext.id] || ext.extracted_values || {};
                const latestVisitId = visits.length > 0 ? visits[visits.length - 1].id : null;
                return (
                  <div key={ext.id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
                    <div className="flex items-center justify-between flex-wrap gap-2">
                      <span className="font-bold text-slate-900">
                        Extraction #{ext.id} (Doc #{ext.document_id}) · Engine: {ext.extraction_engine}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          ext.status === "verified"
                            ? "bg-emerald-100 text-emerald-800"
                            : ext.status === "rejected"
                            ? "bg-rose-100 text-rose-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {ext.status}
                      </span>
                    </div>
                    {!ext.ocr_available && (
                      <div className="text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-2">
                        Image OCR binary (Tesseract) is not installed on this host; enter values manually below for verification.
                      </div>
                    )}
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                      {[
                        "fasting_glucose",
                        "hba1c",
                        "total_cholesterol",
                        "ldl_cholesterol",
                        "hdl_cholesterol",
                        "triglycerides",
                        "creatinine"
                      ].map((k) => {
                        const flag = (ext.reference_flags || {})[k];
                        return (
                          <div key={k} className="p-2 rounded-lg bg-white border border-slate-200">
                            <div className="flex items-center justify-between gap-1 mb-1">
                              <span className="font-semibold text-slate-700">{k}</span>
                              {flag && (
                                <span
                                  className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${
                                    flag.is_abnormal
                                      ? "bg-rose-100 text-rose-800"
                                      : "bg-emerald-100 text-emerald-800"
                                  }`}
                                >
                                  {flag.status}
                                </span>
                              )}
                            </div>
                            <input
                              type="number"
                              step="any"
                              disabled={ext.status !== "pending_review"}
                              value={editMap[k] ?? ""}
                              onChange={(e) =>
                                setLabEditValues((prev) => ({
                                  ...prev,
                                  [ext.id]: { ...editMap, [k]: e.target.value }
                                }))
                              }
                              className="mg-input py-1"
                              placeholder={flag?.reference_range || "value"}
                            />
                          </div>
                        );
                      })}
                    </div>
                    {ext.status === "pending_review" && (
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => handleVerifyLab(ext.id, "verify", latestVisitId)}
                          className="mg-btn-primary"
                        >
                          Verify & Commit to {latestVisitId ? `Visit #${latestVisitId}` : "New Visit"}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleVerifyLab(ext.id, "reject", null)}
                          className="mg-btn-secondary"
                        >
                          Reject Extraction
                        </button>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {tab === "fhir" && (
        <div className="mg-card p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-900">HL7 FHIR R4 Interoperability Resources</h2>
          <pre className="text-[11px] bg-slate-900 text-cyan-100 p-4 rounded-xl overflow-x-auto max-h-96">
            {JSON.stringify(fhirBundle, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
