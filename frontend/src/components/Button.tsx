"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { useDelayedLoading } from "@/hooks/useDelayedLoading";

type Variant = "primary" | "gold" | "secondary" | "dangerOutline" | "dangerSolid";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  loading?: boolean;
  variant?: Variant;
  children: ReactNode;
}

const VARIANTS: Record<Variant, string> = {
  primary: "bg-[#1F2A44] text-white shadow-sm hover:bg-[#2B3A5E] active:bg-[#131A2B] focus-visible:outline-[#88682A]",
  gold: "bg-[#C6A75E] text-[#1F2A44] hover:bg-[#E0C788] focus-visible:outline-[#88682A]",
  secondary: "border border-[#D5C3A5] bg-white text-[#1F2A44] shadow-sm hover:border-[#C6A75E] hover:bg-[#FAF6EF] active:bg-[#F6F1E8] focus-visible:outline-[#88682A]",
  dangerOutline: "border border-rose-300 bg-white text-rose-800 hover:bg-rose-50 active:bg-rose-100 focus-visible:outline-rose-400",
  dangerSolid: "bg-rose-700 text-white hover:bg-rose-800 focus-visible:outline-rose-400",
};

/**
 * The shared button for anything that sends a request. Wraps the classes already used across the
 * app (theme tokens from globals.css only, no new UI/icon library - lucide-react was already a
 * dependency). While loading, children stay laid out but invisible (not removed), so the button's
 * size never changes; the spinner is centered over them with an absolute overlay instead of a
 * permanently-reserved leading slot, which used to throw off centering for buttons whose children
 * already start with their own icon (e.g. Upload).
 */
export default function Button({
  loading = false,
  disabled,
  variant = "primary",
  className = "",
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  // The button disables immediately (no delay - a fast double-click must not double-submit), but
  // the spinner itself only appears once `loading` has lasted more than 250ms, so a quick request
  // never flashes one.
  const showSpinner = useDelayedLoading(loading);

  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`relative inline-flex min-h-11 items-center justify-center gap-2 whitespace-nowrap rounded-xl px-5 py-2.5 text-sm font-bold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-wait disabled:opacity-60 ${VARIANTS[variant]} ${className}`}
      {...rest}
    >
      <span className={`inline-flex items-center gap-2 whitespace-nowrap ${showSpinner ? "invisible" : ""}`}>
        {children}
      </span>
      {showSpinner && (
        <span className="absolute inset-0 inline-flex items-center justify-center">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        </span>
      )}
    </button>
  );
}
