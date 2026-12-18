import { useEffect, useRef, useState } from "react";
import { Activity, AlertTriangle, Radio, Save, Sliders, Sparkles } from "lucide-react";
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
import { api, getToken } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { useAuth } from "../hooks/useAuth";

export function MonitoringPage() {
  const { user } = useAuth();
  const isPatient = user?.role === "patient";

  const [patients, setPatients] = useState([]);
  const [patientId, setPatientId] = useState("");
  const [readings, setReadings] = useState([]);
  const [thresholds, setThresholds] = useState(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [manual, setManual] = useState({
    heart_rate: "78",
    systolic_bp: "126",
    diastolic_bp: "80",
    oxygen_saturation: "98",
    body_temperature: "36.8",
    blood_glucose: "110"
  });
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const wsRef = useRef(null);

  async function initPatients() {
    setError("");
    try {
      if (isPatient) {
        const portal = await api.portalSummary();
        if (portal.linked && portal.patient) {
          setPatientId(String(portal.patient.id));
        }
      } else {
        const list = await api.listPatients({ limit: 200 });
        setPatients(list);
        if (list.length > 0 && !patientId) {
          setPatientId(String(list[0].id));
        }
      }
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadTelemetry(pid) {
    if (!pid) return;
    setError("");
    try {
      const data = await api.getTelemetry(pid);
      setReadings(data.readings || []);
      setThresholds(data.thresholds || null);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    initPatients();
  }, []);

  useEffect(() => {
    if (!patientId) return;
    loadTelemetry(patientId);

    const token = getToken();
    const base = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(
      /^http/,
      "ws"
    );
    try {
      const ws = new WebSocket(`${base}/api/v1/monitoring/ws/${patientId}?token=${encodeURIComponent(token || "")}`);
      wsRef.current = ws;
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
      ws.onmessage = (ev) => {
        try {
          const parsed = JSON.parse(ev.data);
          if (parsed.event === "telemetry_update" && parsed.data) {
            setReadings((prev) => [...prev.slice(-39), parsed.data]);
          }
        } catch {
          // ignore malformed event
        }
      };
      return () => {
        ws.close();
      };
    } catch {
      setWsConnected(false);
    }
  }, [patientId]);

  async function handleManualSubmit(e) {
    e.preventDefault();
    if (!patientId) return;
    setError("");
    setMsg("");
    try {
      const payload = { source_type: "manual" };
      Object.entries(manual).forEach(([k, v]) => {
        if (v !== "") payload[k] = Number(v);
      });
      const res = await api.ingestTelemetry(patientId, payload);
      setMsg(
        res.is_abnormal
          ? `Recorded manual vitals — ABNORMAL thresholds triggered: ${res.abnormal_flags.join("; ")}`
          : "Manual vital reading recorded."
      );
      if (!wsConnected) await loadTelemetry(patientId);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSimulate(triggerAbnormal) {
    if (!patientId) return;
    setError("");
    setMsg("");
    try {
      const res = await api.simulateTelemetry(patientId, triggerAbnormal);
      setMsg(
        `[SIMULATED DEVICE] Reading ingested (HR=${res.heart_rate}, SBP=${res.systolic_bp}, SpO2=${res.oxygen_saturation}%)${
          res.is_abnormal ? ` — Alert triggered: ${res.abnormal_flags.join("; ")}` : ""
        }`
      );
      if (!wsConnected) await loadTelemetry(patientId);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveThresholds(e) {
    e.preventDefault();
    if (!patientId || !thresholds) return;
    setError("");
    setMsg("");
    try {
      await api.updateMonitoringThresholds(patientId, thresholds);
      setMsg("Clinician monitoring thresholds saved.");
      await loadTelemetry(patientId);
    } catch (err) {
      setError(err.message);
    }
  }

  const chartData = readings.map((r) => ({
    time: new Date(r.measured_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
    HR: r.heart_rate,
    SBP: r.systolic_bp,
    SpO2: r.oxygen_saturation,
    Glucose: r.blood_glucose
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Real-Time Patient Vital Monitoring"
        subtitle="Live WebSocket vital telemetry, manual nurse/patient readings, external device adapter intake, and explicitly labeled simulator testing."
        icon={Activity}
        theme="rose"
        actions={
          <div className="flex items-center gap-2 flex-wrap">
            <span
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold border ${
                wsConnected
                  ? "bg-emerald-500/20 border-emerald-300/40 text-white"
                  : "bg-white/15 border-white/25 text-white/80"
              }`}
            >
              <Radio className="w-3.5 h-3.5" />
              <span>{wsConnected ? "Live WebSocket Connected" : "REST Polling Ready"}</span>
            </span>
            {!isPatient && (
              <>
                <button
                  type="button"
                  onClick={() => handleSimulate(false)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 border border-white/25 text-white text-xs font-bold"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Simulate Normal Pulse</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleSimulate(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white text-rose-700 hover:bg-rose-50 text-xs font-bold shadow-sm"
                >
                  <AlertTriangle className="w-3.5 h-3.5" />
                  <span>Simulate Abnormal Alert</span>
                </button>
              </>
            )}
          </div>
        }
      />

      {!isPatient && (
        <div className="mg-card p-4 flex flex-wrap items-center gap-3 text-xs">
          <label className="font-bold text-slate-700">Monitored Patient:</label>
          <select
            value={patientId}
            onChange={(e) => setPatientId(e.target.value)}
            className="mg-input max-w-sm"
          >
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name} ({p.external_code})
              </option>
            ))}
          </select>
        </div>
      )}

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-xs">
          {error}
        </div>
      )}
      {msg && (
        <div className="bg-sky-50 border border-sky-200 text-sky-900 rounded-xl p-3 text-xs font-medium">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 mg-card p-5 space-y-3 border-t-4 border-t-rose-500">
          <h2 className="text-sm font-bold text-slate-900">Live Telemetry Stream ({readings.length} readings)</h2>
          {chartData.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-xs text-slate-500">
              No telemetry points recorded yet. Record a manual vital or trigger a labeled simulation.
            </div>
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Line type="monotone" dataKey="HR" stroke="#f43f5e" strokeWidth={2} />
                  <Line type="monotone" dataKey="SBP" stroke="#6366f1" strokeWidth={2} />
                  <Line type="monotone" dataKey="SpO2" stroke="#10b981" strokeWidth={2} />
                  <Line type="monotone" dataKey="Glucose" stroke="#f59e0b" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="space-y-4 text-xs">
          <form onSubmit={handleManualSubmit} className="mg-card p-5 space-y-3 border-t-4 border-t-sky-500">
            <h2 className="text-sm font-bold text-slate-900">Record Manual Vital Measurement</h2>
            <div className="grid grid-cols-2 gap-2">
              {[
                ["heart_rate", "Heart Rate (bpm)"],
                ["systolic_bp", "Systolic BP (mmHg)"],
                ["diastolic_bp", "Diastolic BP (mmHg)"],
                ["oxygen_saturation", "SpO2 (%)"],
                ["body_temperature", "Temp (°C)"],
                ["blood_glucose", "Glucose (mg/dL)"]
              ].map(([k, lbl]) => (
                <div key={k}>
                  <label className="block font-semibold text-slate-700 mb-0.5">{lbl}</label>
                  <input
                    type="number"
                    step="any"
                    value={manual[k]}
                    onChange={(e) => setManual({ ...manual, [k]: e.target.value })}
                    className="mg-input py-1"
                  />
                </div>
              ))}
            </div>
            <button type="submit" className="mg-btn-primary w-full">
              <Save className="w-3.5 h-3.5" />
              <span>Record Manual Reading</span>
            </button>
          </form>

          {!isPatient && thresholds && (
            <form onSubmit={handleSaveThresholds} className="mg-card p-5 space-y-2 border-t-4 border-t-indigo-500">
              <div className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                <Sliders className="w-4 h-4 text-indigo-600" />
                <span>Clinician Alert Thresholds</span>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {[
                  ["hr_min", "HR Min"],
                  ["hr_max", "HR Max"],
                  ["sbp_max", "SBP Max"],
                  ["spo2_min", "SpO2 Min %"],
                  ["temp_max", "Temp Max °C"],
                  ["glucose_max", "Glucose Max"]
                ].map(([k, lbl]) => (
                  <div key={k}>
                    <label className="block font-semibold text-slate-600 mb-0.5">{lbl}</label>
                    <input
                      type="number"
                      step="any"
                      value={thresholds[k] ?? ""}
                      onChange={(e) => setThresholds({ ...thresholds, [k]: Number(e.target.value) })}
                      className="mg-input py-1"
                    />
                  </div>
                ))}
              </div>
              <button type="submit" className="mg-btn-secondary w-full">
                Save Reviewed Thresholds
              </button>
            </form>
          )}
        </div>
      </div>

      <div className="mg-card overflow-hidden">
        <div className="p-4 border-b border-slate-200 font-bold text-sm text-slate-900">
          Timestamped Telemetry Ledger
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="p-3">Measured At</th>
                <th className="p-3">Source</th>
                <th className="p-3">HR</th>
                <th className="p-3">BP</th>
                <th className="p-3">SpO2</th>
                <th className="p-3">Temp</th>
                <th className="p-3">Glucose</th>
                <th className="p-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {readings.slice().reverse().map((r) => (
                <tr key={r.id} className="hover:bg-rose-50/30">
                  <td className="p-3">{new Date(r.measured_at).toLocaleString()}</td>
                  <td className="p-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                        r.is_simulated
                          ? "bg-amber-100 text-amber-900 border border-amber-300"
                          : r.source_type === "external_device"
                          ? "bg-indigo-100 text-indigo-800"
                          : "bg-sky-100 text-sky-800"
                      }`}
                    >
                      {r.is_simulated ? "SIMULATED DEVICE" : r.source_type}
                    </span>
                  </td>
                  <td className="p-3 font-medium">{r.heart_rate ?? "—"}</td>
                  <td className="p-3">{r.systolic_bp ? `${r.systolic_bp}/${r.diastolic_bp ?? "—"}` : "—"}</td>
                  <td className="p-3">{r.oxygen_saturation != null ? `${r.oxygen_saturation}%` : "—"}</td>
                  <td className="p-3">{r.body_temperature != null ? `${r.body_temperature}°C` : "—"}</td>
                  <td className="p-3">{r.blood_glucose ?? "—"}</td>
                  <td className="p-3">
                    {r.is_abnormal ? (
                      <span className="text-rose-700 font-bold">{r.abnormal_flags.join("; ")}</span>
                    ) : (
                      <span className="text-emerald-700 font-semibold">Within Bounds</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
