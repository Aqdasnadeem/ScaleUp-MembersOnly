"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  BotMessageSquare,
  UploadCloud,
  LogOut,
  History,
  UserRound,
  TriangleAlert,
  Lightbulb,
  Database,
  BarChart3,
  PackageCheck,
  FileText,
  TrendingUp,
  MessageSquareText,
  Search,
  Menu,
  X,
  Building2,
} from "lucide-react";
import ScaleUpLogo from "@/components/ScaleUpLogo";
import { useRouter } from "next/navigation";
import { clearToken, getRole } from "@/lib/api";
import { resetBusiness, useBusiness } from "@/hooks/useBusiness";
import type { LucideIcon } from "lucide-react";

interface SidebarProps {
  isMobileOpen: boolean;
  isCollapsed: boolean;
  onNavigate: () => void;
  onSidebarToggle: () => void;
  businessName: string;
  isDemo: boolean;
  isPreview?: boolean;
}

interface NavGroup {
  groupName: string;
  items: {
    name: string;
    href: string;
    icon: LucideIcon;
    badge?: string;
    planned?: boolean;
  }[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    groupName: "Your business",
    items: [
      { name: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
      { name: "Upload data", href: "/upload", icon: UploadCloud },
      { name: "Ask the assistant", href: "/agent", icon: BotMessageSquare },
      { name: "History", href: "/history", icon: History },
      { name: "Profile", href: "/profile", icon: UserRound },
    ],
  },
  {
    groupName: "Insights",
    items: [
      { name: "Alerts", href: "/alerts", icon: TriangleAlert },
      { name: "Anomalies", href: "/anomalies", icon: TriangleAlert },
      { name: "Recommendations", href: "/recommendations", icon: Lightbulb, planned: true },
      { name: "Evidence", href: "/evidence", icon: Database },
      { name: "Investigation", href: "/investigation", icon: Search, planned: true },
      { name: "Sales and revenue", href: "/analytics/sales", icon: TrendingUp },
      { name: "Inventory", href: "/analytics/inventory", icon: PackageCheck },
      { name: "Expenses", href: "/analytics/expenses", icon: BarChart3 },
      { name: "Customer reviews", href: "/analytics/feedback", icon: MessageSquareText },
      { name: "Forecasting", href: "/forecasting", icon: TrendingUp, planned: true },
      { name: "Business reports", href: "/dashboard/reports", icon: FileText, planned: true },
    ],
  },
];

const ADMIN_NAV_GROUPS: NavGroup[] = [
  { groupName: "Platform", items: [
    { name: "Overview", href: "/admin", icon: LayoutDashboard },
    { name: "Businesses", href: "/admin/businesses", icon: Building2 },
    { name: "Users", href: "/admin/users", icon: UserRound },
  ] },
];

export default function Sidebar({ isMobileOpen, isCollapsed, onNavigate, onSidebarToggle, businessName: fallbackName, isPreview = false }: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const isAdmin = !isPreview && getRole() === "super_admin";
  const { business } = useBusiness(!isPreview && !isAdmin);
  const businessName = isAdmin ? "Platform admin" : business?.business_name ?? fallbackName;

  const initials = businessName
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0]?.toLocaleUpperCase() ?? "")
    .join("") || "BU";
  const navigationHref = (href: string) => {
    if (!isPreview) return href;
    if (href === "/profile") return "/demo/dashboard";
    return `/demo${href}`;
  };
  const activePath = pathname.startsWith("/demo/") ? pathname.slice("/demo".length) : pathname;

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-50 flex h-screen w-72 max-w-[calc(100vw-1rem)] shrink-0 flex-col overflow-hidden border-r border-[#C6A75E]/30 bg-[#1F2A44] text-[#E8DCC8] shadow-2xl transition-[transform,width,visibility] duration-200 lg:sticky lg:top-0 lg:z-20 lg:max-w-none ${isCollapsed ? "lg:w-20" : "lg:w-72"} lg:translate-x-0 print:hidden ${
        isMobileOpen ? "translate-x-0" : "-translate-x-full max-lg:invisible max-lg:pointer-events-none"
      }`}
    >
      {/* Brand Header */}
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
        <div className={`flex items-center justify-between gap-2 border-b border-[#2D3D60] bg-[#131A2B]/70 ${isCollapsed ? "p-3 lg:flex-col" : "px-4 py-3"}`}>
          <Link href="/" onClick={onNavigate} className={`flex items-center gap-3 group ${isCollapsed ? "lg:justify-center" : ""}`}>
            <ScaleUpLogo size="md" preload />
            <span className={`text-2xl font-extrabold tracking-wide text-white ${isCollapsed ? "lg:hidden" : ""}`}>ScaleUp</span>
          </Link>
          <button
            type="button"
            onClick={onNavigate}
            aria-label="Close navigation menu"
            aria-controls="primary-navigation"
            className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-[#E8DCC8] transition-colors hover:bg-[#2B3A5E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E0C788] lg:hidden"
          >
            <X aria-hidden="true" className="h-5 w-5" />
          </button>
          <button
            type="button"
            onClick={onSidebarToggle}
            aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-controls="primary-navigation"
            aria-expanded={!isCollapsed}
            className="hidden h-10 w-10 shrink-0 items-center justify-center rounded-lg text-[#E8DCC8] transition-colors hover:bg-[#2B3A5E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E0C788] lg:inline-flex"
          >
            {isCollapsed ? <Menu aria-hidden="true" className="h-5 w-5" /> : <X aria-hidden="true" className="h-5 w-5" />}
          </button>
        </div>

        {/* Navigation Sections */}
        <nav id="primary-navigation" aria-label="Primary navigation" className="sidebar-navigation min-h-0 flex-1 overflow-y-auto px-3 py-3 space-y-2">
          {(isAdmin ? ADMIN_NAV_GROUPS : NAV_GROUPS).map((group) => (
            <div key={group.groupName} className="space-y-0.5">
              <p className={`px-3 py-1 text-[11px] font-bold uppercase tracking-widest text-[#E0C788] ${isCollapsed ? "lg:hidden" : ""}`}>
                {group.groupName}
              </p>
              {group.items.map((item) => {
                // /admin is the overview root, so it must only match exactly.
                const isActive = activePath === item.href
                  || (item.href !== "/admin" && activePath.startsWith(`${item.href}/`));
                const Icon = item.icon;

                return (
                  <Link
                    key={item.name}
                    href={navigationHref(item.href)}
                    onClick={onNavigate}
                    aria-current={isActive ? "page" : undefined}
                    aria-label={isCollapsed ? item.name : undefined}
                    title={isCollapsed ? item.name : undefined}
                    className={`flex min-h-9 items-center justify-between rounded-lg px-3 py-2 text-[13px] leading-4 font-semibold transition-[background-color,color,transform,box-shadow] duration-150 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E0C788] ${
                      isCollapsed ? "lg:justify-center lg:px-2" : ""} ${
                      isActive
                        ? "bg-[#C6A75E] text-[#1F2A44] font-bold shadow-md shadow-[#C6A75E]/25"
                        : "text-[#E8DCC8] hover:translate-x-0.5 hover:text-white hover:bg-[#2B3A5E]"
                    }`}
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <Icon
                        className={`h-4 w-4 shrink-0 ${
                          isActive ? "text-[#1F2A44]" : "text-[#C6A75E]"
                        }`}
                      />
                      <span className={`truncate ${isCollapsed ? "lg:hidden" : ""}`}>{item.name}</span>
                    </div>

                    {item.planned && !isPreview && (
                      <span className={`shrink-0 rounded-full border border-[#C6A75E]/40 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-[#E0C788] ${isCollapsed ? "lg:hidden" : ""}`}>
                        Planned (FYP-2)
                      </span>
                    )}
                    {item.badge && (
                      <span
                        className={`text-xs px-2 py-0.5 rounded-full font-bold uppercase tracking-wider ${
                          isActive
                            ? "bg-[#1F2A44] text-[#E8DCC8]"
                            : item.badge === "Demo"
                            ? "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                            : "bg-[#131A2B] text-[#C6A75E] border border-[#C6A75E]/40"
                        } ${isCollapsed ? "lg:hidden" : ""}`}
                      >
                        {item.badge}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
      </div>

      {/* Footer User Profile & Logout */}
      <div className={`relative z-10 shrink-0 border-t border-[#2D3D60] bg-[#131A2B] ${isCollapsed ? "p-2 lg:p-2" : "p-4"}`}>
        {null}
        <div className={`flex items-center justify-between gap-2 px-1 ${isCollapsed ? "lg:flex-col lg:gap-1" : ""}`}>
          <Link
            href={isAdmin ? "/admin" : navigationHref("/profile")}
            onClick={onNavigate}
            className={`flex min-w-0 flex-1 items-center gap-2.5 overflow-hidden rounded-lg p-1 hover:bg-[#2B3A5E] ${isCollapsed ? "lg:h-10 lg:w-10 lg:flex-none lg:justify-center lg:p-0" : ""}`}
            aria-label="Open profile"
          >
            <div className="w-8 h-8 shrink-0 rounded-full bg-[#C6A75E] flex items-center justify-center font-bold text-xs text-[#1F2A44] shadow-sm">
              {initials}
            </div>
            <div className={`min-w-0 overflow-hidden leading-4 ${isCollapsed ? "lg:hidden" : ""}`}>
              <p className="truncate text-xs font-bold text-white">{isAdmin ? "Super Admin" : "Business User"}</p>
              <p className="truncate text-[11px] text-[#E0C788]">{businessName}</p>
            </div>
          </Link>

          {isPreview ? (
            <Link
              href="/login"
              onClick={onNavigate}
              title="Leave preview"
              aria-label="Leave preview"
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg p-1.5 text-[#E8DCC8]/80 transition-colors hover:bg-[#2B3A5E] hover:text-white"
            >
              <LogOut className="w-4 h-4" aria-hidden="true" />
            </Link>
          ) : (
            <button
              type="button"
              onClick={() => {
                clearToken();
                resetBusiness();
                onNavigate();
                router.replace("/login");
              }}
              title="Sign out"
              aria-label="Sign out"
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg p-1.5 text-[#E8DCC8] transition-colors hover:bg-[#2B3A5E] hover:text-[#E0C788] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#E0C788] disabled:opacity-50"
            >
              <LogOut className="w-4 h-4" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
