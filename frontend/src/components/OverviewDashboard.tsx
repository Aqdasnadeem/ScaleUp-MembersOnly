"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  CalendarDays,
  ShoppingBag,
  TrendingUp,
  Wallet,
  AlertTriangle,
  PackageCheck,
  BarChart3,
  FileText,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useBusiness } from "@/hooks/useBusiness";
import {
  getSalesAnalytics,
  getInventoryAlerts,
  listUploads,
  type SalesAnalyticsResponse,
  type SalesTrendInterval,
  type UploadJob,
} from "@/lib/api";
import type { InventoryAlertsResponse } from "@/lib/inventory";
import { formatDate } from "@/lib/date";
import MetricCard from "@/components/MetricCard";

interface DateRange {
  startDate: string;
  endDate: string;
}

function localDateValue(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function defaultDateRange(): DateRange {
  const end = new Date();
  const start = new Date(end);
  start.setDate(start.getDate() - 29);
  return { startDate: localDateValue(start), endDate: localDateValue(end) };
}

function formatCurrency(value: number, currency: string): string {
  return new Intl.NumberFormat("en-PK", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(value);
}

function formatPeriod(value: string, interval: SalesTrendInterval, dateFormat: string): string {
  if (interval === "daily") return formatDate(value, dateFormat);
  const [year, month] = value.split("-");
  return new Date(Date.UTC(Number(year), Number(month) - 1, 1)).toLocaleDateString("en", {
    month: "short",
    year: "2-digit",
    timeZone: "UTC",
  });
}

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function compactCurrency(value: number, currency: string): string {
  const compact = new Intl.NumberFormat("en-PK", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
  return `${currency} ${compact}`;
}

export default function OverviewDashboard() {
  const { business, loading: businessLoading, error: businessError } = useBusiness();
  const [draftRange, setDraftRange] = useState<DateRange>(defaultDateRange);
  const [draftInterval, setDraftInterval] = useState<SalesTrendInterval>("daily");
  const [filters, setFilters] = useState<{ startDate: string; endDate: string; interval: SalesTrendInterval }>(() => ({
    ...defaultDateRange(),
    interval: "daily",
  }));
  const month = currentMonth();
  const [sales, setSales] = useState<SalesAnalyticsResponse | null>(null);
  const [alerts, setAlerts] = useState<InventoryAlertsResponse | null>(null);
  const [uploads, setUploads] = useState<UploadJob[] | null>(null);
  const [expenseTotal, setExpenseTotal] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rangeError, setRangeError] = useState<string | null>(null);

  useEffect(() => {
    if (!business) return;

    let active = true;

    const promises: Promise<void>[] = [];

    promises.push(
      getSalesAnalytics(filters)
        .then((response) => { if (active) setSales(response); })
        .catch((reason: unknown) => {
          if (active) setError(reason instanceof Error ? reason.message : "Unable to load sales overview.");
        }),
    );

    promises.push(
      getInventoryAlerts()
        .then((result) => { if (active) setAlerts(result); })
        .catch(() => { if (active) setAlerts(null); }),
    );

    promises.push(
      listUploads(10)
        .then((result) => { if (active) setUploads(result.items); })
        .catch(() => { if (active) setUploads(null); }),
    );

    promises.push(
      (async () => {
        try {
          const response = await fetch(
            `${(process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "")}/analytics/expenses?month=${encodeURIComponent(month)}`,
            { headers: { Authorization: `Bearer ${typeof window !== "undefined" ? window.localStorage.getItem("scaleup_token") : ""}` } },
          );
          if (response.ok) {
            const body: unknown = await response.json();
            if (body && typeof body === "object" && "categories" in body && Array.isArray((body as { categories: unknown[] }).categories)) {
              const total = (body as { categories: Array<{ total: number }> }).categories.reduce(
                (sum, c) => sum + c.total,
                0,
              );
              if (active) setExpenseTotal(total);
            }
          }
        } catch {
          if (active) setExpenseTotal(null);
        }
      })(),
    );

    Promise.all(promises).finally(() => {
      if (active) setLoading(false);
    });

    return () => {
      active = false;
    };
  }, [business, filters, month]);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draftRange.startDate || !draftRange.endDate) {
      setRangeError("Choose both a start date and an end date.");
      return;
    }
    if (draftRange.startDate > draftRange.endDate) {
      setRangeError("Start date must be on or before end date.");
      return;
    }
    setRangeError(null);
    setLoading(true);
    setError(null);
    setSales(null);
    setFilters({ ...draftRange, interval: draftInterval });
  }

  const currency = business?.currency ?? "PKR";
  const dateFormat = business?.date_format ?? "DD/MM/YYYY";
  const chartData = sales?.trend.map((point) => ({
    ...point,
    label: formatPeriod(point.period, filters.interval, dateFormat),
  })) ?? [];

  const lowStockCount = alerts?.alerts.filter((a) => a.status === "low_stock").length ?? 0;
  const stockoutCount = alerts?.alerts.filter((a) => a.status === "stockout").length ?? 0;
  const pendingUploads = uploads?.filter((u) => u.status === "pending" || u.status === "processing").length ?? 0;
  const completedUploads = uploads?.filter((u) => u.status === "completed").length ?? 0;

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-12">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-bold uppercase tracking-widest text-[#72571F]">
            {business?.business_name ?? "Business overview"}
          </p>
          <h1 className="mt-1 text-2xl font-bold text-[#1B2540] sm:text-3xl">Business dashboard</h1>
          <p className="mt-1 text-sm leading-6 text-[#46516A]">
            A summary across sales, inventory, expenses and recent uploads.
          </p>
        </div>
        <Link
          href="/upload"
          className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#1B2540] px-5 py-3 text-sm font-bold text-[#F7F3EC] hover:bg-[#293655] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]"
        >
          <ShoppingBag className="h-4 w-4 text-[#C9A45C]" aria-hidden="true" />
          Upload data
        </Link>
      </header>

      <section className="rounded-2xl border border-[#D8CCB8] bg-[#F7F3EC] p-4 sm:p-5" aria-labelledby="overview-filters-heading">
        <div className="mb-3 flex items-center gap-2">
          <CalendarDays className="h-5 w-5 text-[#72571F]" aria-hidden="true" />
          <h2 id="overview-filters-heading" className="text-base font-bold text-[#1B2540]">
            Date range
          </h2>
        </div>
        <form onSubmit={applyFilters} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_1fr_auto] lg:items-end">
          <label className="block text-sm font-semibold text-[#1B2540]" htmlFor="overview-start-date">
            From
            <input
              id="overview-start-date"
              type="date"
              required
              value={draftRange.startDate}
              onChange={(event) => setDraftRange((current) => ({ ...current, startDate: event.target.value }))}
              className="mt-1 block min-h-11 w-full rounded-lg border border-[#8A754B] bg-white px-3 text-sm text-[#1B2540] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]"
            />
          </label>
          <label className="block text-sm font-semibold text-[#1B2540]" htmlFor="overview-end-date">
            To
            <input
              id="overview-end-date"
              type="date"
              required
              value={draftRange.endDate}
              onChange={(event) => setDraftRange((current) => ({ ...current, endDate: event.target.value }))}
              className="mt-1 block min-h-11 w-full rounded-lg border border-[#8A754B] bg-white px-3 text-sm text-[#1B2540] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]"
            />
          </label>
          <label className="block text-sm font-semibold text-[#1B2540]" htmlFor="overview-interval">
            Trend interval
            <select
              id="overview-interval"
              value={draftInterval}
              onChange={(event) => setDraftInterval(event.target.value as SalesTrendInterval)}
              className="mt-1 block min-h-11 w-full rounded-lg border border-[#8A754B] bg-white px-3 text-sm text-[#1B2540] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]"
            >
              <option value="daily">Daily</option>
              <option value="monthly">Monthly</option>
            </select>
          </label>
          <button
            type="submit"
            className="inline-flex min-h-11 items-center justify-center rounded-lg bg-[#C9A45C] px-5 py-2 text-sm font-bold text-[#1B2540] hover:bg-[#D8B978] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1B2540]"
          >
            Apply filters
          </button>
        </form>
        {rangeError && <p className="mt-3 text-sm font-semibold text-[#8B2F2F]" role="alert">{rangeError}</p>}
      </section>

      {businessError && (
        <p className="rounded-xl border border-[#8B2F2F] bg-white p-4 text-sm font-semibold text-[#8B2F2F]" role="alert">
          Unable to load your business details. Sign in again and retry.
        </p>
      )}
      {error && (
        <p className="rounded-xl border border-[#8B2F2F] bg-white p-4 text-sm font-semibold text-[#8B2F2F]" role="alert">
          {error}
        </p>
      )}

      <section aria-label="Business key performance indicators" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <MetricCard
          title="Gross revenue"
          value={sales ? formatCurrency(sales.metrics.gross_revenue, currency) : loading && !businessError ? "Loading…" : "—"}
          subtitle="Total gross sales within the selected dates."
          icon={Wallet}
        />
        <MetricCard
          title="Orders"
          value={sales ? sales.metrics.orders.toLocaleString("en-PK") : loading && !businessError ? "Loading…" : "—"}
          subtitle="Distinct orders within the selected dates."
          icon={ShoppingBag}
        />
        <MetricCard
          title="Low stock alerts"
          value={loading && !businessError ? "Loading…" : lowStockCount + stockoutCount}
          subtitle={stockoutCount > 0 ? `${stockoutCount} stockout${stockoutCount === 1 ? "" : "s"}, ${lowStockCount} low stock` : "All products above threshold"}
          icon={AlertTriangle}
        />
        <MetricCard
          title="Pending uploads"
          value={loading && !businessError ? "Loading…" : pendingUploads}
          subtitle={`${completedUploads} completed, ${pendingUploads} in progress`}
          icon={FileText}
        />
        <MetricCard
          title="Expenses this month"
          value={expenseTotal !== null ? formatCurrency(expenseTotal, currency) : loading && !businessError ? "Loading…" : "—"}
          subtitle={month ? `Spending for ${month}` : "—"}
          icon={BarChart3}
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6" aria-labelledby="sales-trend-heading">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 id="sales-trend-heading" className="text-lg font-bold text-[#F7F3EC]">
                Sales trend
              </h2>
              <p className="mt-1 text-sm text-[#D8DCE6]">
                {filters.interval === "daily" ? "Daily" : "Monthly"} gross revenue and orders.
              </p>
            </div>
            {loading && !businessLoading && !businessError && (
              <p className="text-sm font-semibold text-[#F7F3EC]" role="status">Loading sales data…</p>
            )}
          </div>

          {businessLoading ? (
            <p className="mt-5 rounded-xl border border-[#53617A] bg-[#222E4B] p-5 text-sm text-[#F7F3EC]" role="status">
              Loading business details…
            </p>
          ) : businessError ? (
            <p className="mt-5 rounded-xl border border-[#8B2F2F] bg-[#222E4B] p-5 text-sm text-[#F7F3EC]">
              Sales data is unavailable until your business details can be loaded.
            </p>
          ) : loading ? (
            <p className="mt-5 rounded-xl border border-[#53617A] bg-[#222E4B] p-5 text-sm text-[#F7F3EC]" role="status">
              Loading sales data…
            </p>
          ) : !sales || chartData.length === 0 ? (
            <p className="mt-5 rounded-xl border border-dashed border-[#8A754B] bg-[#222E4B] p-6 text-sm text-[#F7F3EC]">
              No sales records were found for this date range.
            </p>
          ) : (
            <div className="mt-5 h-64 w-full" role="img" aria-label="Sales trend chart">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 8, right: 12, left: 8, bottom: 4 }}>
                  <CartesianGrid stroke="#53617A" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="label"
                    tick={{ fill: "#F7F3EC", fontSize: 12 }}
                    tickLine={false}
                    axisLine={{ stroke: "#8290A8" }}
                    minTickGap={24}
                  />
                  <YAxis
                    yAxisId="revenue"
                    tick={{ fill: "#C9A45C", fontSize: 12 }}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(value: number) => compactCurrency(value, currency)}
                    width={72}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#F7F3EC", border: "1px solid #C9A45C", borderRadius: 10 }}
                    labelStyle={{ color: "#1B2540", fontWeight: 700 }}
                    formatter={(value, name) => [
                      String(name) === "Gross revenue"
                        ? formatCurrency(Number(value), currency)
                        : Number(value).toLocaleString("en-PK"),
                      String(name),
                    ]}
                  />
                  <Legend wrapperStyle={{ color: "#F7F3EC", paddingTop: 12 }} />
                  <Line
                    yAxisId="revenue"
                    type="monotone"
                    dataKey="gross_revenue"
                    name="Gross revenue"
                    stroke="#C9A45C"
                    strokeWidth={3}
                    dot={{ r: 3, fill: "#C9A45C" }}
                    activeDot={{ r: 6 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
          <Link
            href="/analytics/sales"
            className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-[#C9A45C] hover:text-[#E0C788]"
          >
            View full sales analytics <span aria-hidden="true">→</span>
          </Link>
        </section>

        <section className="rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6" aria-labelledby="stock-alerts-heading">
          <h2 id="stock-alerts-heading" className="text-lg font-bold text-[#F7F3EC]">Stock alerts</h2>
          <p className="mt-1 text-sm text-[#D8DCE6]">Based on latest inventory snapshots.</p>
          {loading && !businessError ? (
            <p className="mt-5 text-sm text-[#D8DCE6]" role="status">Loading stock alerts…</p>
          ) : !alerts?.has_inventory ? (
            <p className="mt-5 text-sm text-[#D8DCE6]">No inventory snapshots found. Upload inventory data to see stock levels.</p>
          ) : alerts.alerts.length === 0 ? (
            <p className="mt-5 text-sm text-[#D8DCE6]">All products are stocked above the low-stock threshold.</p>
          ) : (
            <ul className="mt-4 divide-y divide-[#53617A] max-h-60 overflow-y-auto">
              {alerts.alerts.slice(0, 5).map((item) => (
                <li key={item.product_id} className="py-2">
                  <div className="flex items-center justify-between gap-3">
                    <span className="min-w-0">
                      <span className="block font-bold text-[#F7F3EC]">{item.product_name}</span>
                      <span className="block text-xs text-[#D8DCE6]">{item.product_key}</span>
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        item.status === "stockout"
                          ? "border border-rose-500/40 bg-rose-500/20 text-rose-300"
                          : "border border-[#C9A45C] bg-[#C9A45C]/20 text-[#F7F3EC]"
                      }`}
                    >
                      {item.status === "stockout" ? "Stockout" : "Low stock"}
                    </span>
                    <span className="text-right text-sm">{item.stock_quantity} units</span>
                  </div>
                </li>
              ))}
              {alerts.alerts.length > 5 && (
                <li className="py-2 text-xs text-[#D8DCE6]/70">
                  And {alerts.alerts.length - 5} more…
                </li>
              )}
            </ul>
          )}
          <Link
            href="/analytics/inventory"
            className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-[#C9A45C] hover:text-[#E0C788]"
          >
            View inventory <span aria-hidden="true">→</span>
          </Link>
        </section>

        <section className="rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6" aria-labelledby="recent-uploads-heading">
          <h2 id="recent-uploads-heading" className="text-lg font-bold text-[#F7F3EC]">Recent uploads</h2>
          <p className="mt-1 text-sm text-[#D8DCE6]">Your latest file uploads.</p>
          {loading && !businessError ? (
            <p className="mt-5 text-sm text-[#D8DCE6]" role="status">Loading uploads…</p>
          ) : !uploads || uploads.length === 0 ? (
            <p className="mt-5 text-sm text-[#D8DCE6]">No uploads yet. Upload sales, inventory, expenses or feedback data.</p>
          ) : (
            <ul className="mt-4 divide-y divide-[#53617A] max-h-60 overflow-y-auto">
              {uploads.slice(0, 5).map((job) => (
                <li key={job.job_id} className="py-2">
                  <div className="flex items-center justify-between gap-3">
                    <span className="min-w-0">
                      <span className="block font-bold text-[#F7F3EC]">{job.file_name}</span>
                      <span className="block text-xs text-[#D8DCE6]">{job.upload_type}</span>
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        job.status === "completed"
                          ? "border border-emerald-500/40 bg-emerald-500/20 text-emerald-300"
                          : job.status === "failed"
                            ? "border border-rose-500/40 bg-rose-500/20 text-rose-300"
                            : "border border-[#C9A45C] bg-[#C9A45C]/20 text-[#F7F3EC]"
                      }`}
                    >
                      {job.status.replace(/_/g, " ")}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <Link
            href="/history"
            className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-[#C9A45C] hover:text-[#E0C788]"
          >
            View upload history <span aria-hidden="true">→</span>
          </Link>
        </section>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link
          href="/analytics/sales"
          className="group block rounded-2xl border border-[#354261] bg-[#1B2540] p-6 text-[#F7F3EC] shadow-sm hover:border-[#C9A45C] transition-colors"
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-semibold text-[#C9A45C]">Sales &amp; revenue</p>
              <p className="mt-1 text-xs text-[#D8DCE6]">Gross revenue, orders, AOV, trend</p>
            </div>
            <TrendingUp className="h-5 w-5 text-[#C9A45C]/60 group-hover:text-[#C9A45C] transition-colors" aria-hidden="true" />
          </div>
        </Link>
        <Link
          href="/analytics/inventory"
          className="group block rounded-2xl border border-[#354261] bg-[#1B2540] p-6 text-[#F7F3EC] shadow-sm hover:border-[#C9A45C] transition-colors"
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-semibold text-[#C9A45C]">Inventory</p>
              <p className="mt-1 text-xs text-[#D8DCE6]">Stock levels, alerts, history</p>
            </div>
            <PackageCheck className="h-5 w-5 text-[#C9A45C]/60 group-hover:text-[#C9A45C] transition-colors" aria-hidden="true" />
          </div>
        </Link>
        <Link
          href="/analytics/expenses"
          className="group block rounded-2xl border border-[#354261] bg-[#1B2540] p-6 text-[#F7F3EC] shadow-sm hover:border-[#C9A45C] transition-colors"
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-semibold text-[#C9A45C]">Expenses</p>
              <p className="mt-1 text-xs text-[#D8DCE6]">Category spending, monthly trend</p>
            </div>
            <BarChart3 className="h-5 w-5 text-[#C9A45C]/60 group-hover:text-[#C9A45C] transition-colors" aria-hidden="true" />
          </div>
        </Link>
        <Link
          href="/analytics/feedback"
          className="group block rounded-2xl border border-[#354261] bg-[#1B2540] p-6 text-[#F7F3EC] shadow-sm hover:border-[#C9A45C] transition-colors"
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-semibold text-[#C9A45C]">Customer reviews</p>
              <p className="mt-1 text-xs text-[#D8DCE6]">Feedback ratings and insights</p>
            </div>
            <FileText className="h-5 w-5 text-[#C9A45C]/60 group-hover:text-[#C9A45C] transition-colors" aria-hidden="true" />
          </div>
        </Link>
      </section>
    </div>
  );
}
