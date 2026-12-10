import assert from "node:assert/strict";
import test from "node:test";
import { parseFeedbackSummary, parseFeedbackTopicItems } from "./feedback.ts";

test("feedback summary preserves live zero and sentiment counts", () => {
  assert.deepEqual(
    parseFeedbackSummary({
      total: 0,
      sentiment: { positive: 0, neutral: 0, negative: 0 },
      topics: [],
    }),
    {
      total: 0,
      sentiment: { positive: 0, neutral: 0, negative: 0 },
      topics: [],
    },
  );
  assert.equal(
    parseFeedbackSummary({
      total: 2,
      sentiment: { positive: 1, neutral: 0, negative: 1 },
      topics: [{ topic: "Delivery & shipping", count: 2 }],
    }).topics[0].count,
    2,
  );
});

test("feedback parsers reject inconsistent counts and malformed rows", () => {
  assert.throws(
    () => parseFeedbackSummary({
      total: 2,
      sentiment: { positive: 1, neutral: 0, negative: 0 },
      topics: [],
    }),
    /does not match the feedback total/,
  );
  assert.throws(
    () => parseFeedbackTopicItems({
      topic: "Delivery & shipping",
      total: 1,
      items: [{
        feedback_id: 1,
        feedback_date: "2026-10-01",
        review_text: "Arrived late",
        rating: 6,
        sentiment: "negative",
      }],
    }),
    /invalid feedback rating/,
  );
});

test("topic responses preserve the requested rows and total", () => {
  assert.deepEqual(
    parseFeedbackTopicItems({
      topic: "Delivery & shipping",
      total: 2,
      items: [{
        feedback_id: 7,
        feedback_date: "2026-10-01",
        review_text: "Arrived quickly.",
        rating: 5,
        sentiment: "positive",
      }],
    }),
    {
      topic: "Delivery & shipping",
      total: 2,
      items: [{
        feedback_id: 7,
        feedback_date: "2026-10-01",
        review_text: "Arrived quickly.",
        rating: 5,
        sentiment: "positive",
      }],
    },
  );
});
