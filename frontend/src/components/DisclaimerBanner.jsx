import { ShieldAlert } from "lucide-react";
import { useI18n } from "../hooks/useI18n";

export const CLINICAL_DISCLAIMER =
  "Decision support only. Not a diagnosis. A clinician makes the final decision.";

export function DisclaimerBanner() {
  const { t } = useI18n();
  return (
    <div
      role="note"
      aria-label="Clinical decision support disclaimer"
      className="bg-gradient-to-r from-amber-500/15 via-orange-500/15 to-rose-500/15 border-b border-amber-300/70 px-4 py-1.5 text-amber-950 flex items-center justify-center gap-2 text-xs font-semibold"
    >
      <ShieldAlert className="w-4 h-4 shrink-0 text-amber-700" aria-hidden="true" />
      <span>{t("disclaimer")}</span>
    </div>
  );
}
