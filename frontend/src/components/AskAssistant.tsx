"use client";

import { useEffect, useState, type FormEvent } from "react";
import { askAgent, getAgentHistory, getToken } from "@/lib/api";
import type { AgentSession } from "@/lib/agent";

// Copied from PR #25 (P2-39) and rewired to FastAPI POST /agent/ask through askAgent() in lib/api.ts.
// The history panel shows this user's saved runs from GET /agent/history (P2-40).
const MAX_QUESTION_LENGTH = 1000; // the backend rejects questions longer than this

function dateLabel(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export default function AskAssistant() {
  const [question, setQuestion] = useState("");
  const [selected, setSelected] = useState<AgentSession | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<AgentSession[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    const token = getToken();
    getAgentHistory()
      .then((items) => {
        if (!active || token !== getToken()) return;
        setHistory(items);
        setHistoryError(false);
      })
      .catch(() => {
        if (active && token === getToken()) setHistoryError(true);
      })
      .finally(() => {
        if (active && token === getToken()) setHistoryLoading(false);
      });
    return () => { active = false; };
  }, [reload]);

  function retryHistory() {
    setHistoryLoading(true);
    setHistoryError(false);
    setReload((value) => value + 1);
  }

  function openRun(run: AgentSession) {
    setSelected(run);
    setError(null);
    // on narrow screens the panel is below the answer, so bring the answer into view
    requestAnimationFrame(() => document.getElementById("answer-heading")?.scrollIntoView({ block: "nearest" }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (!text || loading) return;
    const token = getToken();
    setLoading(true);
    setError(null);
    setSelected(null);
    try {
      const result = await askAgent(text);
      if (token !== getToken()) return;
      setSelected(result);
      setReload((value) => value + 1); // show the run that was just saved
    } catch {
      if (token === getToken()) setError("Sorry, we couldn't answer your question. Please check the connection and try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6 pb-12">
      <header>
        <p className="text-xs font-bold uppercase tracking-widest text-[#72571F]">Your business assistant</p>
        <h1 className="mt-2 text-2xl font-bold text-[#1B2540] sm:text-3xl">Ask a question</h1>
        <p className="mt-2 max-w-2xl text-sm text-[#46516A]">Explore your business data and see the evidence behind each answer.</p>
      </header>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="min-w-0 space-y-6">
        <form onSubmit={submit} className="rounded-2xl border border-[#354261] bg-[#1B2540] p-5 text-[#F7F3EC] shadow-sm sm:p-6">
          <label htmlFor="agent-question" className="text-lg font-bold">What would you like to know?</label>
          <p className="mt-1 text-sm text-[#D8DCE6]">Ask about your sales, stock, expenses or anomalies.</p>
          <textarea id="agent-question" value={question} onChange={(event) => setQuestion(event.target.value)}
            maxLength={MAX_QUESTION_LENGTH} rows={4} required disabled={loading}
            placeholder="Ask a question about your business..."
            className="mt-4 w-full resize-y rounded-xl border border-[#8290A8] bg-white p-4 text-sm text-[#1B2540] placeholder:text-[#667085] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E0C788]" />
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-[#D8DCE6]">{question.length}/{MAX_QUESTION_LENGTH} characters</span>
            <button type="submit" disabled={loading || !question.trim()} className="min-h-11 rounded-xl bg-[#C6A75E] px-5 py-3 text-sm font-bold text-[#1B2540] hover:bg-[#E0C788] disabled:cursor-not-allowed disabled:opacity-60">
              {loading ? "Working..." : error ? "Try again" : "Ask question"}
            </button>
          </div>
        </form>

        {loading && <p role="status" className="rounded-xl border border-[#D8DCE6] bg-white p-5 text-sm text-[#46516A]">The assistant is checking your data. This can take a little while.</p>}
        {error && <div role="alert" className="rounded-xl border border-[#B5483F] bg-[#FBEDEB] p-4 text-sm text-[#5C1F1A]"><p>{error}</p><p className="mt-1">Your question is still in the box above; select Try again to retry.</p></div>}

        {selected && (
          <section aria-labelledby="answer-heading" className="space-y-5 rounded-2xl border border-[#D8DCE6] bg-white p-5 shadow-sm sm:p-6">
            <div><p className="text-xs font-bold uppercase tracking-widest text-[#72571F]">Your question</p><p className="mt-2 whitespace-pre-wrap text-sm text-[#46516A]">{selected.question}</p></div>
            <div><h2 id="answer-heading" className="text-xl font-bold text-[#1B2540]">Answer</h2><p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-[#26334D]">{selected.answer}</p></div>
            <div><h3 className="font-bold text-[#1B2540]">Agent steps</h3>
              {selected.steps.length === 0 ? <p className="mt-2 text-sm text-[#46516A]">No tools were used for this answer.</p> :
                <ol className="mt-3 space-y-2">{selected.steps.map((step, index) => <li key={`${step.evidence_id}-${index}`}><details className="rounded-xl border border-[#D8DCE6] p-3"><summary className="cursor-pointer text-sm font-semibold text-[#1B2540]">{index + 1}. {step.tool.replaceAll("_", " ")} · {step.evidence_id}</summary><pre className="mt-3 overflow-x-auto whitespace-pre-wrap break-words text-xs text-[#46516A]">{JSON.stringify(step.input, null, 2)}</pre></details></li>)}</ol>}
            </div>
            <div><h3 className="font-bold text-[#1B2540]">Supporting evidence</h3>
              {selected.evidence.length === 0 ? <p className="mt-2 text-sm text-[#46516A]">No supporting evidence was retrieved.</p> :
                <ul className="mt-3 space-y-2">{selected.evidence.map((item) => <li key={item.id}><details className="rounded-xl border border-[#D8DCE6] p-3"><summary className="cursor-pointer text-sm font-semibold text-[#1B2540]">[{item.id}] {item.label}</summary><p className="mt-2 text-xs text-[#46516A]">Source: {item.source}</p><pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-[#F6F1E8] p-3 text-xs text-[#26334D]">{JSON.stringify(item.data, null, 2)}</pre></details></li>)}</ul>}
            </div>
          </section>
        )}
      </div>

        <aside aria-labelledby="history-heading" className="h-fit rounded-2xl border border-[#D8DCE6] bg-white p-5 shadow-sm">
          <h2 id="history-heading" className="text-lg font-bold text-[#1B2540]">Your question history</h2>
          <p className="mt-1 text-sm text-[#46516A]">Revisit your recent questions and evidence.</p>
          {historyLoading ? <p role="status" className="mt-5 text-sm text-[#46516A]">Loading history...</p> :
            historyError ? <div role="alert" className="mt-5 text-sm text-[#5C1F1A]"><p>Sorry, your history could not be loaded.</p><button type="button" onClick={retryHistory} className="mt-3 min-h-11 rounded-xl bg-[#1B2540] px-5 py-3 text-sm font-bold text-[#F7F3EC] hover:bg-[#293655] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#72571F]">Try again</button></div> :
              history.length === 0 ? <p className="mt-5 text-sm text-[#46516A]">No questions yet. Your answers will appear here.</p> :
                <ul className="mt-4 max-h-[32rem] divide-y divide-[#D8DCE6] overflow-y-auto">{history.map((item) => <li key={item.id}><button type="button" onClick={() => openRun(item)} disabled={loading} aria-pressed={selected?.id === item.id} className="w-full rounded-lg px-2 py-3 text-left hover:bg-[#F6F1E8] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#72571F] aria-pressed:bg-[#F6F1E8] disabled:opacity-60"><span className="block break-words text-sm font-semibold text-[#1B2540]">{item.question}</span><span className="mt-1 block text-xs text-[#46516A]">{dateLabel(item.created_at)}</span></button></li>)}</ul>}
        </aside>
      </div>
    </div>
  );
}
