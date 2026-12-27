"use client";

import React from "react";
import Sidebar from "./Sidebar";
import Header from "./Header";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useSidebarPreference } from "@/hooks/useSidebarPreference";
import { useDelayedLoading } from "@/hooks/useDelayedLoading";
import { getRole, getToken } from "@/lib/api";

const subscribeNoop = () => () => {};

function isPublicPath(pathname: string): boolean {
  return pathname === "/"
    || pathname === "/how-it-works"
    || pathname === "/login"
    || pathname === "/signin"
    || pathname === "/signup"
    || pathname === "/forgot-password"
    || pathname === "/reset-password"
    || pathname === "/demo"
    || pathname.startsWith("/demo/");
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isAuthPage = ["/login", "/signin", "/signup"].includes(pathname);
  const isDemoPage = pathname === "/demo" || pathname.startsWith("/demo/");
  const isProtectedPage = !isPublicPath(pathname);
  const hasToken = useSyncExternalStore(subscribeNoop, () => getToken() !== null, () => false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useSidebarPreference();
  const mobileMenuWasOpen = useRef(false);
  const isAllowed = !isProtectedPage || hasToken;
  const [isNavigating, setIsNavigating] = useState(false);
  const [navigationStartPathname, setNavigationStartPathname] = useState<string | null>(null);
  // Derived at render time, not reset from an effect: once the route actually changes, the
  // navigation this click started is over, regardless of whether anything has reset `isNavigating`.
  const stillNavigating = isNavigating && navigationStartPathname === pathname;
  const showRouteProgress = useDelayedLoading(stillNavigating);

  const handleNavClickCapture = (event: React.MouseEvent<HTMLElement>) => {
    if (!(event.target instanceof Element)) return;
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

    const link = event.target.closest<HTMLAnchorElement>("a[href]");
    if (!link) return;

    let destination: URL;
    try {
      destination = new URL(link.href);
    } catch {
      return;
    }
    if (destination.origin !== window.location.origin) return;
    if (destination.pathname === pathname) return;

    setNavigationStartPathname(pathname);
    setIsNavigating(true);
  };

  const prefetchRouteOnIntent = (
    event: React.PointerEvent<HTMLElement> | React.FocusEvent<HTMLElement>,
  ) => {
    if (!(event.target instanceof Element)) return;

    const link = event.target.closest<HTMLAnchorElement>("a[href]");
    if (!link) return;
    if (
      event.type === "pointerover" &&
      event.relatedTarget instanceof Node &&
      link.contains(event.relatedTarget)
    ) {
      return;
    }

    const destination = new URL(link.href);
    if (destination.origin !== window.location.origin) return;
    if (
      destination.pathname === pathname &&
      destination.search === window.location.search
    ) {
      return;
    }

    router.prefetch(`${destination.pathname}${destination.search}`);
  };

  useEffect(() => {
    const homeFor = () => (getRole() === "super_admin" ? "/admin" : "/dashboard");
    if (pathname === "/" && getToken()) {
      router.replace(homeFor());
    } else if (isProtectedPage) {
      if (!getToken()) {
        const returnTo = `${window.location.pathname}${window.location.search}`;
        router.replace(`/login?next=${encodeURIComponent(returnTo)}`);
      } else if (pathname.startsWith("/admin") && getRole() !== "super_admin") {
        // UX only: the real protection is the 403 every /admin API route already returns.
        router.replace("/dashboard");
      } else if (!pathname.startsWith("/admin") && getRole() === "super_admin") {
        router.replace("/admin");
      }
    } else if (isAuthPage && getToken()) {
      router.replace(homeFor());
    } else if (isDemoPage && getToken()) {
      router.replace(homeFor());
    }
  }, [isAuthPage, isDemoPage, isProtectedPage, pathname, router]);

  useEffect(() => {
    if (isMobileMenuOpen && !mobileMenuWasOpen.current) {
      document.querySelector<HTMLAnchorElement>("#primary-navigation a[href]")?.focus();
    } else if (!isMobileMenuOpen && mobileMenuWasOpen.current) {
      document.getElementById("mobile-navigation-toggle")?.focus();
    }
    mobileMenuWasOpen.current = isMobileMenuOpen;
  }, [isMobileMenuOpen]);

  useEffect(() => {
    if (!isMobileMenuOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setIsMobileMenuOpen(false);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [isMobileMenuOpen]);

  if (!isProtectedPage) {
    if (isDemoPage && hasToken) {
      return <main className="min-h-screen bg-[#F6F1E8]" aria-label="Opening your dashboard" />;
    }
    return (
      <div
        className="min-h-screen bg-[#F6F1E8]"
        onPointerOver={prefetchRouteOnIntent}
        onFocusCapture={prefetchRouteOnIntent}
      >
        {children}
      </div>
    );
  }
  if (!isAllowed) {
    return <main className="min-h-screen bg-[#F6F1E8]" aria-label="Checking account session" />;
  }

  return (
    <div
      className="flex min-h-screen bg-[#F6F1E8] text-[#1F2A44]"
      onPointerOver={prefetchRouteOnIntent}
      onFocusCapture={prefetchRouteOnIntent}
      onClickCapture={handleNavClickCapture}
    >
      {showRouteProgress && (
        <div aria-hidden="true" className="fixed left-0 top-0 z-[100] h-1 w-full overflow-hidden bg-transparent">
          <div className="route-progress-bar h-full w-1/3 bg-[#C6A75E]" />
        </div>
      )}
      {isMobileMenuOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setIsMobileMenuOpen(false)}
          className="fixed inset-x-0 bottom-0 top-16 z-40 bg-[#131A2B]/55 lg:hidden"
        />
      )}
      <Sidebar
        isMobileOpen={isMobileMenuOpen}
        isCollapsed={isSidebarCollapsed}
        onNavigate={() => setIsMobileMenuOpen(false)}
        onSidebarToggle={() => setIsSidebarCollapsed((isCollapsed) => !isCollapsed)}
        businessName="Your business"
        isDemo={false}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          isMobileMenuOpen={isMobileMenuOpen}
          onMenuClick={() => setIsMobileMenuOpen((isOpen) => !isOpen)}
        />
        <main className="flex-1 p-6 md:p-8 max-w-7xl w-full mx-auto overflow-y-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
