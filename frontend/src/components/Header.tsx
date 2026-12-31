"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell, Menu, X } from "lucide-react";

interface HeaderProps {
  isMobileMenuOpen: boolean;
  onMenuClick: () => void;
  isPreview?: boolean;
}

export default function Header({
  isMobileMenuOpen,
  onMenuClick,
  isPreview = false,
}: HeaderProps) {
  const pathname = usePathname();

  const pageTitles: Record<string, string> = {
    "/dashboard": "Overview",
    "/analytics/sales": "Sales and revenue",
    "/analytics/inventory": "Inventory",
    "/analytics/expenses": "Expenses",
    "/analytics/feedback": "Customer reviews",
    "/forecasting": "Forecasting",
    "/upload": "Upload data",
    "/history": "History",
    "/profile": "Profile",
    "/agent": "Assistant",
    "/investigation": "Investigation",
    "/evidence": "Evidence",
    "/recommendations": "Recommendations",
    "/anomalies": "Anomalies",
    "/alerts": "Alerts",
    "/dashboard/reports": "Business reports",
    "/reports": "Reports",
    "/data": "Data",
    "/admin": "Overview",
    "/admin/businesses": "Businesses",
    "/admin/users": "Users",
  };
  const currentPath = pathname.startsWith("/demo/") ? pathname.slice(5) : pathname;
  const title = pageTitles[currentPath] ?? "Workspace";

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-[#E8DCC8]/80 bg-[#FAF6EF]/95 px-4 backdrop-blur-md sm:px-6 md:px-8 print:hidden">
      <button
        type="button"
        onClick={onMenuClick}
        aria-label={isMobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
        id="mobile-navigation-toggle"
        aria-controls="primary-navigation"
        aria-expanded={isMobileMenuOpen}
        className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#E8DCC8] bg-white text-[#1F2A44] transition-colors hover:bg-[#F6F1E8] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#88682A] lg:hidden"
      >
        {isMobileMenuOpen ? (
          <X aria-hidden="true" className="h-5 w-5" />
        ) : (
          <Menu aria-hidden="true" className="h-5 w-5" />
        )}
      </button>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-bold text-[#1F2A44]">{title}</p>
        <p className="hidden text-xs font-medium text-[#5B6475] sm:block">
          ScaleUp workspace
        </p>
      </div>

      <div className="flex shrink-0 items-center gap-2.5">
        {/* Anomaly Notification */}
        {isPreview && <Link
          href="/demo/anomalies"
          className="relative p-2 text-[#1F2A44] hover:text-gold-text bg-[#F6F1E8] hover:bg-white rounded-xl transition-all border border-[#E8DCC8]"
          title="Alerts"
        >
          <Bell className="w-4 h-4" />
          <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-[#C6A75E] ring-2 ring-white" />
        </Link>}

      </div>
    </header>
  );
}
