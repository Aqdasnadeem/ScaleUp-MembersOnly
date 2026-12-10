"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ApiError, adminCreateBusiness, adminListBusinesses, adminUpdateBusiness, adminUpdatePlan, type AdminBusiness } from "@/lib/api";
import { useAsyncAction } from "@/hooks/useAsyncAction";
import Button from "@/components/Button";
import Skeleton from "@/components/Skeleton";
import StatusBadge from "@/components/StatusBadge";

const PAGE_SIZE = 20;

export default function AdminBusinessesPage() {
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<{ total: number; items: AdminBusiness[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [newName, setNewName] = useState("");
  const [createError, setCreateError] = useState("");

  const load = useCallback(() => {
    adminListBusinesses({ q, limit: PAGE_SIZE, offset })
      .then((result) => { setPage(result); setError(null); })
      .catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : "Unable to load businesses."));
  }, [q, offset]);

  useEffect(() => { load(); }, [load]);

  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmSuspendId, setConfirmSuspendId] = useState<string | null>(null);
  const [rowError, setRowError] = useState<{ id: string; message: string } | null>(null);

  async function changeBusiness(id: string, action: () => Promise<AdminBusiness>, failure: string) {
    if (busyId) return;
    setBusyId(id);
    setRowError(null);
    try {
      const updated = await action();
      setPage((current) => current && { ...current, items: current.items.map((item) => (item.business_id === id ? updated : item)) });
      setConfirmSuspendId(null);
    } catch (reason) {
      setRowError({ id, message: reason instanceof ApiError ? reason.message : failure });
    } finally {
      setBusyId(null);
    }
  }

  const { run: submitCreate, loading: creating } = useAsyncAction(async () => {
    setCreateError("");
    try {
      await adminCreateBusiness(newName.trim());
      setNewName("");
      setOffset(0);
      load();
    } catch (reason) {
      setCreateError(reason instanceof ApiError ? reason.message : "Unable to create the business.");
    }
  });

  return (
    <div className="space-y-6 pb-12">
      <header>
        <h1 className="text-2xl font-extrabold tracking-tight text-[#1F2A44] sm:text-3xl">Businesses</h1>
        <p className="mt-1 text-sm text-[#4B5468]">Search, create, suspend/reactivate, and set the plan.</p>
      </header>

      <section className="admin-card bg-[#FAF6EF]">
        <h2 className="text-sm font-bold text-[#1F2A44]">Create a business</h2>
        <form onSubmit={(e) => { e.preventDefault(); void submitCreate(); }} className="mt-3 flex flex-wrap gap-3">
          <input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Business name"
            aria-label="Business name"
            disabled={creating}
            className="admin-input min-h-11 flex-1"
          />
          <Button type="submit" loading={creating} disabled={!newName.trim()}>
            Create
          </Button>
        </form>
        {createError && <p className="mt-2 text-sm text-rose-700" role="alert">{createError}</p>}
      </section>

      <section className="admin-card">
        <div className="flex flex-wrap items-center gap-3">
          <input
            value={q}
            onChange={(e) => { setQ(e.target.value); setOffset(0); }}
            placeholder="Search by business name…"
            aria-label="Search businesses"
            className="admin-input min-h-11 flex-1"
          />
        </div>

        {error && <p className="mt-4 text-sm text-rose-700" role="alert">{error}</p>}
        {!page && !error && (
          <div className="mt-4 space-y-2" role="status" aria-label="Loading businesses">
            {[...Array(5)].map((_, i) => <Skeleton key={i} className="h-9 w-full" />)}
          </div>
        )}

        {page && (
          <>
            <div className="mt-4 overflow-x-auto rounded-xl border border-[#E8DCC8]">
              <table className="admin-table min-w-[820px]">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Status</th>
                    <th>Plan</th>
                    <th>Created</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFE6D4]">
                  {page.items.map((business) => {
                    const busy = busyId === business.business_id;
                    const suspended = business.status === "suspended";
                    const nextPlan = business.plan === "pro" ? "free" : "pro";
                    return (
                    <tr key={business.business_id} className="align-top">
                      <td>
                        <Link href={`/admin/businesses/${business.business_id}`} className="font-bold text-[#1F2A44] underline decoration-[#C6A75E] underline-offset-2 hover:text-[#72571F]">
                          {business.business_name}
                        </Link>
                      </td>
                      <td><StatusBadge value={business.status} /></td>
                      <td><StatusBadge value={business.plan} /></td>
                      <td className="whitespace-nowrap text-xs text-[#4B5468]">{new Date(business.created_at).toLocaleDateString()}</td>
                      <td>
                        <div className="flex flex-wrap items-center gap-2">
                          {confirmSuspendId === business.business_id ? (
                            <>
                              <Button variant="dangerSolid" className="min-h-9 px-3 py-1.5" loading={busy} onClick={() => void changeBusiness(business.business_id, () => adminUpdateBusiness(business.business_id, { status: "suspended" }), "Unable to suspend the business.")}>
                                Confirm suspend
                              </Button>
                              <Button variant="secondary" className="min-h-9 px-3 py-1.5" disabled={busy} onClick={() => setConfirmSuspendId(null)}>Cancel</Button>
                            </>
                          ) : (
                            <Button
                              variant={suspended ? "secondary" : "dangerOutline"}
                              className="min-h-9 px-3 py-1.5"
                              loading={busy}
                              onClick={() => suspended
                                ? void changeBusiness(business.business_id, () => adminUpdateBusiness(business.business_id, { status: "active" }), "Unable to reactivate the business.")
                                : setConfirmSuspendId(business.business_id)}
                            >
                              {suspended ? "Reactivate" : "Suspend"}
                            </Button>
                          )}
                          <Button
                            variant="secondary"
                            className="min-h-9 px-3 py-1.5"
                            loading={busy}
                            aria-label={`Set ${business.business_name} to the ${nextPlan} plan`}
                            onClick={() => void changeBusiness(business.business_id, () => adminUpdatePlan(business.business_id, nextPlan), "Unable to change the plan.")}
                          >
                            Set {nextPlan === "pro" ? "Pro" : "Free"}
                          </Button>
                          <Link href={`/admin/users?business_id=${business.business_id}`} className="text-xs font-bold text-[#72571F] underline underline-offset-2">Users</Link>
                        </div>
                        {rowError?.id === business.business_id && <p className="mt-1 text-xs text-rose-700" role="alert">{rowError.message}</p>}
                      </td>
                    </tr>
                    );
                  })}
                  {page.items.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-sm text-[#5B6475]">
                        {q.trim()
                          ? <>No businesses match “{q.trim()}”. <button type="button" className="font-bold text-[#72571F] underline underline-offset-2" onClick={() => { setQ(""); setOffset(0); }}>Clear search</button></>
                          : offset > 0
                            ? <>No more businesses on this page. <button type="button" className="font-bold text-[#72571F] underline underline-offset-2" onClick={() => setOffset(0)}>Back to first page</button></>
                            : "No businesses yet. Create the first one above."}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between text-sm text-[#4B5468]">
              <span className="font-medium">{page.total} total</span>
              <div className="flex gap-2">
                <Button variant="secondary" className="min-h-9 px-4 py-1.5" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>
                  Previous
                </Button>
                <Button variant="secondary" className="min-h-9 px-4 py-1.5" disabled={offset + PAGE_SIZE >= page.total} onClick={() => setOffset(offset + PAGE_SIZE)}>
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
