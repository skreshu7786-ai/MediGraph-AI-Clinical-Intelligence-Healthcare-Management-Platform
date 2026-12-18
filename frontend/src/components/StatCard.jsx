const TONES = {
  sky: {
    bar: "from-sky-500 to-cyan-500",
    iconBg: "bg-gradient-to-br from-sky-500 to-cyan-600 text-white shadow-sky-500/25",
    cardBg: "bg-gradient-to-br from-white to-sky-50/70 border-sky-200/80"
  },
  indigo: {
    bar: "from-indigo-500 to-blue-600",
    iconBg: "bg-gradient-to-br from-indigo-500 to-blue-600 text-white shadow-indigo-500/25",
    cardBg: "bg-gradient-to-br from-white to-indigo-50/70 border-indigo-200/80"
  },
  emerald: {
    bar: "from-emerald-500 to-teal-500",
    iconBg: "bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-emerald-500/25",
    cardBg: "bg-gradient-to-br from-white to-emerald-50/70 border-emerald-200/80"
  },
  violet: {
    bar: "from-violet-500 to-purple-600",
    iconBg: "bg-gradient-to-br from-violet-500 to-purple-600 text-white shadow-violet-500/25",
    cardBg: "bg-gradient-to-br from-white to-violet-50/70 border-violet-200/80"
  },
  amber: {
    bar: "from-amber-500 to-orange-500",
    iconBg: "bg-gradient-to-br from-amber-500 to-orange-600 text-white shadow-amber-500/25",
    cardBg: "bg-gradient-to-br from-white to-amber-50/70 border-amber-200/80"
  },
  rose: {
    bar: "from-rose-500 to-pink-600",
    iconBg: "bg-gradient-to-br from-rose-500 to-pink-600 text-white shadow-rose-500/25",
    cardBg: "bg-gradient-to-br from-white to-rose-50/70 border-rose-200/80"
  }
};

export function StatCard({ label, value, sublabel = null, icon: Icon, tone = "sky" }) {
  const cfg = TONES[tone] || TONES.sky;
  return (
    <div className={`relative overflow-hidden rounded-2xl border p-4 shadow-sm hover:shadow-md transition-all ${cfg.cardBg}`}>
      <div className={`absolute top-0 left-0 right-0 h-1 bg-gradient-to-r ${cfg.bar}`} />
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-xs font-medium text-slate-600">{label}</div>
          <div className="text-2xl font-extrabold text-slate-900 mt-1 tracking-tight">{value}</div>
          {sublabel && <div className="text-[11px] text-slate-500 mt-0.5">{sublabel}</div>}
        </div>
        {Icon && (
          <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 shadow-md ${cfg.iconBg}`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
    </div>
  );
}
