import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

interface UnseenValue {
  unseen: boolean;
  note: () => void;
  markSeen: () => void;
}

const UnseenContext = createContext<UnseenValue>({ unseen: false, note: () => {}, markSeen: () => {} });

export function UnseenProvider({ children }: { children: ReactNode }) {
  const [unseen, setUnseen] = useState(false);
  const note = useCallback(() => setUnseen(true), []);
  const markSeen = useCallback(() => setUnseen(false), []);
  const value = useMemo(() => ({ unseen, note, markSeen }), [unseen, note, markSeen]);
  return <UnseenContext.Provider value={value}>{children}</UnseenContext.Provider>;
}

export const useUnseen = () => useContext(UnseenContext);
