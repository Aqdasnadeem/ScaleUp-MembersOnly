"use client";

import { useEffect, useState } from "react";
import { getProductRanking } from "@/lib/api";
import { formatDate } from "@/lib/date";
import {
  filterProducts,
  sortProducts,
  type MarginFilter,
  type ProductRankingResponse,
  type ProductSortKey,
  type SortDirection,
} from "@/lib/product-ranking";

const columns: Array<{ key: ProductSortKey; label: string }> = [
  { key: "product_name", label: "Product" },
  { key: "gross_revenue", label: "Gross revenue" },
  { key: "previous_gross_revenue", label: "Previous revenue" },
  { key: "margin_percent", label: "Margin" },
];

export default function ProductRankingTable({
  startDate,
  endDate,
  currency,
  dateFormat,
}: {
  startDate: string;
  endDate: string;
  currency: string;
  dateFormat: string;
}) {
  const [data, setData] = useState<ProductRankingResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sortKey, setSortKey] = useState<ProductSortKey>("gross_revenue");
  const [direction, setDirection] = useState<SortDirection>("descending");
  const [query, setQuery] = useState("");
  const [margin, setMargin] = useState<MarginFilter>("all");

  useEffect(() => {
    let active = true;
    getProductRanking({ startDate, endDate })
      .then((result) => { if (active) setData(result); })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Unable to load product rankings.");
      });
    return () => { active = false; };
  }, [startDate, endDate]);

  function changeSort(key: ProductSortKey) {
    if (key === sortKey) {
      setDirection((current) => current === "ascending" ? "descending" : "ascending");
    } else {
      setSortKey(key);
      setDirection(key === "product_name" ? "ascending" : "descending");
    }
  }

  const money = (value: number) => new Intl.NumberFormat("en-PK", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(value);
  const filteredProducts = data ? filterProducts(data.products, query, margin) : [];

  return (
    <section className="rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6" aria-labelledby="product-ranking-heading">
      <h2 id="product-ranking-heading" className="text-lg font-bold">Product performance ranking</h2>
      {error ? (
        <p className="mt-5 rounded-xl border border-[#E8A6A6] p-4 text-sm" role="alert">
          Unable to load product rankings: {error}
        </p>
      ) : !data ? (
        <p className="mt-5 text-sm" role="status">Loading product rankings…</p>
      ) : data.products.length === 0 ? (
        <p className="mt-5 text-sm">No product sales in either period.</p>
      ) : (
        <>
        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          <label className="text-sm font-semibold">Search products
            <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Product name or code"
              className="mt-1 block min-h-11 w-full rounded-lg border border-[#8290A8] bg-white px-3 text-[#1B2540]" />
          </label>
          <label className="text-sm font-semibold">Margin
            <select value={margin} onChange={(event) => {
              const value = event.target.value;
              if (value === "all" || value === "available" || value === "unavailable") setMargin(value);
            }}
              className="mt-1 block min-h-11 w-full rounded-lg border border-[#8290A8] bg-white px-3 text-[#1B2540]">
              <option value="all">All</option>
              <option value="available">With margin</option>
              <option value="unavailable">Margin N/A</option>
            </select>
          </label>
        </div>
        {filteredProducts.length === 0 ? (
          <p className="mt-5 text-sm">No products match your filters.</p>
        ) : <div className="mt-5 overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <caption className="sr-only">Product revenue and margin comparison. Select a column heading to sort.</caption>
            <thead>
              <tr className="border-b border-[#8290A8]">
                {columns.map(({ key, label }) => (
                  <th key={key} scope="col" aria-sort={sortKey === key ? direction : "none"} className="pb-3 pr-4">
                    <button
                      type="button"
                      onClick={() => changeSort(key)}
                      title={key === "previous_gross_revenue"
                        ? `Previous period: ${formatDate(data.previous_start_date, dateFormat)}–${formatDate(data.previous_end_date, dateFormat)}`
                        : undefined}
                      className="min-h-11 font-bold text-[#F7F3EC] hover:text-[#E9C985] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#F7F3EC]"
                    >
                      {label} {sortKey === key && <span aria-hidden="true">{direction === "ascending" ? "↑" : "↓"}</span>}
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sortProducts(filteredProducts, sortKey, direction).map((product) => (
                <tr key={product.product_id} className="border-b border-[#53617A]">
                  <th scope="row" className="py-4 pr-4 font-semibold">
                    {product.product_name}
                    <span className="block text-xs font-normal text-[#D8DCE6]">{product.product_key}</span>
                  </th>
                  <td className="py-4 pr-4">{money(product.gross_revenue)}</td>
                  <td className="py-4 pr-4">{money(product.previous_gross_revenue)}</td>
                  <td className="py-4 pr-4">{product.margin_percent === null ? "N/A" : `${product.margin_percent.toFixed(1)}%`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>}
        </>
      )}
    </section>
  );
}
