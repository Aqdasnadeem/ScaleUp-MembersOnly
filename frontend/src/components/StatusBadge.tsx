const TONES: Record<string, string> = {
  active: "bg-emerald-50 text-emerald-900 ring-emerald-600/30",
  completed: "bg-emerald-50 text-emerald-900 ring-emerald-600/30",
  business_user: "bg-slate-100 text-slate-800 ring-slate-500/30",
  free: "bg-slate-100 text-slate-800 ring-slate-500/30",
  pro: "bg-[#F4E9C9] text-[#5E4713] ring-[#C6A75E]/60",
  super_admin: "bg-[#1F2A44] text-[#F4E9C9] ring-[#C6A75E]/60",
  completed_with_warnings: "bg-amber-50 text-amber-900 ring-amber-600/30",
  suspended: "bg-rose-50 text-rose-900 ring-rose-600/30",
  deactivated: "bg-rose-50 text-rose-900 ring-rose-600/30",
  failed: "bg-rose-50 text-rose-900 ring-rose-600/30",
};

export default function StatusBadge({ value }: { value: string }) {
  const tone = TONES[value] ?? "bg-[#F6F1E8] text-[#1F2A44] ring-[#D5C3A5]";
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-bold ring-1 ring-inset ${tone}`}>
      {value.replace(/_/g, " ")}
    </span>
  );
}
