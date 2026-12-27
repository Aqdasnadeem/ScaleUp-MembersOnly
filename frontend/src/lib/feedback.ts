export type Sentiment = "positive" | "neutral" | "negative";

export interface FeedbackTopic {
  topic: string;
  count: number;
}

export interface FeedbackSummary {
  total: number;
  sentiment: Record<Sentiment, number>;
  topics: FeedbackTopic[];
}

export interface FeedbackItem {
  feedback_id: string | number;
  feedback_date: string;
  review_text: string;
  rating: number | null;
  sentiment: Sentiment | null;
}

export interface FeedbackTopicItems {
  topic: string;
  total: number;
  items: FeedbackItem[];
}

const SENTIMENTS: Sentiment[] = ["positive", "neutral", "negative"];

function record(value: unknown, what: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`The server returned an invalid ${what}.`);
  }
  return value as Record<string, unknown>;
}

function count(value: unknown, what: string): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value < 0) {
    throw new Error(`The server returned an invalid ${what}.`);
  }
  return value;
}

function text(value: unknown, what: string): string {
  if (typeof value !== "string") throw new Error(`The server returned an invalid ${what}.`);
  return value;
}

export function parseFeedbackSummary(payload: unknown): FeedbackSummary {
  const body = record(payload, "feedback summary");
  const sentimentBody = record(body.sentiment, "sentiment split");
  const sentiment = {} as Record<Sentiment, number>;
  for (const key of SENTIMENTS) sentiment[key] = count(sentimentBody[key], `${key} count`);
  if (!Array.isArray(body.topics)) throw new Error("The server returned invalid topics.");
  const topics = body.topics.map((entry) => {
    const item = record(entry, "topic");
    return { topic: text(item.topic, "topic name"), count: count(item.count, "topic count") };
  });
  return { total: count(body.total, "feedback total"), sentiment, topics };
}

export function parseFeedbackTopicItems(payload: unknown): FeedbackTopicItems {
  const body = record(payload, "topic feedback response");
  if (!Array.isArray(body.items)) throw new Error("The server returned invalid feedback rows.");
  const items = body.items.map((entry) => {
    const item = record(entry, "feedback row");
    const id = item.feedback_id;
    if (typeof id !== "string" && typeof id !== "number") {
      throw new Error("The server returned an invalid feedback id.");
    }
    const rating = item.rating;
    if (rating !== null && rating !== undefined && typeof rating !== "number") {
      throw new Error("The server returned an invalid rating.");
    }
    const sentiment = item.sentiment;
    if (
      sentiment !== null
      && sentiment !== undefined
      && !SENTIMENTS.includes(sentiment as Sentiment)
    ) {
      throw new Error("The server returned an invalid sentiment.");
    }
    return {
      feedback_id: id,
      feedback_date: text(item.feedback_date, "feedback date"),
      review_text: text(item.review_text, "review text"),
      rating: (rating as number | null | undefined) ?? null,
      sentiment: (sentiment as Sentiment | null | undefined) ?? null,
    };
  });
  return { topic: text(body.topic, "topic name"), total: count(body.total, "topic total"), items };
}
