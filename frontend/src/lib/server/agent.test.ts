import assert from "node:assert/strict";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import AgentAnswer from "../../components/AgentAnswer";
import { agentDateRange, cleanAgentText, describeAgentStep, isInternalIdKey, parseAgentHistory, parseAgentSession } from "../agent";

test("parses a session with steps and supporting evidence", () => {
  const session = {
    id: "session-1",
    question: "How are sales?",
    answer: "See [E1].",
    created_at: "2026-12-01T00:00:00Z",
    steps: [{ tool: "sales", input: { start_date: "2026-01-01" }, evidence_id: "E1" }],
    evidence: [{ id: "E1", label: "Sales", source: "/analytics/sales", data: { total: 25 } }],
  };
  assert.deepEqual(parseAgentSession(session), session);
  assert.deepEqual(parseAgentHistory({ items: [session] }), [session]);
});

test("rejects malformed agent steps, evidence and history", () => {
  const session = { id: "1", question: "Q", answer: "A", created_at: "now", steps: [], evidence: [] };
  assert.throws(() => parseAgentSession({ ...session, steps: [null] }));
  assert.throws(() => parseAgentSession({ ...session, evidence: [{ id: "E1" }] }));
  assert.throws(() => parseAgentHistory({ items: "not-an-array" }));
});

test("assistant presentation removes internal identifiers without removing product codes or markdown", () => {
  const text = "**Pen** (SKU A-123) earned **Rs 500**. [E1]\nProduct ID: 42\nEvidence ID: E1";
  const cleaned = cleanAgentText(text);
  assert.match(cleaned, /\*\*Pen\*\* \(SKU A-123\) earned \*\*Rs 500\*\*/);
  assert.doesNotMatch(cleaned, /E1|Product ID|Evidence ID|42/);
  assert.equal(isInternalIdKey("product_id"), true);
  assert.equal(isInternalIdKey("productId"), true);
  assert.equal(isInternalIdKey("product_key"), false);
  assert.equal(cleanAgentText("Product code E1 earned Rs 500."), "Product code E1 earned Rs 500.");
  assert.doesNotMatch(cleanAgentText("Product ID 42; evidence E1"), /42|E1/);
});

test("agent step descriptions include the supplied date range without inventing one", () => {
  const step = { tool: "sales", input: { start_date: "2026-12-01", end_date: "2026-12-24" }, evidence_id: "E1" };
  assert.equal(agentDateRange(step.input), "2026-12-01 – 2026-12-24");
  assert.equal(describeAgentStep(step), "Looked up sales · 2026-12-01 – 2026-12-24");
  assert.equal(agentDateRange({}), null);
});

test("answer renders markdown and readable evidence tables without internal IDs or raw HTML", () => {
  const session = {
    id: "session-1",
    question: "Which product sold most?",
    answer: "**Pen** earned **Rs 500**. [E1]\n\n| Product ID | Product | Revenue |\n| --- | --- | --- |\n| 42 | Pen | 500 |\n\n<script>alert('unsafe')</script>",
    created_at: "2026-12-01T00:00:00Z",
    steps: [{ tool: "sales", input: { start_date: "2026-12-01", end_date: "2026-12-24" }, evidence_id: "E1" }],
    evidence: [{ id: "E1", label: "Sales", source: "/analytics/sales", data: { products: [{ product_id: 42, product_name: "Pen", revenue: 500 }] } }],
  };
  const html = renderToStaticMarkup(createElement(AgentAnswer, { session }));
  assert.match(html, /<strong>Pen<\/strong>/);
  assert.match(html, /<table/);
  assert.match(html, /2026-12-01 – 2026-12-24/);
  assert.doesNotMatch(html, /Product ID|product_id|>42<|\[E1\]|<script>/);
  assert.doesNotMatch(html, /&quot;product_name&quot;/);
});
