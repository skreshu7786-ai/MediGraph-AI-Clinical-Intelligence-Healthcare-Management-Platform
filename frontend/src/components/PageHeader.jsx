const GRADIENTS = {
  sky: "from-sky-600 via-blue-600 to-indigo-700",
  indigo: "from-indigo-600 via-violet-600 to-purple-700",
  emerald: "from-emerald-600 via-teal-600 to-cyan-700",
  rose: "from-rose-600 via-pink-600 to-orange-600",
  amber: "from-amber-500 via-orange-600 to-rose-600",
  violet: "from-violet-600 via-purple-600 to-fuchsia-700"
};

export function PageHeader({ title, subtitle, icon: Icon, theme = "sky", actions = null, badge = null }) {
  const grad = GRADIENTS[theme] || GRADIENTS.sky;

  return (
    <div className={`relative overflow-hidden rounded-2xl bg-gradient-to-r ${grad} text-white p-5 sm:p-6 shadow-md`}>
      <div className="absolute -right-10 -top-10 w-44 h-44 rounded-full bg-white/10 blur-2xl pointer-events-none" />
      <div className="absolute right-20 -bottom-12 w-36 h-36 rounded-full bg-cyan-300/15 blur-xl pointer-events-none" />
      <div className="relative flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3.5">
          {Icon && (
            <div className="w-11 h-11 rounded-xl bg-white/20 backdrop-blur-sm border border-white/25 flex items-center justify-center shrink-0">
              <Icon className="w-6 h-6 text-white" />
            </div>
          )}
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-white">{title}</h1>
              {badge}
            </div>
            {subtitle && <p className="text-xs sm:text-sm text-white/85 mt-1 max-w-2xl">{subtitle}</p>}
          </div>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </div>
  );
}
