import assert from "node:assert/strict";
import test from "node:test";
import { adaptAskResponse, adaptHistoryResponse } from "../agent";

const step = { step: 1, tool: "search_relevant_feedback", input: { query: "delivery" }, result: "{}", duration_ms: 3,
  evidence_ids: ["feedback:1", "feedback:2"] };
const evidence = { id: "feedback:1", source: "feedback", text: "rating 2: Delivery took too long." };
const run = { run_id: "r-1", question: "Delivery?", tool_calls: [step], evidence: [evidence], answer: "Yes.",
  created_at: "2026-12-14T10:00:00+00:00" };

test("a saved run is mapped like a fresh answer", () => {
  const [saved] = adaptHistoryResponse({ items: [run], limit: 20, offset: 0 });
  const fresh = adaptAskResponse("Delivery?", { answer: "Yes.", steps: [step], evidence: [evidence], status: "completed" });
  assert.equal(saved.id, "r-1");
  assert.equal(saved.created_at, run.created_at);
  assert.equal(saved.question, "Delivery?");
  assert.equal(saved.answer, "Yes.");
  assert.deepEqual(saved.steps, fresh.steps);
  assert.deepEqual(saved.evidence, fresh.evidence);
  assert.equal(saved.steps[0].evidence_id, "feedback:1, feedback:2");
  assert.equal(saved.evidence[0].label, evidence.text);
});

test("an empty history is an empty list", () => {
  assert.deepEqual(adaptHistoryResponse({ items: [], limit: 20, offset: 0 }), []);
});

test("one malformed run does not hide the others", () => {
  const junk = { ...run, run_id: "r-2", tool_calls: [{ note: "no tool name" }] };
  assert.deepEqual(adaptHistoryResponse({ items: [junk, run] }).map((item) => item.id), ["r-1"]);
});

test("a response with nothing readable is an error", () => {
  assert.throws(() => adaptHistoryResponse({ items: [{ run_id: 1 }] }));
  assert.throws(() => adaptHistoryResponse({ nope: true }));
});
