"use client";

import { useEffect, useState } from "react";

/**
 * True only once `loading` has stayed true for longer than `delayMs` (default 250ms) - so a fast
 * response never flashes a spinner/skeleton. Resets to false the instant `loading` becomes false.
 */
export function useDelayedLoading(loading: boolean, delayMs = 250): boolean {
  const [show, setShow] = useState(false);

  useEffect(() => {
    if (!loading) return undefined;
    const timer = setTimeout(() => setShow(true), delayMs);
    return () => {
      clearTimeout(timer);
      setShow(false);
    };
  }, [loading, delayMs]);

  return show;
}
