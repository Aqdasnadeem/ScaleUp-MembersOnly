import assert from "node:assert/strict";
import test from "node:test";
import { parseAnomalies, parseDetectionResult } from "../anomalies";
import { runAnomalyDetection } from "../api";

test("saved anomaly results are mapped for display", () => {
  const response = {
    counts: { sales: 0, inventory: 1, expense: 1 },
    anomalies: [{
      anomaly_id: 1, type: "inventory", metric_date: "2026-03-04", observed_value: 0, expected_value: 10, size_pct: -100,
      evidence: { product_id: 7, previous_date: "2026-03-01", current_date: "2026-03-04", previous_quantity: 10, current_quantity: 0 },
    }, {
      anomaly_id: 2, type: "expense", metric_date: "2026-03-01", observed_value: 500, expected_value: 0, size_pct: null,
      evidence: { category: "rent", month: "2026-03-01" },
    }],
  };
  const [stock, expense] = parseAnomalies(response, new Map([["7", "Pen"]]));
  assert.equal(stock.metric, "Stock: Pen");
  assert.deepEqual(stock.evidence, [{ date: "2026-03-01", value: 10 }, { date: "2026-03-04", value: 0 }]);
  assert.equal(expense.type, "expenses");
  assert.equal(expense.change_percent, null);
  assert.deepEqual(expense.evidence, []);
  assert.deepEqual(parseAnomalies({ counts: {}, anomalies: [] }), []);
});

test("malformed anomaly results are rejected", () => {
  const base = { anomaly_id: 1, type: "sales", metric_date: "2026-03-04", observed_value: 150, expected_value: 100, size_pct: 50, evidence: {} };
  assert.throws(() => parseAnomalies({ anomalies: [{ ...base, observed_value: null }] }), /invalid anomalies/);
  assert.throws(() => parseAnomalies({ anomalies: [{ ...base, evidence: { series: [{ date: "2026-02-30", revenue: 1 }] } }] }), /invalid anomaly evidence/);
});

test("detection response preserves counts and rejects malformed results", () => {
  const result = { status: "completed", sales: 2, inventory: 0, expense: 1, total: 3 };
  assert.deepEqual(parseDetectionResult(result), result);
  assert.throws(() => parseDetectionResult({ ...result, total: -1 }), /invalid detection response/);
  assert.throws(() => parseDetectionResult({ ...result, status: "failed" }), /invalid detection response/);
});

test("detection sends an authenticated POST and surfaces server errors", async (t) => {
  const previousWindow = Object.getOwnPropertyDescriptor(globalThis, "window");
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { localStorage: { getItem: () => "test-token" } },
  });
  t.after(() => {
    if (previousWindow) Object.defineProperty(globalThis, "window", previousWindow);
    else Reflect.deleteProperty(globalThis, "window");
  });

  let calls = 0;
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    calls += 1;
    assert.match(String(input), /\/anomalies\/run$/);
    assert.equal(init?.method, "POST");
    assert.equal(new Headers(init?.headers).get("Authorization"), "Bearer test-token");
    return calls === 1
      ? Response.json({ status: "completed", sales: 2, inventory: 0, expense: 1, total: 3 })
      : Response.json({ detail: "Detection failed" }, { status: 500 });
  });
  assert.equal(calls, 0);
  assert.equal((await runAnomalyDetection()).total, 3);
  await assert.rejects(runAnomalyDetection(), /Detection failed/);
  assert.equal(calls, 2);
});
