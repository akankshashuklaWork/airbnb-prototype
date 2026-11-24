import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

interface UnseenValue {
  unseen: boolean;
  /** A live push the user should hear about arrived. */
  note: () => void;
  /** The user opened their account menu, where updates are found. */
  markSeen: () => void;
}

const UnseenContext = createContext<UnseenValue>({ unseen: false, note: () => {}, markSeen: () => {} });

/** Remembers whether a live push arrived that the user has not looked at yet; drives the dot on the account button. */
export function UnseenProvider({ children }: { children: ReactNode }) {
  const [unseen, setUnseen] = useState(false);
  const note = useCallback(() => setUnseen(true), []);
  const markSeen = useCallback(() => setUnseen(false), []);
  const value = useMemo(() => ({ unseen, note, markSeen }), [unseen, note, markSeen]);
  return <UnseenContext.Provider value={value}>{children}</UnseenContext.Provider>;
}

export const useUnseen = () => useContext(UnseenContext);
