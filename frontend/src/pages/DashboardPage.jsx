import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BellRing,
  CheckCircle,
  ClipboardList,
  Filter,
  LayoutDashboard,
  Search,
  ShieldAlert,
  TrendingUp,
  Users
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { RiskBadge } from "../components/RiskBadge";
import { StatCard } from "../components/StatCard";
import { useI18n } from "../hooks/useI18n";

const TIER_COLORS = {
  Low: "#10b981",
  Medium: "#f59e0b",
  High: "#f43f5e",
  Unassessed: "#94a3b8"
};

export function DashboardPage() {
  const { t } = useI18n();
  const [summary, setSummary] = useState(null);
  const [filters, setFilters] = useState({
    search: "",
    risk_tier: "",
    date_from: "",
    date_to: ""
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboard(activeFilters = filters) {
    setLoading(true);
    setError("");
    try {
      const data = await api.dashboardSummary(activeFilters);
      setSummary(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  function handleFilterSubmit(e) {
    e.preventDefault();
    loadDashboard(filters);
  }

  function handleResetFilters() {
    const empty = { search: "", risk_tier: "", date_from: "", date_to: "" };
    setFilters(empty);
    loadDashboard(empty);
  }

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-2xl p-4 text-sm">
        Failed to load dashboard: {error}
      </div>
    );
  }

  if (loading && !summary) {
    return <div className="text-sm text-slate-500 py-10">{t("loadingDashboard")}</div>;
  }

  const distData = Object.entries(summary?.risk_distribution || {}).map(([tier, count]) => ({
    tier,
    count
  }));
  const counts = summary?.counts || {};

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("dashTitle")}
        subtitle={t("dashSubtitle")}
        icon={LayoutDashboard}
        theme="sky"
        actions={
          <>
            <Link
              to="/alerts"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/15 hover:bg-white/25 border border-white/25 text-white text-xs font-semibold backdrop-blur-sm transition-colors"
            >
              <BellRing className="w-4 h-4 text-amber-200" />
              <span>{t("manageAlerts")}</span>
            </Link>
            <Link
              to="/patients"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white text-sky-700 hover:bg-sky-50 text-xs sm:text-sm font-bold shadow-sm transition-colors"
            >
              <span>{t("patientsAndTwins")}</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </>
        }
      />

      <form
        onSubmit={handleFilterSubmit}
        className="mg-card p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end text-xs"
      >
        <div className="lg:col-span-2">
          <label className="block font-semibold text-slate-700 mb-1">{t("patientSearch")}</label>
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-sky-500 absolute left-3 top-2.5" />
            <input
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
              placeholder={t("searchPlaceholder")}
              className="mg-input pl-8"
            />
          </div>
        </div>
        <div>
          <label className="block font-semibold text-slate-700 mb-1">{t("riskCategory")}</label>
          <select
            value={filters.risk_tier}
            onChange={(e) => setFilters({ ...filters, risk_tier: e.target.value })}
            className="mg-input"
          >
            <option value="">{t("allTiers")}</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
            <option value="Unassessed">Unassessed</option>
          </select>
        </div>
        <div>
          <label className="block font-semibold text-slate-700 mb-1">{t("fromDate")}</label>
          <input
            type="date"
            value={filters.date_from}
            onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
            className="mg-input"
          />
        </div>
        <div>
          <label className="block font-semibold text-slate-700 mb-1">{t("toDate")}</label>
          <input
            type="date"
            value={filters.date_to}
            onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
            className="mg-input"
          />
        </div>
        <div className="flex gap-2">
          <button type="submit" className="mg-btn-primary flex-1 py-2">
            <Filter className="w-3.5 h-3.5" />
            <span>{t("apply")}</span>
          </button>
          <button type="button" onClick={handleResetFilters} className="mg-btn-secondary py-2">
            {t("reset")}
          </button>
        </div>
      </form>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard
          label={t("activePatients")}
          value={`${counts.active_patients ?? 0}`}
          sublabel={`${counts.patients ?? 0} total`}
          icon={Users}
          tone="sky"
        />
        <StatCard
          label={t("clinicalVisits")}
          value={counts.visits ?? 0}
          icon={Activity}
          tone="indigo"
        />
        <StatCard
          label={t("riskAssessments")}
          value={counts.prediction_audits ?? 0}
          sublabel={`H:${counts.high_risk_assessments ?? 0} M:${counts.medium_risk_assessments ?? 0} L:${
            counts.low_risk_assessments ?? 0
          }`}
          icon={ClipboardList}
          tone="emerald"
        />
        <StatCard
          label={t("pendingReviews")}
          value={counts.pending_clinical_reviews ?? 0}
          icon={CheckCircle}
          tone="violet"
        />
        <StatCard
          label={t("openAlerts")}
          value={counts.open_alerts ?? 0}
          icon={BellRing}
          tone="amber"
        />
        <StatCard
          label={t("reliabilityAlerts")}
          value={counts.low_reliability_alerts ?? 0}
          icon={ShieldAlert}
          tone="rose"
        />
      </div>

      {/* Disease-Specific, Doctors & Operational Analytics Strip */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4 text-xs">
        <div className="mg-card p-4 border-l-4 border-l-indigo-500 space-y-1">
          <div className="text-[11px] font-bold uppercase text-indigo-700">Active Doctors</div>
          <div className="text-2xl font-extrabold text-slate-900">{counts.active_doctors ?? 0}</div>
          <div className="text-slate-500">
            Follow-ups — Confirmed: {summary.follow_up_stats?.confirmed ?? 0}, Completed:{" "}
            {summary.follow_up_stats?.completed ?? 0}, Missed: {summary.follow_up_stats?.missed ?? 0}
          </div>
        </div>
        <div className="mg-card p-4 border-l-4 border-l-rose-500 space-y-1">
          <div className="text-[11px] font-bold uppercase text-rose-700">Cardiovascular Risk Stats</div>
          <div className="text-2xl font-extrabold text-slate-900">
            {summary.cardiovascular_stats?.avg_probability != null
              ? `${(summary.cardiovascular_stats.avg_probability * 100).toFixed(1)}% avg`
              : "No data"}
          </div>
          <div className="text-slate-500">
            Assessed: {summary.cardiovascular_stats?.assessed_count ?? 0} (H:
            {summary.cardiovascular_stats?.high_count ?? 0} M:
            {summary.cardiovascular_stats?.medium_count ?? 0} L:
            {summary.cardiovascular_stats?.low_count ?? 0})
          </div>
        </div>
        <div className="mg-card p-4 border-l-4 border-l-emerald-500 space-y-1">
          <div className="text-[11px] font-bold uppercase text-emerald-700">Diabetes Risk Stats</div>
          <div className="text-2xl font-extrabold text-slate-900">
            {summary.diabetes_stats?.avg_probability != null
              ? `${(summary.diabetes_stats.avg_probability * 100).toFixed(1)}% avg`
              : "No data"}
          </div>
          <div className="text-slate-500">
            Assessed: {summary.diabetes_stats?.assessed_count ?? 0} (H:
            {summary.diabetes_stats?.high_count ?? 0} M:
            {summary.diabetes_stats?.medium_count ?? 0} L:
            {summary.diabetes_stats?.low_count ?? 0})
          </div>
        </div>
        <div className="mg-card p-4 border-l-4 border-l-amber-500 space-y-1">
          <div className="text-[11px] font-bold uppercase text-amber-700">Alert & Model Health</div>
          <div className="text-sm font-bold text-slate-900">
            Escalated: {summary.alert_stats?.escalated ?? 0} · Resolved: {summary.alert_stats?.resolved ?? 0}
          </div>
          <div className="text-slate-500">
            CVD AUROC:{" "}
            {summary.model_performance_snapshot?.cardiovascular?.auroc != null
              ? summary.model_performance_snapshot.cardiovascular.auroc.toFixed(3)
              : "N/A"}{" "}
            · DM AUROC:{" "}
            {summary.model_performance_snapshot?.diabetes?.auroc != null
              ? summary.model_performance_snapshot.diabetes.auroc.toFixed(3)
              : "N/A"}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="mg-card p-5">
          <h2 className="text-sm font-bold text-slate-900 mb-3">{t("cohortRiskDist")}</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={distData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="tier" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[8, 8, 0, 0]}>
                  {distData.map((entry) => (
                    <Cell key={entry.tier} fill={TIER_COLORS[entry.tier] || "#64748b"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mg-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <TrendingUp className="w-4 h-4 text-indigo-600" />
            <h2 className="text-sm font-bold text-slate-900">{t("regVisitTrends")}</h2>
          </div>
          {!summary?.trends?.length ? (
            <div className="h-60 flex items-center justify-center text-xs text-slate-500">
              No trend data in selected range.
            </div>
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={summary.trends}>
                  <defs>
                    <linearGradient id="visitGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0284c7" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#0284c7" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="regGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Area
                    type="monotone"
                    dataKey="visits"
                    name={t("clinicalVisits")}
                    stroke="#0284c7"
                    fill="url(#visitGrad)"
                    strokeWidth={2.5}
                  />
                  <Area
                    type="monotone"
                    dataKey="registrations"
                    name="Registrations"
                    stroke="#10b981"
                    fill="url(#regGrad)"
                    strokeWidth={2.5}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {summary.population_trends?.length > 0 && (
        <div className="mg-card p-5 border-t-4 border-t-cyan-500">
          <h2 className="text-sm font-bold text-slate-900 mb-3">
            Population Health Biomarker Trends (Monthly Averages)
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={summary.population_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Line type="monotone" dataKey="avg_systolic_bp" name="Avg SBP (mmHg)" stroke="#f43f5e" strokeWidth={2.5} />
                <Line type="monotone" dataKey="avg_glucose" name="Avg Glucose (mg/dL)" stroke="#6366f1" strokeWidth={2.5} />
                <Line type="monotone" dataKey="avg_bmi" name="Avg BMI" stroke="#10b981" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="mg-card p-5 space-y-3 border-t-4 border-t-amber-500">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-600" />
              <h2 className="text-sm font-bold text-slate-900">{t("alertsWorsening")}</h2>
            </div>
            <Link to="/alerts" className="text-xs font-semibold text-sky-700 hover:underline">
              {t("viewAll")}
            </Link>
          </div>
          {summary.recent_alerts?.length === 0 && summary.early_warning_patients?.length === 0 ? (
            <p className="text-xs text-slate-500">No active clinical alerts or deterioration flags.</p>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {summary.recent_alerts?.map((al) => (
                <Link
                  key={`al-${al.id}`}
                  to={`/patients/${al.patient_id}`}
                  className="block p-3 rounded-xl bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-200 hover:border-amber-400 transition-colors text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900 truncate">{al.title}</span>
                    <span className="uppercase text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-200 text-amber-950">
                      {al.severity}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-600 mt-0.5">
                    {al.alert_type} · {al.status}
                  </div>
                </Link>
              ))}
              {summary.early_warning_patients?.map((p) => (
                <Link
                  key={`ew-${p.patient_id}`}
                  to={`/patients/${p.patient_id}`}
                  className="block p-3 rounded-xl bg-gradient-to-r from-rose-50 to-pink-50 border border-rose-200 text-xs"
                >
                  <div className="font-semibold text-rose-900">
                    {p.full_name} ({p.worsening_count} worsening markers)
                  </div>
                  <div className="text-[11px] text-rose-800 line-clamp-2">{p.summary}</div>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="mg-card p-5 space-y-3 border-t-4 border-t-sky-500">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900">{t("recentAssessments")}</h2>
            <Link to="/audit" className="text-xs font-semibold text-sky-700 hover:underline">
              {t("viewAll")}
            </Link>
          </div>
          {summary.recent_audits?.length === 0 ? (
            <p className="text-xs text-slate-500">No predictions audited yet.</p>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {summary.recent_audits.map((a) => (
                <div
                  key={a.id}
                  className="p-2.5 rounded-xl border border-slate-200 bg-slate-50/80 flex items-center justify-between gap-2 text-xs"
                >
                  <div>
                    <div className="font-semibold text-slate-800">
                      Audit #{a.id} · Patient #{a.patient_id ?? "Inline"}
                    </div>
                    <div className="text-slate-500">
                      Reliability {a.reliability_score}/100 · {a.review_status}
                    </div>
                  </div>
                  <RiskBadge tier={a.overall_risk_tier} size="sm" />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="mg-card p-5 space-y-3 border-t-4 border-t-violet-500">
          <h2 className="text-sm font-bold text-slate-900">{t("recentActivities")}</h2>
          {summary.recent_activities?.length === 0 ? (
            <p className="text-xs text-slate-500">No recent activities logged.</p>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {summary.recent_activities.map((ev) => (
                <div
                  key={ev.id}
                  className="p-2.5 rounded-xl border border-violet-100 bg-violet-50/40 text-xs"
                >
                  <div className="font-semibold text-violet-900">{ev.action_type}</div>
                  <div className="text-slate-600">
                    {ev.user_email || "system"} · {ev.resource_type}
                    {ev.resource_id ? ` #${ev.resource_id}` : ""}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {new Date(ev.created_at).toLocaleString()}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
