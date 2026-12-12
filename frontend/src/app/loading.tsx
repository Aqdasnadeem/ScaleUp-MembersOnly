import { LoaderCircle } from "lucide-react";

export default function Loading() {
  return (
    <div role="status" className="flex min-h-64 items-center justify-center gap-3 p-6 text-sm font-semibold text-[#46516A]">
      <LoaderCircle aria-hidden="true" className="h-5 w-5 text-[#C6A75E] motion-safe:animate-spin" />
      Opening your page…
    </div>
  );
}