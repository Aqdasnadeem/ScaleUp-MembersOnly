"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  FeedbackApiError,
  getFeedbackByTopic,
  getFeedbackSummary,
} from "@/lib/feedback-api";
import type {
  FeedbackSummary,
  FeedbackTopicItems,
  Sentiment,
} from "@/lib/feedback";

const SENTIMENT_STYLE: Record<Sentiment, { label: string; bar: string }> = {
  positive: { label: "Positive", bar: "bg-[#2F7D5B]" },
  neutral: { label: "Neutral", bar: "bg-[#C9A45C]" },
  negative: { label: "Negative", bar: "bg-[#B5483F]" },
};
const SENTIMENT_ORDER: Sentiment[] = ["positive", "neutral", "negative"];
const FEEDBACK_PAGE_SIZE = 100;
const cardClass = "rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6";

function errorMessage(reason: unknown, fallback: string): string {
  return reason instanceof FeedbackApiError || reason instanceof Error
    ? reason.message
    : fallback;
}

function percent(part: number, total: number): string {
  return total === 0 ? "0%" : `${Math.round((part / total) * 100)}%`;
}

function formatFeedbackDate(value: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  return match ? `${match[3]}/${match[2]}/${match[1]}` : value;
}

export default function FeedbackInsights() {
  const [summary, setSummary] = useState<FeedbackSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [selected, setSelected] = useState<string | null>(null);
  const [rows, setRows] = useState<FeedbackTopicItems | null>(null);
  const [rowsLoading, setRowsLoading] = useState(false);
  const [rowsError, setRowsError] = useState<string | null>(null);
  const [rowsReloadKey, setRowsReloadKey] = useState(0);
  const rowsRequestId = useRef(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    getFeedbackSummary()
      .then((response) => {
        if (active) setSummary(response);
      })
      .catch((reason: unknown) => {
        if (active) setError(errorMessage(reason, "Unable to load feedback insights."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  useEffect(() => {
    if (!selected) return;
    const requestId = ++rowsRequestId.current;
    let active = true;
    getFeedbackByTopic(selected, { limit: FEEDBACK_PAGE_SIZE })
      .then((response) => {
        if (active) setRows(response);
      })
      .catch((reason: unknown) => {
        if (active) setRowsError(errorMessage(reason, "Unable to load feedback for this topic."));
      })
      .finally(() => {
        if (active && requestId === rowsRequestId.current) setRowsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selected, rowsReloadKey]);

  function selectTopic(topic: string) {
    if (topic === selected) return;
    rowsRequestId.current += 1;
    setRows(null);
    setRowsError(null);
    setRowsLoading(true);
    setSelected(topic);
  }

  function retrySummary() {
    setError(null);
    setLoading(true);
    setSummary(null);
    setReloadKey((key) => key + 1);
  }

  function retryTopic() {
    rowsRequestId.current += 1;
    setRows(null);
    setRowsError(null);
    setRowsLoading(true);
    setRowsReloadKey((key) => key + 1);
  }

  function loadMoreRows() {
    if (!selected || !rows || rowsLoading || rows.items.length >= rows.total) return;
    const requestId = ++rowsRequestId.current;
    const topic = selected;
    setRowsLoading(true);
    setRowsError(null);
    getFeedbackByTopic(topic, {
      limit: FEEDBACK_PAGE_SIZE,
      offset: rows.items.length,
    })
      .then((response) => {
        if (requestId !== rowsRequestId.current) return;
        setRows((current) => current && current.topic === response.topic
          ? { ...response, items: [...current.items, ...response.items] }
          : current);
      })
      .catch((reason: unknown) => {
        if (requestId === rowsRequestId.current) {
          setRowsError(errorMessage(reason, "Unable to load more feedback for this topic."));
        }
      })
      .finally(() => {
        if (requestId === rowsRequestId.current) setRowsLoading(false);
      });
  }

  const total = summary?.total ?? 0;

  return (
    <div className="space-y-6 pb-12">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#1B2540] sm:text-3xl">Feedback insights</h1>
          <p className="mt-1 text-sm text-[#46516A]">Explore customer sentiment and the topics behind their feedback.</p>
        </div>
        <Link href="/upload" className="inline-flex min-h-11 items-center rounded-xl bg-[#1B2540] px-5 py-3 text-sm font-bold text-[#F7F3EC] hover:bg-[#293655] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]">
          Upload feedback
        </Link>
      </header>

      {error ? (
        <div role="alert" className="rounded-xl border border-[#B5483F] bg-[#FBEDEB] p-4 text-sm text-[#5C1F1A]">
          <p className="font-semibold">Feedback insights could not be loaded.</p>
          <p className="mt-1">{error}</p>
          <button type="button" onClick={retrySummary} className="mt-3 min-h-11 rounded-lg bg-[#1B2540] px-4 text-sm font-bold text-[#F7F3EC] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]">
            Try again
          </button>
        </div>
      ) : loading || !summary ? (
        <p role="status" className="rounded-xl border border-[#D8DCE6] bg-white p-6 text-sm text-[#46516A]">
          Loading feedback insights...
        </p>
      ) : total === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#8290A8] bg-white p-8 text-center">
          <h2 className="text-lg font-bold text-[#1B2540]">No feedback yet</h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-[#46516A]">
            Upload a customer feedback CSV to see how customers feel and what they talk about.
          </p>
          <Link href="/upload" className="mt-4 inline-flex min-h-11 items-center rounded-xl bg-[#1B2540] px-5 py-3 text-sm font-bold text-[#F7F3EC] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]">
            Upload feedback
          </Link>
        </div>
      ) : (
        <>
          <section aria-labelledby="sentiment-heading" className={cardClass}>
            <h2 id="sentiment-heading" className="text-lg font-bold">Sentiment split</h2>
            <p className="mt-1 text-sm text-[#D8DCE6]">
              {total.toLocaleString()} review{total === 1 ? "" : "s"} analysed.
            </p>
            <div className="mt-4 flex h-3 overflow-hidden rounded-full bg-[#25314E]" aria-hidden="true">
              {SENTIMENT_ORDER.map((key) => (
                <div key={key} className={SENTIMENT_STYLE[key].bar} style={{ width: `${(summary.sentiment[key] / total) * 100}%` }} />
              ))}
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-3">
              {SENTIMENT_ORDER.map((key) => (
                <div key={key} className="rounded-xl border border-[#53617A] bg-[#25314E] p-4">
                  <p className="flex items-center gap-2 text-sm font-semibold">
                    <span className={`inline-block h-3 w-3 rounded-full ${SENTIMENT_STYLE[key].bar}`} aria-hidden="true" />
                    {SENTIMENT_STYLE[key].label}
                  </p>
                  <p className="mt-3 text-2xl font-bold">{summary.sentiment[key].toLocaleString()}</p>
                  <p className="mt-1 text-xs text-[#D8DCE6]">{percent(summary.sentiment[key], total)} of reviews</p>
                </div>
              ))}
            </div>
          </section>

          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)]">
            <section aria-labelledby="topics-heading" className={cardClass}>
              <h2 id="topics-heading" className="text-lg font-bold">Topics</h2>
              <p className="mt-1 text-sm text-[#D8DCE6]">Select a topic to see its feedback.</p>
              {summary.topics.length === 0 ? (
                <p className="mt-5 rounded-xl border border-dashed border-[#8290A8] p-5 text-sm">
                  No topics were found in your feedback yet.
                </p>
              ) : (
                <ul className="mt-5 space-y-2">
                  {summary.topics.map((entry) => {
                    const active = entry.topic === selected;
                    return (
                      <li key={entry.topic}>
                        <button
                          type="button"
                          aria-pressed={active}
                          onClick={() => selectTopic(entry.topic)}
                          className={`flex min-h-11 w-full items-center justify-between gap-3 rounded-xl border px-4 py-2 text-left text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#C9A45C] ${active ? "border-[#C9A45C] bg-[#33405E]" : "border-[#53617A] bg-[#25314E] hover:bg-[#2C3A5A]"}`}
                        >
                          <span>{entry.topic}</span>
                          <span className="rounded-full bg-[#F7F3EC] px-2.5 py-0.5 text-xs font-bold text-[#1B2540]">
                            {entry.count.toLocaleString()}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </section>

            <section aria-labelledby="feedback-rows-heading" className={cardClass} aria-live="polite">
              <h2 id="feedback-rows-heading" className="text-lg font-bold">
                {selected ? `Feedback: ${selected}` : "Feedback"}
              </h2>
              {!selected ? (
                <p className="mt-5 rounded-xl border border-dashed border-[#8290A8] p-5 text-sm">
                  Select a topic to view the reviews that mention it.
                </p>
              ) : rowsLoading && !rows ? (
                <p role="status" className="mt-5 text-sm text-[#D8DCE6]">Loading feedback...</p>
              ) : rowsError && !rows ? (
                <div role="alert" className="mt-5 rounded-xl border border-[#B5483F] bg-[#FBEDEB] p-4 text-sm text-[#5C1F1A]">
                  {rowsError}
                  <button type="button" onClick={retryTopic} className="ml-3 font-bold underline">
                    Try again
                  </button>
                </div>
              ) : rows && rows.items.length === 0 ? (
                <p className="mt-5 rounded-xl border border-dashed border-[#8290A8] p-5 text-sm">
                  No reviews found for this topic.
                </p>
              ) : rows ? (
                <>
                  <p className="mt-1 text-sm text-[#D8DCE6]">
                    Showing {rows.items.length.toLocaleString()} of {rows.total.toLocaleString()}.
                  </p>
                  <ul className="mt-4 space-y-3">
                    {rows.items.map((item) => (
                      <li key={item.feedback_id} className="rounded-xl border border-[#53617A] bg-[#25314E] p-4">
                        <p className="text-sm leading-6">{item.review_text}</p>
                        <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-[#D8DCE6]">
                          <span>{formatFeedbackDate(item.feedback_date)}</span>
                          {item.rating !== null && <span>Rating: {item.rating}/5</span>}
                          <span>{SENTIMENT_STYLE[item.sentiment].label}</span>
                        </p>
                      </li>
                    ))}
                  </ul>
                  {rowsError && (
                    <p role="alert" className="mt-4 text-sm text-[#F2B8B3]">{rowsError}</p>
                  )}
                  {rows.items.length < rows.total && (
                    <button
                      type="button"
                      onClick={loadMoreRows}
                      disabled={rowsLoading}
                      className="mt-4 min-h-11 rounded-lg border border-[#8290A8] px-4 text-sm font-bold disabled:cursor-wait disabled:opacity-60"
                    >
                      {rowsLoading ? "Loading..." : "Load more feedback"}
                    </button>
                  )}
                </>
              ) : null}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
