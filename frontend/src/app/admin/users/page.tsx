"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { ApiError, adminCreateUser, adminDeleteUser, adminListUsers, adminUpdateUser, type AdminUser } from "@/lib/api";
import { useAdminBusinesses } from "@/hooks/useAdminBusinessNames";
import { useAsyncAction } from "@/hooks/useAsyncAction";
import Button from "@/components/Button";
import Skeleton from "@/components/Skeleton";
import StatusBadge from "@/components/StatusBadge";

const PAGE_SIZE = 20;

function AdminUsersContent() {
  const searchParams = useSearchParams();
  const businessIdFilter = searchParams.get("business_id") ?? "";
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<{ total: number; items: AdminUser[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [businessId, setBusinessId] = useState(() => businessIdFilter);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [createError, setCreateError] = useState("");

  const load = useCallback(() => {
    adminListUsers({ businessId: businessIdFilter || undefined, limit: PAGE_SIZE, offset })
      .then((result) => { setPage(result); setError(null); })
      .catch((reason: unknown) => setError(reason instanceof ApiError ? reason.message : "Unable to load users."));
  }, [businessIdFilter, offset]);

  useEffect(() => { load(); }, [load]);

  const { businesses, names, truncated, failed: businessesFailed } = useAdminBusinesses();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmDeactivateId, setConfirmDeactivateId] = useState<string | null>(null);
  const [resetId, setResetId] = useState<string | null>(null);
  const [resetPassword, setResetPassword] = useState("");
  const [rowFeedback, setRowFeedback] = useState<{ id: string; message: string; tone: "ok" | "error" } | null>(null);

  async function changeUser(id: string, action: () => Promise<AdminUser>, failure: string, success?: string) {
    if (busyId) return;
    setBusyId(id);
    setRowFeedback(null);
    try {
      const updated = await action();
      setPage((current) => current && { ...current, items: current.items.map((item) => (item.user_id === id ? updated : item)) });
      setConfirmDeactivateId(null);
      if (success) setRowFeedback({ id, message: success, tone: "ok" });
      return true;
    } catch (reason) {
      setRowFeedback({ id, message: reason instanceof ApiError ? reason.message : failure, tone: "error" });
      return false;
    } finally {
      setBusyId(null);
    }
  }

  const { run: submitCreate, loading: creating } = useAsyncAction(async () => {
    if (!businessId.trim() || !email.trim() || password.length < 8) return;
    setCreateError("");
    try {
      await adminCreateUser({ business_id: businessId.trim(), email: email.trim(), password });
      setEmail("");
      setPassword("");
      setOffset(0);
      load();
    } catch (reason) {
      setCreateError(reason instanceof ApiError ? reason.message : "Unable to create the user.");
    }
  });

  return (
    <div className="space-y-6 pb-12">
      <header>
        <h1 className="text-2xl font-extrabold tracking-tight text-[#1F2A44] sm:text-3xl">Users</h1>
        <p className="mt-1 text-sm text-[#4B5468]">Create a business user, deactivate one, or reset a password.</p>
      </header>

      <section className="admin-card bg-[#FAF6EF]">
        <h2 className="text-sm font-bold text-[#1F2A44]">Create a business user</h2>
        <form onSubmit={(e) => { e.preventDefault(); void submitCreate(); }} className="mt-3 grid gap-3 sm:grid-cols-3">
          {businesses.length > 0 ? (
            <select
              value={businessId}
              onChange={(e) => setBusinessId(e.target.value)}
              disabled={creating}
              aria-label="Business"
              className="admin-input min-h-11 sm:col-span-3"
            >
              <option value="">Select a business…</option>
              {businesses.map((business) => (
                <option key={business.business_id} value={business.business_id}>
                  {business.business_name}{business.status === "suspended" ? " (suspended)" : ""}
                </option>
              ))}
              {businessId && !names.has(businessId) && <option value={businessId}>{businessId}</option>}
            </select>
          ) : (
            <input
              value={businessId}
              onChange={(e) => setBusinessId(e.target.value)}
              placeholder="Business ID (from the Businesses page)"
              aria-label="Business ID"
              disabled={creating}
              className="admin-input min-h-11 sm:col-span-3"
            />
          )}
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email"
            aria-label="Email"
            disabled={creating}
            className="admin-input min-h-11"
          />
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (min 8 chars)"
            aria-label="Password"
            autoComplete="new-password"
            disabled={creating}
            className="admin-input min-h-11"
          />
          <Button type="submit" loading={creating} disabled={!businessId.trim() || !email.trim() || password.length < 8}>
            Create
          </Button>
        </form>
        {createError && <p className="mt-2 text-sm text-rose-700" role="alert">{createError}</p>}
        {truncated && <p className="mt-2 text-xs text-[#5B6475]">Only the first 100 businesses are listed. Open a business from the Businesses page to add users to others.</p>}
        {businessesFailed && <p className="mt-2 text-xs text-[#5B6475]">Could not load the business list, so the ID field is shown instead.</p>}
        <Link href="/admin/businesses" className="mt-2 inline-block text-xs font-bold text-[#72571F] underline underline-offset-2">
          Browse businesses
        </Link>
      </section>

      <section className="admin-card">
        {businessIdFilter && (
          <p className="mb-3 text-sm text-[#4B5468]">
            Filtered to business <span className="font-bold text-[#1F2A44]">{names.get(businessIdFilter) ?? businessIdFilter}</span>.{" "}
            <Link href="/admin/users" className="font-bold text-[#72571F] underline underline-offset-2">Clear filter</Link>
          </p>
        )}
        {error && <p className="text-sm text-rose-700" role="alert">{error}</p>}
        {!page && !error && (
          <div className="space-y-2" role="status" aria-label="Loading users">
            {[...Array(5)].map((_, i) => <Skeleton key={i} className="h-9 w-full" />)}
          </div>
        )}

        {page && (
          <>
            <div className="overflow-x-auto rounded-xl border border-[#E8DCC8]">
              <table className="admin-table min-w-[720px]">
                <thead>
                  <tr>
                    <th>Email</th>
                    <th>Business</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Created</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFE6D4]">
                  {page.items.map((user) => {
                    const busy = busyId === user.user_id;
                    const manageable = user.role === "business_user";
                    return (
                    <tr key={user.user_id} className="align-top">
                      <td className="min-w-[10rem] break-words">
                        <Link href={`/admin/users/${user.user_id}`} className="font-bold text-[#1F2A44] underline decoration-[#C6A75E] underline-offset-2 hover:text-[#72571F]">
                          {user.email}
                        </Link>
                      </td>
                      <td>
                        {user.business_id ? (
                          <Link href={`/admin/businesses/${user.business_id}`} className="underline decoration-[#C6A75E] underline-offset-2 hover:text-[#72571F]">
                            {names.get(user.business_id) ?? `${user.business_id.slice(0, 8)}…`}
                          </Link>
                        ) : <span className="text-[#4B5468]">Platform</span>}
                      </td>
                      <td><StatusBadge value={user.role} /></td>
                      <td><StatusBadge value={user.is_active ? "active" : "deactivated"} /></td>
                      <td className="whitespace-nowrap text-xs text-[#4B5468]">{new Date(user.created_at).toLocaleDateString()}</td>
                      <td>
                        {manageable ? (
                          <div className="space-y-2">
                            <div className="flex flex-wrap items-center gap-2">
                              {confirmDeactivateId === user.user_id ? (
                                <>
                                  <Button variant="dangerSolid" className="min-h-9 px-3 py-1.5" loading={busy} onClick={() => void changeUser(user.user_id, () => adminDeleteUser(user.user_id), "Unable to deactivate this user.", "User deactivated.")}>
                                    Confirm deactivate
                                  </Button>
                                  <Button variant="secondary" className="min-h-9 px-3 py-1.5" disabled={busy} onClick={() => setConfirmDeactivateId(null)}>Cancel</Button>
                                </>
                              ) : (
                                <Button
                                  variant={user.is_active ? "dangerOutline" : "secondary"}
                                  className="min-h-9 px-3 py-1.5"
                                  loading={busy}
                                  onClick={() => user.is_active
                                    ? setConfirmDeactivateId(user.user_id)
                                    : void changeUser(user.user_id, () => adminUpdateUser(user.user_id, { is_active: true }), "Unable to reactivate this user.", "User reactivated.")}
                                >
                                  {user.is_active ? "Deactivate" : "Reactivate"}
                                </Button>
                              )}
                              <Button variant="secondary" className="min-h-9 px-3 py-1.5" disabled={busy} onClick={() => { setResetId(resetId === user.user_id ? null : user.user_id); setResetPassword(""); setRowFeedback(null); }}>
                                Reset password
                              </Button>
                            </div>
                            {resetId === user.user_id && (
                              <form
                                className="flex flex-wrap items-center gap-2"
                                onSubmit={(e) => {
                                  e.preventDefault();
                                  void changeUser(user.user_id, () => adminUpdateUser(user.user_id, { password: resetPassword }), "Unable to reset the password.", "Password reset.")
                                    .then((ok) => { if (ok) { setResetId(null); setResetPassword(""); } });
                                }}
                              >
                                <input
                                  type="password"
                                  value={resetPassword}
                                  onChange={(e) => setResetPassword(e.target.value)}
                                  placeholder="New password (min 8 chars)"
                                  aria-label={`New password for ${user.email}`}
                                  autoComplete="new-password"
                                  disabled={busy}
                                  className="admin-input min-h-9"
                                />
                                <Button type="submit" className="min-h-9 px-3 py-1.5" loading={busy} disabled={resetPassword.length < 8}>Save</Button>
                              </form>
                            )}
                          </div>
                        ) : (
                          <Link href={`/admin/users/${user.user_id}`} className="text-xs font-bold text-[#72571F] underline underline-offset-2">Manage</Link>
                        )}
                        {rowFeedback?.id === user.user_id && (
                          <p className={`mt-1 text-xs ${rowFeedback.tone === "ok" ? "text-emerald-700" : "text-rose-700"}`} role={rowFeedback.tone === "ok" ? "status" : "alert"}>{rowFeedback.message}</p>
                        )}
                      </td>
                    </tr>
                    );
                  })}
                  {page.items.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-sm text-[#5B6475]">
                        {businessIdFilter
                          ? <>This business has no users yet. <Link href="/admin/users" className="font-bold text-[#72571F] underline underline-offset-2">Show all users</Link></>
                          : offset > 0 ? <>No more users on this page. <button type="button" className="font-bold text-[#72571F] underline underline-offset-2" onClick={() => setOffset(0)}>Back to first page</button></> : "No users found."}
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

export default function AdminUsersPage() {
  return (
    <Suspense fallback={<p className="text-sm text-[#5B6475]" role="status">Loading…</p>}>
      <AdminUsersContent />
    </Suspense>
  );
}
