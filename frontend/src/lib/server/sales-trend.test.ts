import assert from "node:assert/strict";
import test from "node:test";
import { getSalesAnalytics } from "../api";

// getSalesAnalytics calls the KPI and trend endpoints; fetch is replaced so no server is needed.
async function trendFor(points: Record<string, unknown>[]) {
  const realFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    const body = String(input).includes("/analytics/sales/trend")
      ? { data: points }
      : { range: { from: "2026-10-01", to: "2026-10-02" }, gross_revenue: 30, orders: 2, avg_order_value: 15 };
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  }) as typeof fetch;
  try {
    return (await getSalesAnalytics({ startDate: "2026-10-01", endDate: "2026-10-02", interval: "daily" })).trend;
  } finally {
    globalThis.fetch = realFetch;
  }
}

test("sales trend keeps the order count when the backend sends it", async () => {
  const trend = await trendFor([
    { period: "2026-10-01", revenue: 10, orders: 1 },
    { period: "2026-10-02", revenue: 20, orders: 0 },
  ]);
  assert.deepEqual(trend, [
    { period: "2026-10-01", gross_revenue: 10, orders: 1 },
    { period: "2026-10-02", gross_revenue: 20, orders: 0 },
  ]);
});

test("sales trend has no orders key when the backend does not send a number", async () => {
  const trend = await trendFor([
    { period: "2026-10-01", revenue: 10 },
    { period: "2026-10-02", revenue: 20, orders: null },
  ]);
  for (const point of trend) assert.equal("orders" in point, false);
});
