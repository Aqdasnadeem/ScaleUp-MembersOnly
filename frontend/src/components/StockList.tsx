"use client";

import { useState } from "react";
import Link from "next/link";
import { formatDate } from "@/lib/date";
import { filterInventoryProducts, type InventoryProduct, type StockFilter } from "@/lib/inventory";

const statusStyles = {
  stockout: { label: "Stockout", row: "border-l-rose-400", badge: "border-rose-300 bg-rose-100 text-rose-900" },
  low_stock: { label: "Low stock", row: "border-l-amber-400", badge: "border-amber-300 bg-amber-100 text-amber-950" },
  in_stock: { label: "In stock", row: "border-l-emerald-400", badge: "border-emerald-300 bg-emerald-100 text-emerald-950" },
} as const;

export default function StockList({
  products,
  dateFormat,
  allLabel,
  emptyMessage,
}: {
  products: InventoryProduct[];
  dateFormat?: string;
  allLabel: "All products" | "All alerts";
  emptyMessage: string;
}) {
  const [filter, setFilter] = useState<StockFilter>("all");
  const filtered = filterInventoryProducts(products, filter);
  const filters: Array<{ value: StockFilter; label: string }> = [
    { value: "all", label: allLabel },
    { value: "low_stock", label: "Low stock" },
    { value: "stockout", label: "Stockout" },
  ];

  return (
    <>
      <div className="mt-5 flex flex-wrap gap-2" role="group" aria-label="Filter by stock status">
        {filters.map(({ value, label }) => (
          <button key={value} type="button" aria-pressed={filter === value} onClick={() => setFilter(value)}
            className={`min-h-11 rounded-lg border px-4 py-2 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white ${filter === value ? "border-[#E0C788] bg-[#E0C788] text-[#1B2540]" : "border-[#8290A8] text-white hover:bg-[#293655]"}`}>
            {label}
          </button>
        ))}
      </div>
      {filtered.length === 0 ? (
        <p className="mt-5 text-sm text-[#D8DCE6]">
          {products.length === 0 ? emptyMessage : "No products match this filter."}
        </p>
      ) : (
        <ol className="mt-4 space-y-2">
          {filtered.map((item, index) => {
            const style = statusStyles[item.status];
            return (
              <li key={item.product_id} className={`rounded-lg border border-[#53617A] border-l-4 ${style.row}`}>
                <Link href={`/analytics/inventory/${item.product_id}`}
                  className="flex min-h-11 flex-wrap items-center justify-between gap-3 rounded-lg px-4 py-4 hover:bg-[#293655] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
                  <span className="flex min-w-0 items-start gap-3">
                    <span className="text-sm font-bold text-[#D8DCE6]">{index + 1}.</span>
                    <span className="min-w-0">
                      <span className="block break-words font-bold text-[#F7F3EC]">{item.product_name}</span>
                      <span className="block text-xs text-[#D8DCE6]">{item.product_key} · Recorded {formatDate(item.snapshot_date, dateFormat)}</span>
                    </span>
                  </span>
                  <span className="flex flex-wrap items-center gap-3 text-sm">
                    <span>{item.stock_quantity} units</span>
                    <span className={`rounded-full border px-3 py-1 text-xs font-bold ${style.badge}`}>{style.label}</span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}
