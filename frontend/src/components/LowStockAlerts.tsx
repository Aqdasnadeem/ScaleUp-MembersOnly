"use client";

import { useEffect, useState } from "react";
import { getInventoryAlerts } from "@/lib/api";
import { useBusiness } from "@/hooks/useBusiness";
import type { InventoryAlertsResponse } from "@/lib/inventory";
import StockList from "@/components/StockList";

export default function LowStockAlerts() {
  const { business } = useBusiness();
  const [data, setData] = useState<InventoryAlertsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getInventoryAlerts()
      .then((result) => { if (active) setData(result); })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Unable to load inventory alerts.");
      });
    return () => { active = false; };
  }, []);

  return (
    <div className="space-y-6 pb-12">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#1B2540] sm:text-3xl">Low stock and stockout alerts</h1>
          <p className="mt-1 text-sm text-[#46516A]">Products needing attention, based on their latest stock records.</p>
        </div>
      </header>
      <section className="rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6" aria-labelledby="stock-alert-heading">
        <h2 id="stock-alert-heading" className="text-lg font-bold">Stock alerts</h2>
        {data && <p className="mt-1 text-sm text-[#D8DCE6]">Low-stock limit: {data.threshold} units. Zero stock means stockout.</p>}
        {error ? (
          <p className="mt-5 rounded-xl border border-[#E8A6A6] p-4 text-sm" role="alert">Unable to load inventory alerts: {error}</p>
        ) : !data ? (
          <p className="mt-5 text-sm" role="status">Loading inventory alerts…</p>
        ) : (
          <StockList products={data.alerts} dateFormat={business?.date_format} allLabel="All alerts"
            emptyMessage={data.has_inventory ? "No stock alerts in the latest records." : "No stock records yet. Upload inventory to see alerts."} />
        )}
      </section>
    </div>
  );
}
