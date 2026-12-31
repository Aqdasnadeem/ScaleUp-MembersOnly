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

export function cleanAgentText(value: string): string {
  return value
    .replace(/\[E\d+\](?:\([^)]*\))?/gi, "")
    .replace(/(?:\*\*)?\b(?:product|evidence)[\s_-]*id\b(?:\*\*|`)?(?:\s*[:#=]\s*|\s+)(?:\*\*|`|["'])?\s*[A-Za-z0-9-]+(?:\*\*|`|["'])?/gi, "")
    .replace(/\bevidence\s+E\d+\b/gi, "")
    .replace(/\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi, "")
    .replace(/[ \t]+([.,;:])/g, "$1")
    .replace(/^[ \t]*[-*]?[ \t]*(?:\*\*)?[ \t]*$/gm, "");
}

export function isInternalIdKey(key: string): boolean {
  const normalized = key.replace(/[\s-]+/g, "_");
  return /(^|_)(ids?|uuids?)$/i.test(normalized) || /Ids?$/.test(normalized);
}

export function evidenceLabel(key: string): string {
  const label = key.replace(/_/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2");
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function agentDateRange(input: Record<string, unknown>): string | null {
  const start = input.start_date;
  const end = input.end_date;
  if (typeof start === "string" && typeof end === "string") return `${start} – ${end}`;
  if (typeof input.month === "string") return input.month;
  return null;
}

export function describeAgentStep(step: AgentStep): string {
  const descriptions: Record<string, string> = {
    sales: "Looked up sales",
    inventory: "Checked inventory alerts",
    expenses: "Reviewed expense categories",
    anomalies: "Reviewed anomalies",
    get_top_products: "Looked up top products",
  };
  const description = descriptions[step.tool] ?? `Used ${step.tool.replaceAll("_", " ")}`;
  const range = agentDateRange(step.input);
  return range ? `${description} · ${range}` : description;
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
