import { useCallback, useEffect, useState } from "react";

/** Load data when `key` changes; ignore answers that arrive after a newer request. */
export function useLoad<T>(load: () => Promise<T>, key: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let current = true;
    setError("");
    load().then((d) => current && setData(d)).catch((e) => current && setError(e.message));
    return () => { current = false; };
  }, [key, tick]);
  return { data, error, setData, reload: useCallback(() => setTick((t) => t + 1), []) };
}
