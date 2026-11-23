import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

/** Load data when the page opens, and again whenever reload() is called. */
export function useLoad(loader, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: null }));
    loader()
      .then((data) => !cancelled && setState({ data, error: null, loading: false }))
      .catch((err) => !cancelled && setState({ data: null, error: err.message, loading: false }));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}

/** Run an action with a busy flag and an error message. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async (fn) => {
    setBusy(true);
    setError("");
    try {
      return await fn();
    } catch (err) {
      setError(err.message);
      return undefined;
    } finally {
      setBusy(false);
    }
  }, []);

  return { busy, error, setError, run };
}

let catalogPromise = null;
/** Categories and units rarely change, so they are fetched once per page load. */
export function useCatalog() {
  const [catalog, setCatalog] = useState(null);
  useEffect(() => {
    if (!catalogPromise) {
      catalogPromise = api("/catalog").catch((e) => {
        catalogPromise = null;
        throw e;
      });
    }
    let live = true;
    catalogPromise.then((c) => live && setCatalog(c)).catch(() => {});
    return () => {
      live = false;
    };
  }, []);
  return catalog;
}
