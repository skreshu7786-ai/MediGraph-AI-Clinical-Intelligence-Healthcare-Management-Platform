import { useEffect, useState } from "react";
import { Building2, Cpu, Database, Lock, Settings, Users } from "lucide-react";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { useAuth } from "../hooks/useAuth";
import { useI18n } from "../hooks/useI18n";

export function AdminPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const [tab, setTab] = useState("users");
  const [users, setUsers] = useState([]);
  const [orgs, setOrgs] = useState([]);
  const [models, setModels] = useState([]);
  const [security, setSecurity] = useState(null);
  const [health, setHealth] = useState(null);
  const [settingsList, setSettingsList] = useState([]);
  const [patients, setPatients] = useState([]);

  const [newUser, setNewUser] = useState({
    email: "",
    full_name: "",
    password: "",
    role: "doctor",
    organization_id: ""
  });
  const [newOrg, setNewOrg] = useState({ name: "", code: "", org_type: "hospital", country: "IN" });
  const [assignForm, setAssignForm] = useState({ patient_id: "", doctor_id: "" });
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  async function loadAll() {
    setError("");
    try {
      const [uList, oList, mList, sec, hlth, sets, pats] = await Promise.all([
        api.listUsers(),
        api.listOrgs(),
        api.listModelVersions(),
        api.securityEvents(),
        api.systemHealth(),
        api.listSettings(),
        api.listPatients({ limit: 200 })
      ]);
      setUsers(uList);
      setOrgs(oList);
      setModels(mList);
      setSecurity(sec);
      setHealth(hlth);
      setSettingsList(sets);
      setPatients(pats);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleCreateUser(e) {
    e.preventDefault();
    setError("");
    setMsg("");
    try {
      await api.createUser({
        ...newUser,
        organization_id: newUser.organization_id ? Number(newUser.organization_id) : null
      });
      setNewUser({ email: "", full_name: "", password: "", role: "doctor", organization_id: "" });
      setMsg("User account provisioned.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggleUserActive(u) {
    try {
      await api.updateUser(u.id, { is_active: !u.is_active });
      setMsg(`User ${u.email} ${u.is_active ? "deactivated" : "activated"}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateOrg(e) {
    e.preventDefault();
    setError("");
    setMsg("");
    try {
      await api.createOrg(newOrg);
      setNewOrg({ name: "", code: "", org_type: "hospital", country: "IN" });
      setMsg("Organization created.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAssign(e) {
    e.preventDefault();
    setError("");
    setMsg("");
    try {
      await api.assignPatient({
        patient_id: Number(assignForm.patient_id),
        doctor_id: Number(assignForm.doctor_id),
        is_primary: true
      });
      setMsg("Patient assigned to clinician.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleModelAction(modelId, statusVal, activate) {
    setError("");
    setMsg("");
    try {
      await api.updateModelStatus(modelId, { status: statusVal, is_active: activate });
      setMsg(`Model #${modelId} updated (${statusVal}, active=${activate}).`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  const doctors = users.filter((u) => u.role === "doctor" && u.is_active);

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("adminTitle")}
        subtitle={t("adminSubtitle")}
        icon={Settings}
        theme="indigo"
        actions={
          <div className="flex flex-wrap gap-1.5 text-xs">
            {[
              ["users", "Users", Users],
              ["orgs", "Organizations", Building2],
              ["models", "ML Governance", Cpu],
              ["security", "Security", Lock],
              ["health", "System", Database]
            ].map(([key, label, Icon]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl font-bold transition-all ${
                  tab === key
                    ? "bg-white text-indigo-700 shadow-sm"
                    : "bg-white/15 text-white border border-white/25"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{label}</span>
              </button>
            ))}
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

      {tab === "users" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <form
              onSubmit={handleCreateUser}
              className="mg-card p-5 space-y-3 text-xs border-t-4 border-t-sky-500"
            >
              <h2 className="text-sm font-bold text-slate-900">Provision User Account</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <input
                  required
                  type="email"
                  placeholder="Email"
                  value={newUser.email}
                  onChange={(e) => setNewUser({ ...newUser, email: e.target.value })}
                  className="mg-input"
                />
                <input
                  required
                  placeholder="Full Name"
                  value={newUser.full_name}
                  onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })}
                  className="mg-input"
                />
                <input
                  required
                  type="password"
                  minLength={8}
                  placeholder="Password (min 8 chars)"
                  value={newUser.password}
                  onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
                  className="mg-input"
                />
                <select
                  value={newUser.role}
                  onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}
                  className="mg-input"
                >
                  <option value="doctor">Doctor</option>
                  <option value="researcher">Clinical Researcher</option>
                  <option value="admin">Admin</option>
                  <option value="patient">Patient</option>
                  {user?.role === "super_admin" && <option value="super_admin">Super Admin</option>}
                </select>
                {orgs.length > 0 && (
                  <select
                    value={newUser.organization_id}
                    onChange={(e) => setNewUser({ ...newUser, organization_id: e.target.value })}
                    className="sm:col-span-2 mg-input"
                  >
                    <option value="">Default / Platform Scope</option>
                    {orgs.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name} ({o.code})
                      </option>
                    ))}
                  </select>
                )}
              </div>
              <button type="submit" className="mg-btn-primary">
                Create User
              </button>
            </form>

            <form
              onSubmit={handleAssign}
              className="mg-card p-5 space-y-3 text-xs border-t-4 border-t-indigo-500"
            >
              <h2 className="text-sm font-bold text-slate-900">Assign Patient to Clinician</h2>
              <div className="space-y-3">
                <select
                  required
                  value={assignForm.patient_id}
                  onChange={(e) => setAssignForm({ ...assignForm, patient_id: e.target.value })}
                  className="mg-input"
                >
                  <option value="">Select Patient...</option>
                  {patients.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.full_name} ({p.mrn || p.external_code})
                    </option>
                  ))}
                </select>
                <select
                  required
                  value={assignForm.doctor_id}
                  onChange={(e) => setAssignForm({ ...assignForm, doctor_id: e.target.value })}
                  className="mg-input"
                >
                  <option value="">Select Doctor...</option>
                  {doctors.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name} ({d.email})
                    </option>
                  ))}
                </select>
              </div>
              <button type="submit" className="mg-btn-primary">
                Assign Care Team
              </button>
            </form>
          </div>

          <div className="mg-card overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Org ID</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-indigo-50/30">
                    <td className="px-4 py-3">
                      <div className="font-semibold">{u.full_name}</div>
                      <div className="text-slate-500">{u.email}</div>
                    </td>
                    <td className="px-4 py-3 uppercase font-bold text-indigo-700">{u.role}</td>
                    <td className="px-4 py-3">{u.organization_id ?? "Global"}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2.5 py-0.5 rounded-full font-semibold ${
                          u.is_active
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-slate-200 text-slate-700"
                        }`}
                      >
                        {u.is_active ? "Active" : "Disabled"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {u.id !== user?.id && (
                        <button
                          type="button"
                          onClick={() => handleToggleUserActive(u)}
                          className="mg-btn-secondary py-1 px-2.5 text-xs"
                        >
                          {u.is_active ? "Deactivate" : "Activate"}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "orgs" && (
        <div className="space-y-6">
          {user?.role === "super_admin" && (
            <form
              onSubmit={handleCreateOrg}
              className="mg-card p-5 grid grid-cols-1 sm:grid-cols-5 gap-3 text-xs items-end"
            >
              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-700 mb-1">Organization Name</label>
                <input
                  required
                  value={newOrg.name}
                  onChange={(e) => setNewOrg({ ...newOrg, name: e.target.value })}
                  className="mg-input"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Code</label>
                <input
                  required
                  value={newOrg.code}
                  onChange={(e) => setNewOrg({ ...newOrg, code: e.target.value })}
                  placeholder="ORG-NORTH"
                  className="mg-input"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Type</label>
                <select
                  value={newOrg.org_type}
                  onChange={(e) => setNewOrg({ ...newOrg, org_type: e.target.value })}
                  className="mg-input"
                >
                  <option value="hospital">Hospital</option>
                  <option value="clinic">Clinic</option>
                  <option value="research_institute">Research Institute</option>
                </select>
              </div>
              <button type="submit" className="mg-btn-primary">
                Add Organization
              </button>
            </form>
          )}
          <div className="mg-card overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Country</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {orgs.map((o) => (
                  <tr key={o.id}>
                    <td className="px-4 py-3">{o.id}</td>
                    <td className="px-4 py-3 font-mono font-semibold text-indigo-700">{o.code}</td>
                    <td className="px-4 py-3 font-semibold">{o.name}</td>
                    <td className="px-4 py-3 capitalize">{o.org_type}</td>
                    <td className="px-4 py-3">{o.country}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "models" && (
        <div className="mg-card overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3">Disease / Version</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Active</th>
                <th className="px-4 py-3">Held-Out Metrics</th>
                <th className="px-4 py-3 text-right">Governance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {models.map((mv) => {
                const ev = mv.evaluations?.[0];
                return (
                  <tr key={mv.id}>
                    <td className="px-4 py-3">
                      <div className="font-semibold capitalize">{mv.disease}</div>
                      <div className="font-mono text-indigo-700">{mv.version}</div>
                    </td>
                    <td className="px-4 py-3 uppercase font-semibold">{mv.status}</td>
                    <td className="px-4 py-3">{mv.is_active ? "Active" : "Inactive"}</td>
                    <td className="px-4 py-3">
                      {ev
                        ? `AUROC ${ev.auroc} · Sens ${ev.sensitivity} · Spec ${ev.specificity}`
                        : "Not evaluated"}
                    </td>
                    <td className="px-4 py-3 text-right space-x-2">
                      {!mv.is_active && (
                        <button
                          type="button"
                          onClick={() => handleModelAction(mv.id, "approved", true)}
                          className="px-3 py-1 rounded-lg bg-emerald-600 text-white font-semibold"
                        >
                          Approve & Activate
                        </button>
                      )}
                      {mv.status !== "retired" && (
                        <button
                          type="button"
                          onClick={() => handleModelAction(mv.id, "retired", false)}
                          className="px-3 py-1 rounded-lg border border-slate-300"
                        >
                          Retire
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {tab === "security" && security && (
        <div className="space-y-4">
          <div className="mg-card p-4 text-xs flex items-center justify-between border-l-4 border-l-emerald-500">
            <div>
              <strong>Hash-Chained Audit Integrity:</strong>{" "}
              {security.audit_chain_integrity.valid ? (
                <span className="text-emerald-700 font-bold">VERIFIED</span>
              ) : (
                <span className="text-rose-700 font-bold">MISMATCH DETECTED</span>
              )}{" "}
              ({security.audit_chain_integrity.checked_events} events verified)
            </div>
          </div>

          <div className="mg-card overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Time</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Result</th>
                  <th className="px-4 py-3">IP</th>
                  <th className="px-4 py-3">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {security.login_attempts.slice(0, 25).map((a) => (
                  <tr key={a.id}>
                    <td className="px-4 py-2 text-slate-500">
                      {new Date(a.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2">{a.email}</td>
                    <td className="px-4 py-2">
                      <span
                        className={`font-semibold ${
                          a.success ? "text-emerald-700" : "text-rose-700"
                        }`}
                      >
                        {a.success ? "Success" : "Failed"}
                      </span>
                    </td>
                    <td className="px-4 py-2">{a.ip_address || "-"}</td>
                    <td className="px-4 py-2">{a.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "health" && health && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
          <div className="mg-card p-5 space-y-2 border-t-4 border-t-emerald-500">
            <h2 className="text-sm font-bold text-slate-900">Database & Service Status</h2>
            <div>
              Database:{" "}
              <strong className={health.database_connected ? "text-emerald-700" : "text-rose-700"}>
                {health.database_connected ? "Connected" : "Error"}
              </strong>{" "}
              ({health.database_dialect})
            </div>
            <div>
              Knowledge Graph: <strong>{health.knowledge_graph.backend}</strong> (
              {health.knowledge_graph.total_nodes} nodes, {health.knowledge_graph.total_edges} edges)
            </div>
            <div className="grid grid-cols-3 gap-2 pt-2">
              {Object.entries(health.counts).map(([k, v]) => (
                <div key={k} className="p-2.5 rounded-xl bg-sky-50/70 border border-sky-200">
                  <div className="text-slate-500">{k}</div>
                  <div className="text-base font-bold text-slate-900">{v}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="mg-card p-5 space-y-2 border-t-4 border-t-indigo-500">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Settings className="w-4 h-4 text-indigo-600" />
              <span>System Governance Settings</span>
            </div>
            {settingsList.map((s) => (
              <div
                key={s.key}
                className="p-3 rounded-xl border border-slate-200 flex items-center justify-between"
              >
                <div>
                  <div className="font-mono font-semibold text-indigo-800">{s.key}</div>
                  <div className="text-slate-500">{s.description}</div>
                </div>
                <span className="px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-800 font-bold">
                  {s.value}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
