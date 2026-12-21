import { useEffect, useRef, useState } from "react";

/** setInterval that always calls the latest callback. `immediate` runs it once on mount. */
export function useInterval(fn: () => void | Promise<void>, ms: number, immediate = false): void {
  const ref = useRef(fn);
  ref.current = fn;
  useEffect(() => {
    if (immediate) void ref.current();
    const h = setInterval(() => void ref.current(), ms);
    return () => clearInterval(h);
  }, [ms, immediate]);
}

export function useNow(ms = 1000): number {
  const [n, setN] = useState(Date.now());
  useEffect(() => {
    const h = setInterval(() => setN(Date.now()), ms);
    return () => clearInterval(h);
  }, [ms]);
  return n;
}
