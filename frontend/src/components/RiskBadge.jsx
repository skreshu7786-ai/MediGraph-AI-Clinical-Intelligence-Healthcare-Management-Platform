import { AlertOctagon, AlertTriangle, HelpCircle, ShieldCheck } from "lucide-react";
import { useI18n } from "../hooks/useI18n";

const STYLES = {
  Low: {
    classes: "bg-gradient-to-r from-emerald-50 to-teal-50 text-emerald-800 border-emerald-300 shadow-sm",
    labelKey: "riskLow",
    Icon: ShieldCheck
  },
  Medium: {
    classes: "bg-gradient-to-r from-amber-50 to-orange-50 text-amber-900 border-amber-300 shadow-sm",
    labelKey: "riskMedium",
    Icon: AlertTriangle
  },
  High: {
    classes: "bg-gradient-to-r from-rose-50 to-pink-50 text-rose-900 border-rose-300 shadow-sm",
    labelKey: "riskHigh",
    Icon: AlertOctagon
  }
};

export function RiskBadge({ tier, size = "md" }) {
  const { t } = useI18n();
  const cfg = STYLES[tier] || {
    classes: "bg-slate-100 text-slate-700 border-slate-300",
    labelKey: "riskUnassessed",
    Icon: HelpCircle
  };
  const { Icon } = cfg;
  const pad = size === "sm" ? "px-2.5 py-0.5 text-xs" : "px-3 py-1 text-xs sm:text-sm";

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-semibold rounded-full border ${cfg.classes} ${pad}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{t(cfg.labelKey)}</span>
    </span>
  );
}
