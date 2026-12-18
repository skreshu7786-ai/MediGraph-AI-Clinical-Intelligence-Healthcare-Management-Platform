import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, KeyRound, Lock, Mail, Network, ShieldCheck, Sparkles, UserCheck } from "lucide-react";
import { api } from "../api/client";
import { DisclaimerBanner } from "../components/DisclaimerBanner";
import { LanguageSwitcher } from "../components/LanguageSwitcher";
import { useAuth } from "../hooks/useAuth";
import { useI18n } from "../hooks/useI18n";
import { validatePassword } from "../utils/validation";

function homeForRole(role) {
  if (role === "patient") return "/portal";
  if (role === "researcher") return "/research";
  return "/";
}

export function LoginPage() {
  const { login, register } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("doctor");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [resetStage, setResetStage] = useState("request");
  const [infoMsg, setInfoMsg] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setInfoMsg("");
    setBusy(true);
    try {
      if (mode === "login") {
        const u = await login(email, password);
        navigate(homeForRole(u.role));
      } else if (mode === "register") {
        const pwdErr = validatePassword(password);
        if (pwdErr) throw new Error(pwdErr);
        const u = await register({ email, password, full_name: fullName, role });
        navigate(homeForRole(u.role));
      } else if (mode === "reset") {
        if (resetStage === "request") {
          const res = await api.requestPasswordReset(email);
          if (res.dev_reset_token) {
            setResetToken(res.dev_reset_token);
            setInfoMsg(`Development reset token generated: ${res.dev_reset_token}`);
          } else {
            setInfoMsg(res.message);
          }
          setResetStage("confirm");
        } else {
          const pwdErr = validatePassword(newPassword);
          if (pwdErr) throw new Error(pwdErr);
          const res = await api.confirmPasswordReset(resetToken, newPassword);
          setInfoMsg(res.message);
          setMode("login");
          setResetStage("request");
        }
      }
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col bg-gradient-to-br from-slate-50 via-sky-50 to-indigo-100/70">
      <DisclaimerBanner />
      <div className="flex-1 flex items-center justify-center p-4 sm:p-8">
        <div className="max-w-5xl w-full grid grid-cols-1 lg:grid-cols-2 rounded-3xl overflow-hidden shadow-2xl border border-white/60 bg-white">
          <div className="relative p-8 sm:p-10 bg-gradient-to-br from-sky-600 via-indigo-700 to-purple-800 text-white flex flex-col justify-between overflow-hidden">
            <div className="absolute -right-12 -top-12 w-56 h-56 rounded-full bg-cyan-400/20 blur-2xl" />
            <div className="absolute -left-10 -bottom-16 w-64 h-64 rounded-full bg-pink-500/20 blur-2xl" />

            <div className="relative space-y-5">
              <div className="flex items-center justify-between gap-3 flex-wrap">
                <div className="inline-flex items-center gap-3">
                  <div className="w-12 h-12 rounded-2xl bg-white/20 backdrop-blur-sm border border-white/30 flex items-center justify-center shadow-lg">
                    <Activity className="w-6 h-6 text-cyan-200" />
                  </div>
                  <div>
                    <h1 className="text-2xl font-extrabold tracking-tight">{t("appName")}</h1>
                    <p className="text-xs text-cyan-100/90">{t("appTagline")}</p>
                  </div>
                </div>
                <LanguageSwitcher variant="dark" />
              </div>

              <h2 className="text-2xl sm:text-3xl font-bold leading-snug">{t("heroTitle")}</h2>
              <p className="text-sm text-indigo-100/90 leading-relaxed">{t("heroDesc")}</p>

              <div className="grid grid-cols-2 gap-3 pt-2 text-xs">
                {[
                  { label: "Calibrated + MAPIE ML", color: "bg-cyan-400/20 border-cyan-300/30", Icon: Sparkles },
                  { label: "200-Node Knowledge Graph", color: "bg-violet-400/20 border-violet-300/30", Icon: Network },
                  { label: "SHAP + Counterfactuals", color: "bg-emerald-400/20 border-emerald-300/30", Icon: Activity },
                  { label: "RBAC + Tamper-Evident Audit", color: "bg-amber-400/20 border-amber-300/30", Icon: ShieldCheck }
                ].map(({ label, color, Icon }) => (
                  <div
                    key={label}
                    className={`flex items-center gap-2 p-2.5 rounded-xl border backdrop-blur-sm ${color}`}
                  >
                    <Icon className="w-4 h-4 shrink-0 text-white" />
                    <span className="font-medium">{label}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="relative pt-6 mt-6 border-t border-white/15 text-[11px] text-indigo-100/80">
              {t("heroFooter")}
            </div>
          </div>

          <div className="p-7 sm:p-10 flex flex-col justify-center space-y-6 bg-white">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-xl font-bold text-slate-900">
                  {mode === "login"
                    ? t("welcomeBack")
                    : mode === "register"
                    ? t("createAccountTitle")
                    : t("resetPasswordTitle")}
                </h3>
                <p className="text-xs text-slate-500 mt-1">{t("authSubtitle")}</p>
              </div>
            </div>

            <div className="grid grid-cols-3 bg-slate-100 p-1 rounded-xl text-xs font-semibold">
              {[
                ["login", t("tabSignIn")],
                ["register", t("tabRegister")],
                ["reset", t("tabReset")]
              ].map(([m, label]) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => {
                    setMode(m);
                    setError("");
                    setInfoMsg("");
                  }}
                  className={`py-2 rounded-lg transition-all ${
                    mode === m
                      ? "bg-gradient-to-r from-sky-600 to-indigo-600 text-white shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {error && (
              <div className="bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-xl p-3">
                {error}
              </div>
            )}
            {infoMsg && (
              <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-xl p-3 break-all">
                {infoMsg}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {t("fullName")}
                    </label>
                    <div className="relative">
                      <UserCheck className="w-4 h-4 text-sky-500 absolute left-3 top-2.5" />
                      <input
                        type="text"
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Dr. Maya Lin"
                        className="mg-input pl-9 text-sm"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {t("accountType")}
                    </label>
                    <select
                      value={role}
                      onChange={(e) => setRole(e.target.value)}
                      className="mg-input text-sm"
                    >
                      <option value="doctor">{t("roleDoctor")}</option>
                      <option value="patient">{t("rolePatient")}</option>
                    </select>
                  </div>
                </>
              )}

              {(mode !== "reset" || resetStage === "request") && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    {t("email")}
                  </label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-sky-500 absolute left-3 top-2.5" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="clinician@medigraph.local"
                      className="mg-input pl-9 text-sm"
                    />
                  </div>
                </div>
              )}

              {mode !== "reset" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    {t("password")}
                  </label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-sky-500 absolute left-3 top-2.5" />
                    <input
                      type="password"
                      required
                      minLength={8}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="mg-input pl-9 text-sm"
                    />
                  </div>
                </div>
              )}

              {mode === "reset" && resetStage === "confirm" && (
                <>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {t("resetToken")}
                    </label>
                    <div className="relative">
                      <KeyRound className="w-4 h-4 text-sky-500 absolute left-3 top-2.5" />
                      <input
                        type="text"
                        required
                        value={resetToken}
                        onChange={(e) => setResetToken(e.target.value)}
                        className="mg-input pl-9 text-sm"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {t("newPassword")}
                    </label>
                    <input
                      type="password"
                      required
                      minLength={8}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="••••••••"
                      className="mg-input text-sm"
                    />
                  </div>
                </>
              )}

              <button type="submit" disabled={busy} className="mg-btn-primary w-full py-2.5 text-sm">
                {busy
                  ? t("processing")
                  : mode === "login"
                  ? t("btnSignIn")
                  : mode === "register"
                  ? t("btnCreateAccount")
                  : resetStage === "request"
                  ? t("btnRequestReset")
                  : t("btnConfirmPassword")}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
