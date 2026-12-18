import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Activity,
  Bell,
  ClipboardCheck,
  Database,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareHeart,
  Network,
  Scale,
  Settings,
  ShieldAlert,
  Sparkles,
  UserCheck,
  Users,
  X
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../hooks/useAuth";
import { useI18n } from "../hooks/useI18n";
import { DisclaimerBanner } from "./DisclaimerBanner";
import { LanguageSwitcher } from "./LanguageSwitcher";

function getNavItems(role) {
  if (role === "patient") {
    return [
      {
        to: "/portal",
        labelKey: "navPortal",
        icon: UserCheck,
        activeClass: "from-sky-500 to-cyan-500 shadow-sky-500/30"
      },
      {
        to: "/communications",
        labelKey: "navCommunications",
        icon: MessageSquareHeart,
        activeClass: "from-indigo-500 to-cyan-500 shadow-indigo-500/30"
      },
      {
        to: "/monitoring",
        labelKey: "navMonitoring",
        icon: Activity,
        activeClass: "from-rose-500 to-pink-500 shadow-rose-500/30"
      }
    ];
  }
  if (role === "researcher") {
    return [
      {
        to: "/research",
        labelKey: "navResearch",
        icon: Database,
        activeClass: "from-teal-500 to-emerald-500 shadow-teal-500/30"
      },
      {
        to: "/outcomes",
        labelKey: "navOutcomes",
        icon: HeartPulse,
        activeClass: "from-emerald-500 to-cyan-500 shadow-emerald-500/30"
      },
      {
        to: "/fairness",
        labelKey: "navFairness",
        icon: Scale,
        activeClass: "from-fuchsia-500 to-purple-500 shadow-fuchsia-500/30"
      },
      {
        to: "/graph",
        labelKey: "navGraph",
        icon: Network,
        activeClass: "from-violet-500 to-indigo-500 shadow-violet-500/30"
      }
    ];
  }
  const base = [
    {
      to: "/",
      labelKey: "navDashboard",
      icon: LayoutDashboard,
      activeClass: "from-sky-500 to-cyan-500 shadow-sky-500/30"
    },
    {
      to: "/patients",
      labelKey: "navPatients",
      icon: Users,
      activeClass: "from-blue-500 to-indigo-500 shadow-blue-500/30"
    },
    {
      to: "/alerts",
      labelKey: "navAlerts",
      icon: ShieldAlert,
      activeClass: "from-rose-500 to-orange-500 shadow-rose-500/30"
    },
    {
      to: "/outcomes",
      labelKey: "navOutcomes",
      icon: HeartPulse,
      activeClass: "from-emerald-500 to-teal-500 shadow-emerald-500/30"
    },
    {
      to: "/graph",
      labelKey: "navGraph",
      icon: Network,
      activeClass: "from-violet-500 to-purple-500 shadow-violet-500/30"
    },
    {
      to: "/audit",
      labelKey: "navAudit",
      icon: ClipboardCheck,
      activeClass: "from-amber-500 to-orange-500 shadow-amber-500/30"
    },
    {
      to: "/fairness",
      labelKey: "navFairness",
      icon: Scale,
      activeClass: "from-fuchsia-500 to-pink-500 shadow-fuchsia-500/30"
    },
    {
      to: "/communications",
      labelKey: "navCommunications",
      icon: MessageSquareHeart,
      activeClass: "from-cyan-500 to-indigo-500 shadow-cyan-500/30"
    },
    {
      to: "/monitoring",
      labelKey: "navMonitoring",
      icon: Activity,
      activeClass: "from-rose-500 to-pink-500 shadow-rose-500/30"
    }
  ];
  if (role === "admin" || role === "super_admin") {
    base.push({
      to: "/admin",
      labelKey: "navAdmin",
      icon: Settings,
      activeClass: "from-indigo-500 to-violet-600 shadow-indigo-500/30"
    });
  }
  return base;
}

const ROLE_BADGE = {
  super_admin: "from-fuchsia-500 to-purple-600",
  admin: "from-indigo-500 to-blue-600",
  doctor: "from-sky-500 to-teal-500",
  researcher: "from-emerald-500 to-cyan-600",
  patient: "from-amber-500 to-orange-500"
};

export function Layout() {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const location = useLocation();
  const [notifications, setNotifications] = useState([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const navItems = getNavItems(user?.role);

  useEffect(() => {
    setMobileNavOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!user) return;
    api.listNotifications().then(setNotifications).catch(() => {});
  }, [user]);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  async function markRead(id) {
    try {
      await api.markNotificationRead(id);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch {
      // ignore transient error
    }
  }

  const initials = (user?.full_name || "MG")
    .split(" ")
    .map((s) => s[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-gradient-to-b from-slate-900 via-indigo-950 to-slate-900 text-slate-100">
      <div className="px-5 py-5 border-b border-white/10 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-400 via-sky-500 to-indigo-500 text-white flex items-center justify-center shadow-lg shadow-cyan-500/25">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <div className="font-bold text-white tracking-tight flex items-center gap-1.5">
              <span>{t("appName")}</span>
              <Sparkles className="w-3.5 h-3.5 text-cyan-300" />
            </div>
            <div className="text-[11px] text-sky-200/75">{t("appTagline")}</div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileNavOpen(false)}
          className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="px-3 py-4 flex-1 overflow-y-auto space-y-1.5">
        <div className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
          {t("clinicalWorkspace")}
        </div>
        {navItems.map(({ to, labelKey, icon: Icon, activeClass }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 ${
                isActive
                  ? `bg-gradient-to-r ${activeClass} text-white shadow-md`
                  : "text-slate-300 hover:bg-white/10 hover:text-white"
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span>{t(labelKey)}</span>
          </NavLink>
        ))}
      </div>

      <div className="p-4 border-t border-white/10 bg-black/20 space-y-3">
        <div className="flex items-center gap-3">
          <div
            className={`w-9 h-9 rounded-full bg-gradient-to-br ${
              ROLE_BADGE[user?.role] || ROLE_BADGE.doctor
            } flex items-center justify-center text-xs font-bold text-white shrink-0 shadow`}
          >
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-xs font-semibold text-white truncate">{user?.full_name}</div>
            <div className="text-[10px] uppercase tracking-wider text-cyan-300 font-semibold">
              {user?.role?.replace("_", " ")}
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={logout}
          className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-white/10 hover:bg-rose-500/80 text-slate-100 hover:text-white text-xs font-semibold transition-colors"
        >
          <LogOut className="w-3.5 h-3.5" />
          <span>{t("signOut")}</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-gradient-to-br from-slate-50 via-sky-50/40 to-indigo-50/50">
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen shadow-xl z-30">
        <SidebarContent />
      </aside>

      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm"
            onClick={() => setMobileNavOpen(false)}
          />
          <div className="relative w-72 max-w-[85vw] h-full shadow-2xl z-10">
            <SidebarContent />
          </div>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <DisclaimerBanner />

        <header className="sticky top-0 z-20 bg-white/80 backdrop-blur-md border-b border-slate-200/80">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileNavOpen(true)}
                aria-label="Open navigation menu"
                className="lg:hidden p-2 rounded-xl border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              >
                <Menu className="w-4 h-4" />
              </button>
              <div className="hidden sm:flex items-center gap-2 text-xs text-slate-600">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                <span className="font-medium">{t("livePlatform")}</span>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <LanguageSwitcher />

              <span
                className={`hidden md:inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-bold uppercase tracking-wide text-white bg-gradient-to-r ${
                  ROLE_BADGE[user?.role] || ROLE_BADGE.doctor
                }`}
              >
                {user?.role?.replace("_", " ")}
              </span>

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setShowNotifs((v) => !v)}
                  aria-label="Notifications"
                  className="relative p-2 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-sky-50 hover:text-sky-700 transition-colors"
                >
                  <Bell className="w-4 h-4" />
                  {unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-gradient-to-r from-rose-500 to-pink-600 text-white text-[10px] font-bold flex items-center justify-center shadow">
                      {unreadCount}
                    </span>
                  )}
                </button>
                {showNotifs && (
                  <div className="absolute right-0 mt-2 w-80 bg-white border border-slate-200 rounded-2xl shadow-xl p-3 z-30 space-y-2 max-h-80 overflow-y-auto">
                    <div className="text-xs font-bold text-slate-900 border-b border-slate-100 pb-2 flex items-center justify-between">
                      <span>{t("notifications")}</span>
                      <span className="px-2 py-0.5 rounded-full bg-sky-100 text-sky-800 text-[10px]">
                        {unreadCount} {t("unread")}
                      </span>
                    </div>
                    {notifications.length === 0 ? (
                      <div className="text-xs text-slate-500 py-4 text-center">
                        {t("noNotifications")}
                      </div>
                    ) : (
                      notifications.slice(0, 8).map((n) => (
                        <div
                          key={n.id}
                          className={`p-2.5 rounded-xl text-xs border ${
                            n.is_read
                              ? "bg-slate-50 border-slate-100"
                              : "bg-gradient-to-r from-sky-50 to-indigo-50 border-sky-200"
                          }`}
                        >
                          <div className="font-semibold text-slate-800">{n.title}</div>
                          <div className="text-slate-600 text-[11px] mt-0.5">{n.message}</div>
                          {!n.is_read && (
                            <button
                              type="button"
                              onClick={() => markRead(n.id)}
                              className="mt-1.5 text-[11px] font-semibold text-sky-700 hover:underline"
                            >
                              {t("markRead")}
                            </button>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
