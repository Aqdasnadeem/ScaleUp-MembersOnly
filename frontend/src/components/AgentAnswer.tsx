import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Nodes, Root } from "mdast";
import { agentDateRange, cleanAgentText, describeAgentStep, evidenceLabel, isInternalIdKey, type AgentSession } from "@/lib/agent";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hideInternalIdColumns() {
  return (tree: Root) => {
    function text(node: Nodes): string {
      if (node.type === "text" || node.type === "inlineCode") return node.value;
      return "children" in node ? node.children.map(text).join("") : "";
    }
    function visit(node: Nodes): void {
      if (node.type === "table" && node.children.length > 0) {
        const hidden = new Set(node.children[0].children.flatMap((cell, index) => isInternalIdKey(text(cell).trim()) ? [index] : []));
        if (hidden.size) {
          node.children.forEach((row) => { row.children = row.children.filter((_, index) => !hidden.has(index)); });
          if (node.align) node.align = node.align.filter((_, index) => !hidden.has(index));
        }
      }
      if ("children" in node) node.children.forEach(visit);
    }
    visit(tree);
  };
}

function EvidenceValue({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <span>Not available</span>;
  if (typeof value === "string") return <span className="whitespace-pre-wrap break-words">{cleanAgentText(value)}</span>;
  if (typeof value === "number") return <span>{new Intl.NumberFormat("en-PK", { maximumFractionDigits: 4 }).format(value)}</span>;
  if (typeof value === "boolean") return <span>{value ? "Yes" : "No"}</span>;
  if (Array.isArray(value)) {
    if (value.length === 0) return <span>No records</span>;
    if (value.every(isRecord)) {
      const keys = [...new Set(value.flatMap((row) => Object.keys(row)))].filter((key) => !isInternalIdKey(key));
      if (keys.length === 0) return <span>No additional details</span>;
      return (
        <div className="max-w-full overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr className="border-b border-[#D5C3A5]">{keys.map((key) => <th scope="col" key={key} className="px-3 py-2 align-top font-bold">{evidenceLabel(key)}</th>)}</tr></thead>
            <tbody>{value.map((row, index) => <tr key={index} className="border-b border-[#E8DCC8] last:border-0">{keys.map((key) => <td key={key} className="px-3 py-2 align-top"><EvidenceValue value={row[key]} /></td>)}</tr>)}</tbody>
          </table>
        </div>
      );
    }
    return <ul className="list-disc space-y-1 pl-5">{value.map((item, index) => <li key={index}><EvidenceValue value={item} /></li>)}</ul>;
  }
  if (isRecord(value)) {
    const entries = Object.entries(value).filter(([key]) => !isInternalIdKey(key));
    if (entries.length === 0) return <span>No additional details</span>;
    return <dl className="space-y-3">{entries.map(([key, item]) => <div key={key}><dt className="text-xs font-bold uppercase tracking-wide text-[#5B6475]">{evidenceLabel(key)}</dt><dd className="mt-1"><EvidenceValue value={item} /></dd></div>)}</dl>;
  }
  return <span>Not available</span>;
}

export default function AgentAnswer({ session }: { session: AgentSession }) {
  const ranges = [...new Set(session.steps.map((step) => agentDateRange(step.input)).filter((range): range is string => range !== null))];
  return (
    <section aria-labelledby="answer-heading" className="space-y-5 rounded-2xl border border-[#D8DCE6] bg-white p-5 shadow-sm sm:p-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-widest text-[#72571F]">Your question</p>
        <p className="mt-2 whitespace-pre-wrap text-sm text-[#46516A]">{session.question}</p>
      </div>
      <div className="rounded-2xl border border-[#E8DCC8] bg-[#FAF6EF] p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="answer-heading" className="text-xl font-bold text-[#1B2540]">Answer</h2>
          {ranges.length === 1 && <span className="rounded-full border border-[#D5C3A5] bg-white px-3 py-1 text-xs font-semibold text-[#72571F]">{ranges[0]}</span>}
        </div>
        <div className="agent-answer mt-4 text-[#26334D]">
          <ReactMarkdown remarkPlugins={[remarkGfm, hideInternalIdColumns]} skipHtml disallowedElements={["img"]}>
            {cleanAgentText(session.answer)}
          </ReactMarkdown>
        </div>
      </div>
      <details className="rounded-xl border border-[#D8DCE6] p-4">
        <summary className="cursor-pointer font-bold text-[#1B2540]">Agent steps <span className="text-sm font-normal text-[#46516A]">({session.steps.length})</span></summary>
        {session.steps.length === 0 ? <p className="mt-3 text-sm text-[#46516A]">No tools were used for this answer.</p> :
          <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm text-[#46516A]">{session.steps.map((step, index) => <li key={`${step.evidence_id}-${index}`}>{cleanAgentText(describeAgentStep(step))}</li>)}</ol>}
      </details>
      <details className="rounded-xl border border-[#D8DCE6] p-4">
        <summary className="cursor-pointer font-bold text-[#1B2540]">Supporting evidence <span className="text-sm font-normal text-[#46516A]">({session.evidence.length})</span></summary>
        {session.evidence.length === 0 ? <p className="mt-3 text-sm text-[#46516A]">No supporting evidence was retrieved.</p> :
          <ul className="mt-4 space-y-4">{session.evidence.map((item) => <li key={item.id} className="rounded-xl bg-[#FAF6EF] p-4 text-sm text-[#26334D]"><h4 className="mb-3 font-bold">{cleanAgentText(item.label)}</h4><EvidenceValue value={item.data} /></li>)}</ul>}
      </details>
    </section>
  );
}
