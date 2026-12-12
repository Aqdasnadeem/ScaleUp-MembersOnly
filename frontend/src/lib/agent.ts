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

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function parseAgentSession(value: unknown): AgentSession {
  if (!record(value) || typeof value.id !== "string" || typeof value.question !== "string"
    || typeof value.answer !== "string" || typeof value.created_at !== "string"
    || !Array.isArray(value.steps) || !Array.isArray(value.evidence)) {
    throw new Error("The assistant returned an invalid response.");
  }
  const steps = value.steps.map((step: unknown) => {
    if (!record(step) || typeof step.tool !== "string" || !record(step.input)
      || typeof step.evidence_id !== "string") {
      throw new Error("The assistant returned invalid agent steps.");
    }
    return { tool: step.tool, input: step.input, evidence_id: step.evidence_id };
  });
  const evidence = value.evidence.map((item: unknown) => {
    if (!record(item) || typeof item.id !== "string" || typeof item.label !== "string"
      || typeof item.source !== "string" || !record(item.data)) {
      throw new Error("The assistant returned invalid evidence.");
    }
    return { id: item.id, label: item.label, source: item.source, data: item.data };
  });
  return { id: value.id, question: value.question, answer: value.answer, created_at: value.created_at, steps, evidence };
}

export function parseAgentHistory(value: unknown): AgentSession[] {
  if (!record(value) || !Array.isArray(value.items)) {
    throw new Error("The assistant returned invalid history.");
  }
  return value.items.map(parseAgentSession);
}
