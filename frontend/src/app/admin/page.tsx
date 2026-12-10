"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, Users, AlertTriangle, Activity } from "lucide-react";
import { ApiError, adminListJobs, adminOverview, type AdminJob, type AdminOverview } from "@/lib/api";
import MetricCard from "@/components/MetricCard";
import Skeleton from "@/components/Skeleton";
import StatusBadge from "@/components/StatusBadge";
import { useAdminBusinesses } from "@/hooks/useAdminBusinessNames";

const RECENT_JOBS_LIMIT = 10;

export default function AdminOverviewPage() {
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [jobs, setJobs] = useState<AdminJob[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { names } = useAdminBusinesses();

  useEffect(() => {
    let active = true;
    Promise.all([adminOverview(), adminListJobs(RECENT_JOBS_LIMIT)])
      .then(([overviewResult, jobsResult]) => {
        if (!active) return;
        setOverview(overviewResult);
        setJobs(jobsResult.items);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        setError(reason instanceof ApiError ? reason.message : "Unable to load the admin overview.");
      });
    return () => { active = false; };
  }, []);

  const totalBusinesses = overview
    ? Object.values(overview.businesses_by_status).reduce((sum, n) => sum + n, 0)
    : 0;
  const proBusinesses = overview?.businesses_by_plan.pro ?? 0;
  const suspendedBusinesses = overview?.businesses_by_status.suspended ?? 0;
  const jobsLast7Days = overview
    ? Object.values(overview.jobs_last_7_days).reduce((sum, n) => sum + n, 0)
    : 0;

  return (
    <div className="space-y-6 pb-12">
      <header>
        <h1 className="text-2xl font-extrabold tracking-tight text-[#1F2A44] sm:text-3xl">Platform overview</h1>
        <p className="mt-1 text-sm text-[#4B5468]">Counts only — no business, customer or feedback rows.</p>
      </header>

      {error && (
        <p className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900" role="alert">
          Unable to load the overview: {error}
        </p>
      )}

      {!overview && !error && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4" role="status" aria-label="Loading overview">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-28 w-full rounded-2xl" />)}
        </div>
      )}

      {overview && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard title="Businesses" value={totalBusinesses} icon={Building2} subtitle={`${suspendedBusinesses} suspended`} />
            <MetricCard title="Pro plan" value={proBusinesses} icon={Activity} subtitle={`of ${totalBusinesses} businesses`} />
            <MetricCard title="Users" value={overview.users_count} icon={Users} />
            <MetricCard title="Failed jobs (all time)" value={overview.failed_jobs} icon={AlertTriangle} subtitle={`${overview.jobs_last_7_days.failed ?? 0} failed of ${jobsLast7Days} jobs in the last 7 days`} />
          </div>

          <section className="rounded-2xl border border-[#2D3D60] bg-gradient-to-br from-[#1F2A44] to-[#16203A] p-5 text-[#E8DCC8] shadow-lg shadow-[#1F2A44]/20 sm:p-6">
            <h2 className="text-lg font-bold text-white">Jobs by status <span className="text-sm font-medium text-[#E0C788]">(last 7 days)</span></h2>
            {Object.keys(overview.jobs_last_7_days).length === 0 ? (
              <p className="mt-3 text-sm text-[#E0C788]">
                No ingestion jobs in the last 7 days.
                {overview.failed_jobs > 0 && ` ${overview.failed_jobs} older failed job${overview.failed_jobs === 1 ? "" : "s"} exist; see the list below.`}
              </p>
            ) : (
              <ul className="mt-4 flex flex-wrap gap-3">
                {Object.entries(overview.jobs_last_7_days).map(([status, count]) => (
                  <li key={status} className="flex items-baseline gap-2 rounded-xl border border-[#C6A75E]/40 bg-[#131A2B] px-4 py-2 text-sm text-[#E8DCC8]">
                    <span className="text-xl font-extrabold tabular-nums text-[#E0C788]">{count}</span>
                    <span className="font-medium">{status.replace(/_/g, " ")}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      <section className="admin-card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-[#1F2A44]">Recent jobs (all businesses)</h2>
            <p className="text-xs text-[#4B5468]">Latest {RECENT_JOBS_LIMIT} jobs regardless of date, newest first.</p>
          </div>
          <div className="flex gap-2 text-sm font-bold">
            <Link href="/admin/businesses" className="rounded-lg border border-[#D5C3A5] px-3 py-1.5 text-[#1F2A44] transition-colors hover:bg-[#FAF6EF]">Businesses</Link>
            <Link href="/admin/users" className="rounded-lg border border-[#D5C3A5] px-3 py-1.5 text-[#1F2A44] transition-colors hover:bg-[#FAF6EF]">Users</Link>
          </div>
        </div>
        {!jobs ? (
          <div className="mt-4 space-y-2" role="status" aria-label="Loading recent jobs">
            {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-9 w-full" />)}
          </div>
        ) : jobs.length === 0 ? (
          <p className="mt-4 text-sm text-[#4B5468]">No ingestion jobs yet.</p>
        ) : (
          <div className="mt-4 overflow-x-auto rounded-xl border border-[#E8DCC8]">
            <table className="admin-table min-w-[640px]">
              <thead>
                <tr>
                  <th>Business</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Rows</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EFE6D4]">
                {jobs.map((job) => (
                  <tr key={job.job_id} className="align-top">
                    <td>
                      <Link href={`/admin/businesses/${job.business_id}`} className="font-bold text-[#1F2A44] underline decoration-[#C6A75E] underline-offset-2 hover:text-[#72571F]">
                        {names.get(job.business_id) ?? `${job.business_id.slice(0, 8)}…`}
                      </Link>
                    </td>
                    <td>{job.upload_type}</td>
                    <td>
                      <StatusBadge value={job.status} />
                      {job.error_message && (
                        <details className="mt-2 text-xs text-[#4B5468]">
                          <summary className="cursor-pointer font-bold text-[#72571F]">View details</summary>
                          <p className="mt-1 max-w-md whitespace-pre-wrap break-words rounded-lg border border-[#E8DCC8] bg-[#FAF6EF] p-2 font-mono text-[11px] text-[#1F2A44]">{job.error_message}</p>
                          <p className="mt-1">
                            Loaded {job.loaded_rows ?? 0}, rejected {job.rejected_rows ?? 0}, skipped {job.skipped_rows ?? 0} of {job.total_rows ?? 0} rows.
                          </p>
                        </details>
                      )}
                    </td>
                    <td className="tabular-nums">{job.loaded_rows}/{job.total_rows}</td>
                    <td className="whitespace-nowrap text-xs text-[#4B5468]">{new Date(job.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
