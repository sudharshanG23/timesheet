const METRIC_REVISION_KEY = "lightidea:metrics-revision";
const METRIC_REVISION_EVENT = "lightidea:metrics-changed";

export function getMetricRevision(): string {
  if (typeof window === "undefined") return "server";
  return window.sessionStorage.getItem(METRIC_REVISION_KEY) || "0";
}

export function markMetricsChanged(reason: string): string {
  if (typeof window === "undefined") return "server";
  const revision = `${Date.now()}:${Math.random().toString(36).slice(2, 8)}`;
  try {
    window.sessionStorage.setItem(METRIC_REVISION_KEY, revision);
  } catch {
    // Storage restrictions must not block a successful task mutation.
  }
  window.dispatchEvent(new CustomEvent(METRIC_REVISION_EVENT, { detail: { revision, reason } }));
  return revision;
}

export function subscribeToMetricChanges(listener: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  const handler = () => listener();
  window.addEventListener(METRIC_REVISION_EVENT, handler);
  return () => window.removeEventListener(METRIC_REVISION_EVENT, handler);
}
