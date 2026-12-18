import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Edit3, Plus, Search, UserMinus, UserPlus, Users } from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { RiskBadge } from "../components/RiskBadge";
import { useI18n } from "../hooks/useI18n";
import { validatePatientForm } from "../utils/validation";

const INITIAL_FORM = {
  external_code: "",
  mrn: "",
  full_name: "",
  date_of_birth: "",
  age: 55,
  sex: 0,
  phone: "",
  email: "",
  address: "",
  emergency_contact_name: "",
  emergency_contact_phone: "",
  smoking_status: 0,
  family_history_cvd: 0,
  family_history_diabetes: 0,
  pregnancies: 0,
  consent_status: "granted",
  notes: ""
};

const AVATAR_GRADIENTS = [
  "from-sky-500 to-blue-600",
  "from-emerald-500 to-teal-600",
  "from-violet-500 to-purple-600",
  "from-amber-500 to-orange-600",
  "from-rose-500 to-pink-600"
];

export function PatientsPage() {
  const { t } = useI18n();
  const [patients, setPatients] = useState([]);
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [sortBy, setSortBy] = useState("id");
  const [sortDir, setSortDir] = useState("asc");
  const [includeInactive, setIncludeInactive] = useState(false);
  const [page, setPage] = useState(0);
  const pageSize = 15;

  const [showCreate, setShowCreate] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(INITIAL_FORM);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [loading, setLoading] = useState(true);

  async function loadPatients(opts = {}) {
    setLoading(true);
    setError("");
    try {
      const data = await api.listPatients({
        search: opts.search ?? search,
        risk_tier: opts.riskFilter ?? riskFilter,
        sort_by: opts.sortBy ?? sortBy,
        sort_dir: opts.sortDir ?? sortDir,
        include_inactive: opts.includeInactive ?? includeInactive,
        skip: (opts.page ?? page) * pageSize,
        limit: pageSize
      });
      setPatients(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadPatients();
  }, [riskFilter, sortBy, sortDir, includeInactive, page]);

  async function handleSavePatient(e) {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const valErr = validatePatientForm(form);
    if (valErr) {
      setError(valErr);
      return;
    }

    const payload = {
      ...form,
      mrn: form.mrn || form.external_code,
      date_of_birth: form.date_of_birth || null,
      phone: form.phone || null,
      email: form.email || null,
      address: form.address || null,
      emergency_contact_name: form.emergency_contact_name || null,
      emergency_contact_phone: form.emergency_contact_phone || null,
      age: Number(form.age),
      sex: Number(form.sex),
      smoking_status: Number(form.smoking_status),
      family_history_cvd: Number(form.family_history_cvd),
      family_history_diabetes: Number(form.family_history_diabetes),
      pregnancies: Number(form.pregnancies)
    };

    try {
      if (editingId) {
        const { external_code, ...updatePayload } = payload;
        await api.updatePatient(editingId, updatePayload);
        setSuccessMsg("Patient record updated.");
      } else {
        await api.createPatient(payload);
        setSuccessMsg("Patient registered.");
      }
      setForm(INITIAL_FORM);
      setShowCreate(false);
      setEditingId(null);
      await loadPatients();
    } catch (err) {
      setError(err.message);
    }
  }

  function startEdit(p) {
    setEditingId(p.id);
    setShowCreate(true);
    setForm({
      external_code: p.external_code,
      mrn: p.mrn || p.external_code,
      full_name: p.full_name,
      date_of_birth: p.date_of_birth || "",
      age: p.age,
      sex: p.sex,
      phone: p.phone || "",
      email: p.email || "",
      address: p.address || "",
      emergency_contact_name: p.emergency_contact_name || "",
      emergency_contact_phone: p.emergency_contact_phone || "",
      smoking_status: p.smoking_status,
      family_history_cvd: p.family_history_cvd,
      family_history_diabetes: p.family_history_diabetes,
      pregnancies: p.pregnancies,
      consent_status: p.consent_status || "granted",
      notes: p.notes || ""
    });
  }

  async function handleDeactivate(p) {
    const reason = window.prompt(
      `Deactivate patient ${p.full_name} according to retention policy? Enter reason:`,
      "Transferred care / archived"
    );
    if (!reason) return;
    try {
      await api.deactivatePatient(p.id, reason);
      setSuccessMsg(`Patient ${p.external_code} deactivated.`);
      await loadPatients();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("patientsTitle")}
        subtitle={t("patientsSubtitle")}
        icon={Users}
        theme="indigo"
        actions={
          <>
            <button
              type="button"
              onClick={() => api.downloadCohortCsv().catch((e) => setError(e.message))}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 border border-white/25 text-white text-xs font-semibold backdrop-blur-sm"
            >
              <Download className="w-4 h-4" />
              <span>{t("exportCsv")}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setEditingId(null);
                setForm(INITIAL_FORM);
                setShowCreate((v) => !v);
              }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white text-indigo-700 hover:bg-indigo-50 text-xs sm:text-sm font-bold shadow-sm"
            >
              <UserPlus className="w-4 h-4" />
              <span>{t("registerPatient")}</span>
            </button>
          </>
        }
      />

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-xs">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl p-3 text-xs">
          {successMsg}
        </div>
      )}

      {showCreate && (
        <form onSubmit={handleSavePatient} className="mg-card p-5 space-y-4 border-t-4 border-t-indigo-500">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Plus className="w-4 h-4 text-indigo-600" />
            <span>{editingId ? t("editPatient") : t("registerNewPatient")}</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">External Code / MRN</label>
              <input
                required
                disabled={Boolean(editingId)}
                value={form.external_code}
                onChange={(e) => setForm({ ...form, external_code: e.target.value })}
                placeholder="SYN-2001"
                className="mg-input disabled:bg-slate-100"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Full Name</label>
              <input
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                placeholder="Robin Chen (Synthetic)"
                className="mg-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Date of Birth</label>
              <input
                type="date"
                value={form.date_of_birth}
                onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })}
                className="mg-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Age (years)</label>
              <input
                type="number"
                required
                min={18}
                max={115}
                value={form.age}
                onChange={(e) => setForm({ ...form, age: e.target.value })}
                className="mg-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Sex</label>
              <select
                value={form.sex}
                onChange={(e) => setForm({ ...form, sex: e.target.value })}
                className="mg-input"
              >
                <option value={0}>Female (0)</option>
                <option value={1}>Male (1)</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Smoking Status</label>
              <select
                value={form.smoking_status}
                onChange={(e) => setForm({ ...form, smoking_status: e.target.value })}
                className="mg-input"
              >
                <option value={0}>Never</option>
                <option value={1}>Former</option>
                <option value={2}>Current</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Phone</label>
              <input
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="+91-98..."
                className="mg-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Email</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="mg-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Consent Status</label>
              <select
                value={form.consent_status}
                onChange={(e) => setForm({ ...form, consent_status: e.target.value })}
                className="mg-input"
              >
                <option value="granted">Granted</option>
                <option value="pending">Pending</option>
                <option value="withdrawn">Withdrawn</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Emergency Contact Name</label>
              <input
                value={form.emergency_contact_name}
                onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })}
                className="mg-input"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Emergency Contact Phone</label>
              <input
                value={form.emergency_contact_phone}
                onChange={(e) => setForm({ ...form, emergency_contact_phone: e.target.value })}
                className="mg-input"
              />
            </div>
            <div className="flex items-end gap-4 pb-2">
              <label className="inline-flex items-center gap-1.5 font-medium">
                <input
                  type="checkbox"
                  checked={Boolean(Number(form.family_history_cvd))}
                  onChange={(e) => setForm({ ...form, family_history_cvd: e.target.checked ? 1 : 0 })}
                />
                Family Hx CVD
              </label>
              <label className="inline-flex items-center gap-1.5 font-medium">
                <input
                  type="checkbox"
                  checked={Boolean(Number(form.family_history_diabetes))}
                  onChange={(e) =>
                    setForm({ ...form, family_history_diabetes: e.target.checked ? 1 : 0 })
                  }
                />
                Family Hx Diabetes
              </label>
            </div>
            <div className="sm:col-span-3">
              <label className="block font-semibold text-slate-700 mb-1">Clinical Notes / History</label>
              <input
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                className="mg-input"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setShowCreate(false);
                setEditingId(null);
              }}
              className="mg-btn-secondary text-xs"
            >
              {t("cancel")}
            </button>
            <button type="submit" className="mg-btn-primary text-xs">
              {editingId ? t("updatePatient") : t("savePatient")}
            </button>
          </div>
        </form>
      )}

      <div className="mg-card overflow-hidden">
        <div className="p-4 border-b border-slate-200/80 bg-gradient-to-r from-slate-50 to-indigo-50/40 flex flex-wrap items-center gap-3 text-xs">
          <div className="flex items-center gap-2 flex-1 min-w-[200px] bg-white px-3 py-1.5 rounded-xl border border-slate-200">
            <Search className="w-4 h-4 text-indigo-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                const val = e.target.value;
                setSearch(val);
                setPage(0);
                loadPatients({ search: val, page: 0 });
              }}
              placeholder="Search by name, MRN, or code..."
              className="w-full text-sm focus:outline-none bg-transparent"
            />
          </div>
          <select
            value={riskFilter}
            onChange={(e) => {
              setPage(0);
              setRiskFilter(e.target.value);
            }}
            className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
          >
            <option value="">All Risk Tiers</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
            <option value="Unassessed">Unassessed</option>
          </select>
          <select
            value={`${sortBy}:${sortDir}`}
            onChange={(e) => {
              const [sb, sd] = e.target.value.split(":");
              setSortBy(sb);
              setSortDir(sd);
            }}
            className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
          >
            <option value="id:asc">Order: ID Asc</option>
            <option value="full_name:asc">Name (A-Z)</option>
            <option value="age:desc">Age (High-Low)</option>
            <option value="created_at:desc">Newest First</option>
          </select>
          <label className="inline-flex items-center gap-1.5 text-slate-700 font-medium">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(e) => setIncludeInactive(e.target.checked)}
            />
            {t("showInactive")}
          </label>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50/90 text-xs text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3">MRN / Code</th>
                <th className="px-4 py-3">Patient</th>
                <th className="px-4 py-3">Demographics</th>
                <th className="px-4 py-3">Visits</th>
                <th className="px-4 py-3">Risk Tier</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/70">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    Loading patients...
                  </td>
                </tr>
              ) : patients.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No matching patient records found.
                  </td>
                </tr>
              ) : (
                patients.map((p, idx) => {
                  const initials = p.full_name
                    .split(" ")
                    .map((s) => s[0])
                    .join("")
                    .slice(0, 2)
                    .toUpperCase();
                  const avGrad = AVATAR_GRADIENTS[idx % AVATAR_GRADIENTS.length];
                  return (
                    <tr
                      key={p.id}
                      className={`hover:bg-sky-50/50 transition-colors ${!p.is_active ? "opacity-60" : ""}`}
                    >
                      <td className="px-4 py-3 font-mono text-xs text-indigo-700 font-semibold">
                        {p.mrn || p.external_code}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-3">
                          <div
                            className={`w-8 h-8 rounded-full bg-gradient-to-br ${avGrad} text-white text-xs font-bold flex items-center justify-center shrink-0 shadow-xs`}
                          >
                            {initials}
                          </div>
                          <div>
                            <Link
                              to={`/patients/${p.id}`}
                              className="font-semibold text-slate-900 hover:text-sky-700 hover:underline"
                            >
                              {p.full_name}
                            </Link>
                            {!p.is_active && (
                              <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-slate-200 text-slate-700">
                                Inactive
                              </span>
                            )}
                            {p.notes && (
                              <div className="text-xs text-slate-500 line-clamp-1">{p.notes}</div>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        {p.age} yrs · {p.sex === 1 ? "Male" : "Female"} · Consent:{" "}
                        <span className="font-medium text-emerald-700">{p.consent_status}</span>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <span className="px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-800 font-bold">
                          {p.visit_count}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <RiskBadge tier={p.latest_risk_tier} size="sm" />
                      </td>
                      <td className="px-4 py-3 text-right space-x-1 whitespace-nowrap">
                        <Link
                          to={`/patients/${p.id}`}
                          className="inline-block px-3 py-1.5 rounded-lg bg-gradient-to-r from-sky-500 to-indigo-600 text-white text-xs font-semibold hover:opacity-95 shadow-xs"
                        >
                          {t("openTwin")}
                        </Link>
                        <button
                          type="button"
                          onClick={() => startEdit(p)}
                          title="Edit patient"
                          className="p-1.5 text-slate-500 hover:text-indigo-700"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        {p.is_active && (
                          <button
                            type="button"
                            onClick={() => handleDeactivate(p)}
                            title="Deactivate patient"
                            className="p-1.5 text-slate-400 hover:text-rose-600"
                          >
                            <UserMinus className="w-4 h-4" />
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        <div className="px-4 py-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600 bg-slate-50/70">
          <span className="font-medium">{t("page")} {page + 1}</span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page === 0}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              className="px-3 py-1 rounded-lg border border-slate-300 bg-white disabled:opacity-40"
            >
              {t("previous")}
            </button>
            <button
              type="button"
              disabled={patients.length < pageSize}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1 rounded-lg border border-slate-300 bg-white disabled:opacity-40"
            >
              {t("next")}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
