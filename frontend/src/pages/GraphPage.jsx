import { useEffect, useState } from "react";
import { Network, Search } from "lucide-react";
import { api } from "../api/client";
import { GraphExplorer } from "../components/GraphExplorer";
import { PageHeader } from "../components/PageHeader";
import { useI18n } from "../hooks/useI18n";

const SEED_OPTIONS = [
  { key: "systolic_bp", label: "Systolic BP" },
  { key: "fasting_glucose", label: "Fasting Glucose" },
  { key: "hba1c", label: "HbA1c" },
  { key: "ldl_cholesterol", label: "LDL Cholesterol" },
  { key: "bmi", label: "BMI" },
  { key: "creatinine", label: "Serum Creatinine" },
  { key: "st_depression", label: "ST Depression" },
  { key: "early_warning", label: "Multi-Indicator Pattern" }
];

export function GraphPage() {
  const { t } = useI18n();
  const [stats, setStats] = useState(null);
  const [selectedSeeds, setSelectedSeeds] = useState(["systolic_bp", "fasting_glucose", "hba1c"]);
  const [hops, setHops] = useState(2);
  const [graphData, setGraphData] = useState(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api.graphStats().then(setStats).catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (selectedSeeds.length === 0) return;
    setError("");
    api
      .traverseGraph(selectedSeeds, hops)
      .then(setGraphData)
      .catch((err) => setError(err.message));
  }, [selectedSeeds, hops]);

  function toggleSeed(key) {
    setSelectedSeeds((prev) =>
      prev.includes(key) ? (prev.length > 1 ? prev.filter((k) => k !== key) : prev) : [...prev, key]
    );
  }

  async function handleSearch(e) {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    try {
      const res = await api.searchGraph(searchQuery.trim());
      setSearchResults(res.results || []);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("graphTitle")}
        subtitle={t("graphSubtitle")}
        icon={Network}
        theme="violet"
        actions={
          stats && (
            <div className="bg-white/15 backdrop-blur-sm border border-white/25 rounded-xl px-4 py-2 text-xs font-semibold text-white">
              <strong>{stats.total_nodes}</strong> nodes · <strong>{stats.total_edges}</strong>{" "}
              cited edges ({stats.backend})
            </div>
          )
        }
      />

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-3 text-xs">
          {error}
        </div>
      )}

      <form onSubmit={handleSearch} className="mg-card p-4 space-y-3">
        <div className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-4 h-4 text-violet-500 absolute left-3 top-2.5" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search concepts, conditions, guidelines (e.g. Diabetes, Hypertension, AHA)..."
              className="mg-input pl-9 text-xs"
            />
          </div>
          <button type="submit" className="mg-btn-primary text-xs">
            {t("searchGraph")}
          </button>
        </div>
        {searchResults.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            {searchResults.map((node) => (
              <button
                key={node.id}
                type="button"
                onClick={() => toggleSeed(node.feature_key || node.id)}
                className="px-3 py-1 rounded-xl bg-violet-50 hover:bg-violet-100 border border-violet-200 text-[11px] text-left"
              >
                <span className="font-semibold text-violet-900">{node.name}</span>{" "}
                <span className="text-violet-600">({node.label})</span>
              </button>
            ))}
          </div>
        )}
      </form>

      <div className="mg-card p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold text-slate-700 mr-1">{t("anchorBiomarkers")}:</span>
          {SEED_OPTIONS.map((opt) => (
            <button
              key={opt.key}
              type="button"
              onClick={() => toggleSeed(opt.key)}
              className={`px-3 py-1 rounded-full text-xs font-semibold border transition-all ${
                selectedSeeds.includes(opt.key)
                  ? "bg-gradient-to-r from-violet-600 to-indigo-600 text-white border-violet-600 shadow-xs"
                  : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-violet-50"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="font-bold text-slate-700">{t("traversalDepth")}:</span>
          {[1, 2, 3].map((h) => (
            <button
              key={h}
              type="button"
              onClick={() => setHops(h)}
              className={`px-3 py-1 rounded-xl font-bold border transition-all ${
                hops === h
                  ? "bg-slate-900 text-white border-slate-900"
                  : "bg-white text-slate-700 border-slate-200"
              }`}
            >
              {h} Hop{h > 1 ? "s" : ""}
            </button>
          ))}
        </div>
      </div>

      {graphData && <GraphExplorer graphData={graphData} />}
    </div>
  );
}
