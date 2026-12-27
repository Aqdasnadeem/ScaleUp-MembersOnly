// Types the Ask page renders, plus the adapter from the FastAPI POST /agent/ask response.
// The backend response shape is NOT changed; everything is mapped here.

export interface AgentStep {
  tool: string;
  input: Record<string, unknown>;
  evidence_id: string;
}

export interface AgentEvidence {
  id: string;
  label: string;
  source: string;
  data: Record<string, unknown>;
}

export interface AgentSession {
  id: string;
  question: string;
  answer: string;
  steps: AgentStep[];
  evidence: AgentEvidence[];
  created_at: string;
}

export type AgentStatus = "completed" | "max_steps" | "failed";

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

// Used for both POST /agent/ask (steps) and GET /agent/history (tool_calls): the backend saves the same objects.
function mapSteps(raw: unknown[]): AgentStep[] {
  return raw.map((step: unknown, index: number) => {
    if (!record(step) || typeof step.tool !== "string") throw new Error("The assistant returned invalid agent steps.");
    const n = typeof step.step === "number" ? step.step : index + 1;
    const ids = Array.isArray(step.evidence_ids) ? step.evidence_ids.filter((id: unknown): id is string => typeof id === "string") : [];
    return { tool: step.tool, input: record(step.input) ? step.input : {}, evidence_id: ids.length ? ids.join(", ") : `step-${n}` };
  });
}

function mapEvidence(raw: unknown[]): AgentEvidence[] {
  return raw.map((item: unknown) => {
    if (!record(item) || typeof item.id !== "string" || typeof item.source !== "string") {
      throw new Error("The assistant returned invalid evidence.");
    }
    return {
      id: item.id,
      label: typeof item.text === "string" ? item.text : item.id,
      source: item.source,
      data: item,
    };
  });
}

/**
 * Backend  ->  UI
 *   answer                    -> answer
 *   steps[].tool              -> steps[].tool
 *   steps[].input             -> steps[].input
 *   steps[].evidence_ids[]    -> steps[].evidence_id  joined with ", " ("step-<n>" if the step has none)
 *   steps[].result            -> not shown (UI has no field for it)
 *   evidence[].id             -> evidence[].id
 *   evidence[].text ?? id     -> evidence[].label
 *   evidence[].source         -> evidence[].source
 *   evidence[] (whole object) -> evidence[].data
 *   status "failed"           -> throws, so the page shows its polite error message
 *   status "max_steps"        -> kept; the backend's answer text already says it stopped early
 *   (no backend field)        -> id and created_at are made on the client
 */
export function adaptAskResponse(question: string, body: unknown): AgentSession {
  if (!record(body) || typeof body.answer !== "string" || !Array.isArray(body.steps)
    || !Array.isArray(body.evidence) || typeof body.status !== "string") {
    throw new Error("The assistant returned an invalid response.");
  }
  if (body.status === "failed") throw new Error("The assistant could not answer this question.");

  return {
    id: `ask-${Date.now()}`,
    question,
    answer: body.answer,
    steps: mapSteps(body.steps),
    evidence: mapEvidence(body.evidence),
    created_at: new Date().toISOString(),
  };
}

/**
 * GET /agent/history  ->  UI
 *   items[].run_id      -> id
 *   items[].tool_calls  -> steps (same mapper as /agent/ask)
 *   items[].evidence    -> evidence (same mapper as /agent/ask)
 *   question, answer, created_at unchanged
 * POST /agent/history accepts any JSON from a client, so one malformed run is left out instead of breaking the list.
 */
export function adaptHistoryResponse(body: unknown): AgentSession[] {
  if (!record(body) || !Array.isArray(body.items)) throw new Error("The assistant returned invalid history.");
  const sessions: AgentSession[] = [];
  for (const item of body.items) {
    if (!record(item) || typeof item.run_id !== "string" || typeof item.question !== "string"
      || typeof item.answer !== "string" || typeof item.created_at !== "string"
      || !Array.isArray(item.tool_calls) || !Array.isArray(item.evidence)) continue;
    try {
      sessions.push({
        id: item.run_id,
        question: item.question,
        answer: item.answer,
        steps: mapSteps(item.tool_calls),
        evidence: mapEvidence(item.evidence),
        created_at: item.created_at,
      });
    } catch {
      continue;
    }
  }
  if (body.items.length > 0 && sessions.length === 0) throw new Error("The assistant returned invalid history.");
  return sessions;
}
