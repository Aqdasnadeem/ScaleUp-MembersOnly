"use client";

import { useEffect, useState } from "react";
import { getInventoryProducts } from "@/lib/api";
import { useBusiness } from "@/hooks/useBusiness";
import type { InventoryProduct } from "@/lib/inventory";
import StockList from "@/components/StockList";

export default function InventoryProducts() {
  const [products, setProducts] = useState<InventoryProduct[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { business } = useBusiness();

  useEffect(() => {
    let active = true;
    getInventoryProducts()
      .then((result) => { if (active) setProducts(result); })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Unable to load inventory products.");
      });
    return () => { active = false; };
  }, []);

  return (
    <div className="space-y-6 pb-12">
    <header>
      <h1 className="text-2xl font-bold text-[#1B2540] sm:text-3xl">Inventory</h1>
      <p className="mt-1 text-sm text-[#46516A]">See your latest recorded stock levels.</p>
    </header>
    <section className="rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6" aria-labelledby="inventory-products-heading">
      <h2 id="inventory-products-heading" className="text-lg font-bold">Inventory products</h2>
      <p className="mt-1 text-sm text-[#D8DCE6]">Select a product to see its stock history.</p>
      {products && products.length > 0 && <p className="mt-1 text-sm text-[#D8DCE6]">Low-stock limit: {products[0].threshold} units. Zero stock means stockout.</p>}
      {error ? (
        <p className="mt-5 rounded-xl border border-[#E8A6A6] p-4 text-sm" role="alert">Unable to load inventory products: {error}</p>
      ) : !products ? (
        <p className="mt-5 text-sm" role="status">Loading inventory products…</p>
      ) : (
        <StockList products={products} dateFormat={business?.date_format} allLabel="All products" emptyMessage="No stock records yet. Upload inventory to see product history." />
      )}
    </section>
    </div>
  );
}
