"use client";

import { useEffect, useState } from "react";
import { adminListBusinesses, type AdminBusiness } from "@/lib/api";

const MAX_PAGE = 100;

/** Loads up to the first 100 businesses (the API page maximum) for name lookup and pickers. */
export function useAdminBusinesses(): { businesses: AdminBusiness[]; names: Map<string, string>; truncated: boolean; failed: boolean } {
  const [state, setState] = useState<{ items: AdminBusiness[]; total: number; failed: boolean }>({ items: [], total: 0, failed: false });

  useEffect(() => {
    let active = true;
    adminListBusinesses({ limit: MAX_PAGE })
      .then((result) => { if (active) setState({ items: result.items, total: result.total, failed: false }); })
      .catch(() => { if (active) setState({ items: [], total: 0, failed: true }); });
    return () => { active = false; };
  }, []);

  const names = new Map(state.items.map((business) => [business.business_id, business.business_name]));
  return { businesses: state.items, names, truncated: state.total > state.items.length, failed: state.failed };
}
