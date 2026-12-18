import { Globe } from "lucide-react";
import { useI18n } from "../hooks/useI18n";

export function LanguageSwitcher({ variant = "light" }) {
  const { lang, setLang, languages, t } = useI18n();

  const selectClass =
    variant === "dark"
      ? "bg-white/15 border border-white/25 text-white rounded-xl pl-8 pr-3 py-1.5 text-xs font-semibold focus:outline-none"
      : "bg-white border border-slate-200 text-slate-800 rounded-xl pl-8 pr-3 py-1.5 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-sky-500/40";

  const iconClass = variant === "dark" ? "text-cyan-200" : "text-sky-600";

  return (
    <div className="relative inline-flex items-center">
      <Globe className={`w-3.5 h-3.5 absolute left-2.5 pointer-events-none ${iconClass}`} />
      <select
        aria-label={t("languageLabel")}
        value={lang}
        onChange={(e) => setLang(e.target.value)}
        className={selectClass}
      >
        {languages.map((item) => (
          <option key={item.code} value={item.code} className="text-slate-900 bg-white">
            {item.nativeName} ({item.name})
          </option>
        ))}
      </select>
    </div>
  );
}
