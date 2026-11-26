import { useState, useCallback } from "react";

const KEY = "se_selected_opportunity";

export function useOpportunityContext() {
  const [oppId, setOppId] = useState<string>(() => localStorage.getItem(KEY) || "");
  const [customerId, setCustomerId] = useState<string>(() => localStorage.getItem(KEY + "_cust") || "");

  const select = useCallback((opp: string, cust: string) => {
    localStorage.setItem(KEY, opp);
    localStorage.setItem(KEY + "_cust", cust);
    setOppId(opp);
    setCustomerId(cust);
  }, []);

  const clear = useCallback(() => {
    localStorage.removeItem(KEY);
    localStorage.removeItem(KEY + "_cust");
    setOppId("");
    setCustomerId("");
  }, []);

  return { oppId, customerId, select, clear };
}
