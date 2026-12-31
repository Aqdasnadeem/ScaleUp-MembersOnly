export type AnomalyType = "sales" | "expenses" | "inventory";

export interface Anomaly {
  id: string;
  type: AnomalyType;
  date: string;
  metric: string;
  value: number;
  baseline: number | null;
  change_percent: number | null;
  unit: "currency" | "units";
  explanation: string;
  evidence: Array<{ date: string; value: number }>;
}

export interface AnomaliesResponse {
  start_date: string;
  end_date: string;
  anomalies: Anomaly[];
}

export interface DetectionResult {
  status: "completed";
  sales: number;
  inventory: number;
  expense: number;
  total: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isDate(value: unknown): value is string {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    Number.isFinite(Date.parse(`${value}T00:00:00Z`)) &&
    new Date(`${value}T00:00:00Z`).toISOString().slice(0, 10) === value;
}

function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function parseDetectionResult(value: unknown): DetectionResult {
  if (!isRecord(value) || value.status !== "completed"
    || ![value.sales, value.inventory, value.expense, value.total].every(
      (count) => typeof count === "number" && Number.isSafeInteger(count) && count >= 0,
    )
    || typeof value.sales !== "number" || typeof value.inventory !== "number"
    || typeof value.expense !== "number" || typeof value.total !== "number") {
    throw new Error("The server returned an invalid detection response.");
  }
  return { status: "completed", sales: value.sales, inventory: value.inventory, expense: value.expense, total: value.total };
}

function evidencePoints(
  type: AnomalyType,
  date: string,
  observed: number,
  evidence: Record<string, unknown>,
): Anomaly["evidence"] {
  let points: unknown[] = [];
  if (type === "sales" && Array.isArray(evidence.series)) {
    points = [
      ...evidence.series.map((point: unknown) => isRecord(point) ? { date: point.date, value: point.revenue } : point),
      { date, value: observed },
    ];
  } else if (type === "inventory") {
    points = [
      { date: evidence.previous_date, value: evidence.previous_quantity },
      { date: evidence.current_date, value: evidence.current_quantity },
    ];
  }
  return points.map((point) => {
    if (!isRecord(point) || !isDate(point.date) || !isNumber(point.value)) {
      throw new Error("The server returned invalid anomaly evidence.");
    }
    return { date: point.date, value: point.value };
  });
}

/** Maps the saved results from GET /anomalies to what the page displays. */
export function parseAnomalies(value: unknown, productNames = new Map<string, string>()): Anomaly[] {
  if (!isRecord(value) || !Array.isArray(value.anomalies)) {
    throw new Error("The server returned an invalid anomalies response.");
  }
  return value.anomalies.map((item: unknown): Anomaly => {
    if (!isRecord(item) || !isNumber(item.anomaly_id) || !isDate(item.metric_date) || !isRecord(item.evidence)
      || (item.type !== "sales" && item.type !== "expense" && item.type !== "inventory")
      || !isNumber(item.observed_value)
      || !(item.expected_value === null || isNumber(item.expected_value))
      || !(item.size_pct === null || isNumber(item.size_pct))) {
      throw new Error("The server returned an invalid anomalies response.");
    }
    const type = item.type === "expense" ? "expenses" : item.type;
    let metric = "Daily revenue";
    let explanation = `Revenue was unusually ${item.observed_value > (item.expected_value ?? 0) ? "high" : "low"} compared with the previous 28 days.`;
    if (type === "inventory") {
      const name = productNames.get(String(item.evidence.product_id));
      metric = name ? `Stock: ${name}` : "Product stock";
      explanation = "Stock dropped sharply since the previous snapshot.";
    } else if (type === "expenses") {
      metric = typeof item.evidence.category === "string" ? `Expense: ${item.evidence.category}` : "Expense category";
      explanation = "Spending in this category was higher than usual for the month.";
    }
    return {
      id: String(item.anomaly_id), type, date: item.metric_date, metric, explanation,
      value: item.observed_value, baseline: item.expected_value, change_percent: item.size_pct,
      unit: type === "inventory" ? "units" : "currency",
      evidence: evidencePoints(type, item.metric_date, item.observed_value, item.evidence),
    };
  });
}
