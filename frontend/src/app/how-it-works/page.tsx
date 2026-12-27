import Link from "next/link";

const components = [
  ["Agent flow", "LangGraph agent that picks read-only business tools and shows its steps and evidence"],
  ["Review search", "pgvector with sentence-transformers all-MiniLM-L6-v2 (384 dimensions)"],
  ["Anomaly checks", "Fixed rules. Sales: z-score of 3 or more against the previous 28 days. Stock: a drop of at least 50% and 10 units. Expenses: a monthly rise above both 50% and PKR 1,000 (default)."],
  ["Forecasting", "Sales time-series forecasting (planned)"],
  ["Backend services", "FastAPI, with Gemini writing the assistant's answers"],
  ["Database", "PostgreSQL"],
];

export default function HowItWorksPage() {
  return (
    <main className="min-h-screen bg-[#F6F1E8] px-4 py-16 text-[#1F2A44]">
      <div className="mx-auto max-w-4xl">
        <Link href="/" className="text-sm font-semibold text-[#1F2A44] underline underline-offset-4">← ScaleUp home</Link>
        <p className="mt-10 text-sm font-semibold text-[#5B6475]">Product guide</p>
        <h1 className="mt-2 text-4xl font-bold">How it works</h1>
        <p className="mt-4 max-w-2xl text-base leading-7 text-[#5B6475]">
          Signed-in accounts work with their own uploaded data. The assistant calls a live AI model (Google Gemini) to choose tools and write answers.
        </p>
        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          {components.map(([name, description]) => (
            <section key={name} className="rounded-xl border border-[#D5C3A5] bg-white p-5">
              <h2 className="font-bold">{name}</h2>
              <p className="mt-2 text-sm leading-6 text-[#5B6475]">{description}</p>
            </section>
          ))}
        </div>
        <p className="mt-8 rounded-xl border border-[#D5C3A5] bg-[#FAF6EF] p-5 text-sm leading-6">
          FastAPI, LangGraph and Gemini are connected for signed-in accounts. Items marked planned are not built yet. The pages under /demo use built-in sample data.
        </p>
      </div>
    </main>
  );
}
