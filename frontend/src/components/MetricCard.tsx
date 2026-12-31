import React from "react";
import { LucideIcon } from "lucide-react";

interface MetricCardProps {
  title: string;
  value: string | number;
  change?: {
    value: number;
    label: string;
    isPositiveGood?: boolean;
  };
  subtitle?: string;
  icon: LucideIcon;
  variant?: "parchment" | "navy";
}

export default function MetricCard({
  title,
  value,
  change,
  subtitle,
  icon: Icon,
  variant = "parchment",
}: MetricCardProps) {
  const isPositive = change ? change.value >= 0 : false;
  const isGood = change
    ? change.isPositiveGood !== undefined
      ? change.isPositiveGood
        ? isPositive
        : !isPositive
      : isPositive
    : true;

  if (variant === "navy") {
    return (
      <div className="bg-[#1F2A44] rounded-2xl border border-[#C6A75E] p-6 shadow-xl text-[#E8DCC8] relative overflow-visible group">
        <div className="absolute top-0 right-0 w-32 h-32 bg-[#C6A75E]/10 rounded-full blur-2xl -mr-10 -mt-10" />

        <div className="flex items-center justify-between relative z-10">
          <p className="text-[11px] font-bold text-[#C6A75E] uppercase tracking-widest">
            {title}
          </p>
          <div className="p-2.5 rounded-xl bg-[#131A2B] border border-[#C6A75E]/40 text-[#C6A75E]">
            <Icon className="w-5 h-5" />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-baseline gap-2 relative z-10">
          <h3 className="min-w-0 break-words text-2xl sm:text-3xl font-extrabold tracking-tight text-white">{value}</h3>
          {change && (
            <span
              className={`inline-flex items-center text-xs font-bold px-2 py-0.5 rounded-full ${
                isGood
                  ? "bg-[#C6A75E]/20 text-[#C6A75E] border border-[#C6A75E]/50"
                  : "bg-rose-500/20 text-rose-300 border border-rose-500/40"
              }`}
            >
              {isPositive ? "+" : ""}
              {change.value}%
            </span>
          )}
        </div>

        {(subtitle || change) && (
          <p className="mt-2 text-xs text-[#E8DCC8]/70 relative z-10">
            {change ? change.label : subtitle}
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="sf-card relative min-w-0 overflow-hidden p-5 sm:p-6">

      <div className="flex items-center justify-between">
        <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#5B6475]">
          {title}
        </p>
        <div className="rounded-xl bg-[#F6F1E8] p-2.5 text-[#72571F]">
          <Icon className="h-5 w-5" aria-hidden="true" />
        </div>
      </div>

      <div className="mt-5 flex flex-wrap items-baseline gap-2">
        <h3 className="min-w-0 break-words text-2xl sm:text-3xl font-extrabold tracking-tight text-[#1F2A44]">{value}</h3>
        {change && (
          <span
            className={`inline-flex items-center text-xs font-bold px-2.5 py-0.5 rounded-full ${
              isGood
                ? "bg-emerald-100/70 text-[#15803D] border border-emerald-300"
                : "bg-rose-100/70 text-rose-900 border border-rose-300"
            }`}
          >
            {isPositive ? "+" : ""}
            {change.value}%
          </span>
        )}
      </div>

      {(subtitle || change) && (
        <p className="mt-2 text-xs text-[#4B5468] font-medium">
          {change ? change.label : subtitle}
        </p>
      )}
    </div>
  );
}
