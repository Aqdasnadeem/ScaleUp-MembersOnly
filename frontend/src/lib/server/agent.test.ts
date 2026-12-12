import assert from "node:assert/strict";
import test from "node:test";
import { parseAgentHistory, parseAgentSession } from "../agent";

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
