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
  sentiment: Sentiment;
}

export interface FeedbackTopicItems {
  topic: string;
  total: number;
  items: FeedbackItem[];
}

const SENTIMENTS: Sentiment[] = ["positive", "neutral", "negative"];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseCount(value: unknown, field: string): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) {
    throw new Error(`The server returned an invalid ${field}.`);
  }
  return value;
}

function parseText(value: unknown, field: string): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(`The server returned an invalid ${field}.`);
  }
  return value;
}

function parseSentiment(value: unknown): Sentiment {
  if (typeof value !== "string" || !SENTIMENTS.includes(value as Sentiment)) {
    throw new Error("The server returned an invalid sentiment.");
  }
  return value as Sentiment;
}

export function parseFeedbackSummary(payload: unknown): FeedbackSummary {
  if (!isRecord(payload) || !isRecord(payload.sentiment) || !Array.isArray(payload.topics)) {
    throw new Error("The server returned an invalid feedback summary.");
  }

  const total = parseCount(payload.total, "feedback total");
  const sentiment = {
    positive: parseCount(payload.sentiment.positive, "positive count"),
    neutral: parseCount(payload.sentiment.neutral, "neutral count"),
    negative: parseCount(payload.sentiment.negative, "negative count"),
  };
  if (sentiment.positive + sentiment.neutral + sentiment.negative !== total) {
    throw new Error("The server returned a sentiment split that does not match the feedback total.");
  }

  const seenTopics = new Set<string>();
  const topics = payload.topics.map((value) => {
    if (!isRecord(value)) throw new Error("The server returned an invalid feedback topic.");
    const topic = parseText(value.topic, "feedback topic");
    const count = parseCount(value.count, "topic count");
    if (count > total || seenTopics.has(topic)) {
      throw new Error("The server returned an inconsistent feedback topic count.");
    }
    seenTopics.add(topic);
    return { topic, count };
  });

  return { total, sentiment, topics };
}

export function parseFeedbackTopicItems(payload: unknown): FeedbackTopicItems {
  if (!isRecord(payload) || !Array.isArray(payload.items)) {
    throw new Error("The server returned an invalid topic feedback response.");
  }
  const topic = parseText(payload.topic, "feedback topic");
  const total = parseCount(payload.total, "topic total");
  const items = payload.items.map((value) => {
    if (!isRecord(value)) throw new Error("The server returned an invalid feedback row.");
    const valueId = value.feedback_id;
    let feedbackId: string | number;
    if (typeof valueId === "string" && valueId.trim() !== "") {
      feedbackId = valueId;
    } else if (typeof valueId === "number" && Number.isSafeInteger(valueId) && valueId > 0) {
      feedbackId = valueId;
    } else {
      throw new Error("The server returned an invalid feedback id.");
    }
    const valueRating = value.rating;
    let rating: number | null;
    if (valueRating === null) {
      rating = null;
    } else if (
      typeof valueRating === "number" &&
      Number.isInteger(valueRating) &&
      valueRating >= 1 &&
      valueRating <= 5
    ) {
      rating = valueRating;
    } else {
      throw new Error("The server returned an invalid feedback rating.");
    }
    return {
      feedback_id: feedbackId,
      feedback_date: parseText(value.feedback_date, "feedback date"),
      review_text: parseText(value.review_text, "feedback text"),
      rating,
      sentiment: parseSentiment(value.sentiment),
    };
  });
  if (items.length > total) {
    throw new Error("The server returned more feedback rows than the topic total.");
  }
  return { topic, total, items };
}
