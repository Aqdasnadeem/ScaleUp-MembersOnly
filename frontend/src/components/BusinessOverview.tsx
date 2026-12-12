"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BotMessageSquare, PackageCheck, ReceiptText, TrendingUp, UploadCloud } from "lucide-react";
import MetricCard from "@/components/MetricCard";
import { useBusiness } from "@/hooks/useBusiness";
import { getExpenseCategories, getInventoryAlerts, getSalesAnalytics, listUploads, type SalesAnalyticsResponse, type UploadJob } from "@/lib/api";
import { formatDate } from "@/lib/date";
import type { ExpenseCategoriesResponse } from "@/lib/expenses";
import type { InventoryAlertsResponse } from "@/lib/inventory";

type Result<T> = { status: "loading" } | { status: "error" } | { status: "ready"; data: T };

function localDate(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

function period() {
  const end = new Date();
  const start = new Date(end);
  start.setDate(start.getDate() - 29);
  return { startDate: localDate(start), endDate: localDate(end), interval: "daily" as const, month: localDate(end).slice(0, 7) };
}

export default function BusinessOverview() {
  const { business, loading: businessLoading, error: businessError } = useBusiness();
  const [dates] = useState(period);
  const [sales, setSales] = useState<Result<SalesAnalyticsResponse>>({ status: "loading" });
  const [expenses, setExpenses] = useState<Result<ExpenseCategoriesResponse>>({ status: "loading" });
  const [inventory, setInventory] = useState<Result<InventoryAlertsResponse>>({ status: "loading" });
  const [uploads, setUploads] = useState<Result<UploadJob[]>>({ status: "loading" });
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!business) return;
    let active = true;
    getSalesAnalytics(dates).then(
      (data) => { if (active) setSales({ status: "ready", data }); },
      () => { if (active) setSales({ status: "error" }); },
    );
    getExpenseCategories(dates.month).then(
      (data) => { if (active) setExpenses({ status: "ready", data }); },
      () => { if (active) setExpenses({ status: "error" }); },
    );
    getInventoryAlerts().then(
      (data) => { if (active) setInventory({ status: "ready", data }); },
      () => { if (active) setInventory({ status: "error" }); },
    );
    listUploads(5).then(
      ({ items }) => { if (active) setUploads({ status: "ready", data: items }); },
      () => { if (active) setUploads({ status: "error" }); },
    );
    return () => { active = false; };
  }, [business, dates, retry]);

  function retryLoading() {
    setSales({ status: "loading" });
    setExpenses({ status: "loading" });
    setInventory({ status: "loading" });
    setUploads({ status: "loading" });
    setRetry((value) => value + 1);
  }

  const money = (amount: number) => new Intl.NumberFormat("en-PK", {
    style: "currency",
    currency: business?.currency ?? "PKR",
    maximumFractionDigits: 2,
  }).format(amount);
  const unavailable = businessError ? "—" : "Loading…";
  const salesValue = sales.status === "ready" ? money(sales.data.metrics.gross_revenue) : sales.status === "error" ? "Unavailable" : unavailable;
  const expenseValue = expenses.status === "ready"
    ? money(expenses.data.categories.reduce((total, category) => total + category.total, 0))
    : expenses.status === "error" ? "Unavailable" : unavailable;
  const stockValue = inventory.status === "ready"
    ? inventory.data.has_inventory ? inventory.data.alerts.length : "No inventory"
    : inventory.status === "error" ? "Unavailable" : unavailable;
  const hasError = [sales.status, expenses.status, inventory.status, uploads.status].includes("error");

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-12">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-bold uppercase tracking-widest text-[#72571F]">{business?.business_name ?? "Your business"}</p>
          <h1 className="mt-1 text-2xl font-bold text-[#1F2A44] sm:text-3xl">Business overview</h1>
          <p className="mt-1 text-sm leading-6 text-[#5B6475]">See your business at a glance and pick up where you left off.</p>
        </div>
        <Link href="/upload" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#1F2A44] px-5 py-3 text-sm font-bold text-white hover:bg-[#2B3A5E]">
          <UploadCloud className="h-4 w-4 text-[#E0C788]" aria-hidden="true" /> Upload data
        </Link>
      </header>

      {businessError && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">Your business details could not be loaded. Please sign in again.</p>}
      {businessLoading && <p role="status" className="text-sm text-[#5B6475]">Loading business details…</p>}
      {hasError && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <p>Sorry, some dashboard information could not be loaded.</p>
          <button type="button" onClick={retryLoading} className="mt-2 font-bold underline">Try again</button>
        </div>
      )}

      <section aria-label="Business summary" className="grid gap-4 md:grid-cols-3">
        <MetricCard title="Sales" value={salesValue} subtitle="Gross revenue over the last 30 days" icon={TrendingUp} />
        <MetricCard title="Expenses" value={expenseValue} subtitle={`Recorded spending in ${dates.month}`} icon={ReceiptText} />
        <MetricCard title="Stock alerts" value={stockValue} subtitle="Low-stock and out-of-stock products" icon={PackageCheck} />
      </section>

      <section aria-labelledby="quick-actions-heading">
        <h2 id="quick-actions-heading" className="text-lg font-bold text-[#1F2A44]">What would you like to do?</h2>
        <div className="mt-3 grid gap-4 md:grid-cols-3">
          {[
            { href: "/agent", title: "Ask your assistant", text: "Ask a question about your business data.", icon: BotMessageSquare },
            { href: "/analytics/inventory", title: "Review inventory", text: "Check stock levels and products.", icon: PackageCheck },
            { href: "/analytics/sales", title: "Explore sales", text: "Open detailed revenue and order trends.", icon: TrendingUp },
          ].map(({ href, title, text, icon: Icon }) => (
            <Link key={href} href={href} className="rounded-2xl border border-[#E8DCC8] bg-white p-5 shadow-sm transition hover:border-[#C6A75E]">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#1F2A44] text-[#E0C788]"><Icon className="h-5 w-5" aria-hidden="true" /></span>
              <span className="mt-4 flex items-center justify-between gap-2 text-sm font-bold text-[#1F2A44]">{title}<ArrowRight className="h-4 w-4 text-[#72571F]" aria-hidden="true" /></span>
              <span className="mt-1 block text-sm text-[#5B6475]">{text}</span>
            </Link>
          ))}
        </div>
      </section>

      <section aria-labelledby="recent-uploads-heading" className="rounded-2xl border border-[#E8DCC8] bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 id="recent-uploads-heading" className="text-lg font-bold text-[#1F2A44]">Recent uploads</h2>
            <p className="mt-1 text-sm text-[#5B6475]">Your five most recent files.</p>
          </div>
          <Link href="/history" className="text-sm font-bold text-[#72571F] underline">View history</Link>
        </div>
        {businessError || uploads.status === "error" ? <p className="mt-4 text-sm text-[#5B6475]">Upload information is unavailable.</p>
          : uploads.status === "loading" ? <p role="status" className="mt-4 text-sm text-[#5B6475]">Loading uploads…</p>
          : uploads.data.length === 0 ? <p className="mt-4 text-sm text-[#5B6475]">No uploads yet. Upload a file to get started.</p>
          : <ul className="mt-3 divide-y divide-[#E8DCC8]">{uploads.data.map((job) => (
            <li key={String(job.job_id)} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <div className="min-w-0">
                <p className="break-all text-sm font-semibold text-[#1F2A44]">{job.file_name}</p>
                <p className="mt-1 text-xs text-[#5B6475]">{job.upload_type} · {formatDate(job.created_at, business?.date_format)}</p>
              </div>
              <span className="rounded-full bg-[#F6F1E8] px-3 py-1 text-xs font-semibold text-[#1F2A44]">{job.status.replaceAll("_", " ")}</span>
            </li>
          ))}</ul>}
      </section>
    </div>
  );
}
