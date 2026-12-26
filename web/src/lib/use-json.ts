"use client";

import { useEffect, useState } from "react";

type State<T> = { url: string; data: T | null; failed: boolean };

/** Fetch a data file. The previous result is dropped as soon as the URL changes. */
export function useJson<T>(url: string): { data: T | null; failed: boolean; retry: () => void } {
  const [state, setState] = useState<State<T>>({ url, data: null, failed: false });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const abort = new AbortController();
    fetch(url, { signal: abort.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status}`))))
      .then((data: T) => setState({ url, data, failed: false }))
      .catch(() => {
        if (!abort.signal.aborted) setState({ url, data: null, failed: true });
      });
    return () => abort.abort();
  }, [url, attempt]);

  const current = state.url === url;
  return {
    data: current ? state.data : null,
    failed: current && state.failed,
    retry: () => {
      setState({ url, data: null, failed: false });
      setAttempt((n) => n + 1);
    },
  };
}
