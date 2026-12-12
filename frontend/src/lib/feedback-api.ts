import {
  parseFeedbackSummary,
  parseFeedbackTopicItems,
  type FeedbackSummary,
  type FeedbackTopicItems,
} from "./feedback";

const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const TOKEN_KEY = "scaleup_token";

export class FeedbackApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "FeedbackApiError";
  }
}

function detailMessage(payload: unknown): string | null {
  if (typeof payload !== "object" || payload === null || Array.isArray(payload)) return null;
  const detail = (payload as Record<string, unknown>).detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.flatMap((item) => {
      if (typeof item === "string") return [item];
      if (typeof item === "object" && item !== null && !Array.isArray(item)) {
        const message = (item as Record<string, unknown>).msg;
        if (typeof message === "string" && message.trim()) return [message];
      }
      return [];
    });
    return messages.length ? messages.join(" ") : null;
  }
  return null;
}

function getToken(): string {
  if (typeof window === "undefined") {
    throw new FeedbackApiError("Sign in to view feedback insights.", 401);
  }
  let token: string | null;
  try {
    token = window.localStorage.getItem(TOKEN_KEY);
  } catch {
    throw new FeedbackApiError("Unable to read your saved session in this browser.", 0);
  }
  if (!token) throw new FeedbackApiError("Sign in to view feedback insights.", 401);
  return token;
}

async function request(path: string): Promise<unknown> {
  const response = await fetch(`${API}${path}`, {
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${getToken()}`,
    },
    cache: "no-store",
  });
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new FeedbackApiError("The server returned an invalid feedback response.", response.status);
  }
  if (!response.ok) {
    throw new FeedbackApiError(
      detailMessage(payload) ?? `Feedback request failed (${response.status}).`,
      response.status,
    );
  }
  return payload;
}

export async function getFeedbackSummary(): Promise<FeedbackSummary> {
  return parseFeedbackSummary(await request("/analytics/feedback/summary"));
}

export async function getFeedbackByTopic(
  topic: string,
  options: { limit?: number; offset?: number } = {},
): Promise<FeedbackTopicItems> {
  const limit = options.limit ?? 100;
  const offset = options.offset ?? 0;
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 500) {
    throw new RangeError("Feedback page size must be between 1 and 500.");
  }
  if (!Number.isSafeInteger(offset) || offset < 0) {
    throw new RangeError("Feedback offset must be a non-negative integer.");
  }
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  const payload = await request(
    `/analytics/feedback/topics/${encodeURIComponent(topic)}?${query.toString()}`,
  );
  const result = parseFeedbackTopicItems(payload);
  if (result.topic !== topic) {
    throw new FeedbackApiError("The server returned feedback for a different topic.", 502);
  }
  return result;
}
