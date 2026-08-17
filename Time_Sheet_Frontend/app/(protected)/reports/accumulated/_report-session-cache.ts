import type {
  AccumulatedReportRequest,
  AccumulatedReportResponse,
  AccumulatedResultsRequest,
  AccumulatedResultsResponse,
} from "@/services/reports";
import { getMetricRevision } from "@/services/metricRevision";

const CACHE_PREFIX = "lightidea:accumulated-report:";
const LATEST_REPORT_KEY = `${CACHE_PREFIX}latest:dashboard`;
const LATEST_RESULTS_KEY = `${CACHE_PREFIX}latest:results`;

function canUseSessionStorage() {
  return typeof window !== "undefined" && typeof window.sessionStorage !== "undefined";
}

function cacheKey(kind: "dashboard" | "results", request: AccumulatedReportRequest | AccumulatedResultsRequest) {
  return `${CACHE_PREFIX}${kind}:${JSON.stringify(request)}`;
}

function readCache<T>(key: string): T | null {
  if (!canUseSessionStorage()) return null;
  try {
    const raw = window.sessionStorage.getItem(key);
    if (!raw) return null;
    const envelope = JSON.parse(raw) as { metricRevision?: string; value?: T };
    if (!envelope.metricRevision || envelope.metricRevision !== getMetricRevision()) return null;
    return envelope.value ?? null;
  } catch {
    return null;
  }
}

function writeCache<T>(key: string, value: T) {
  if (!canUseSessionStorage()) return;
  try {
    window.sessionStorage.setItem(key, JSON.stringify({ metricRevision: getMetricRevision(), value }));
  } catch {
    // A full or blocked sessionStorage should not break reporting.
  }
}

export function readAccumulatedReportCache(request: AccumulatedReportRequest) {
  return readCache<AccumulatedReportResponse>(cacheKey("dashboard", request));
}

export function writeAccumulatedReportCache(request: AccumulatedReportRequest, response: AccumulatedReportResponse) {
  writeCache(cacheKey("dashboard", request), response);
  writeCache(LATEST_REPORT_KEY, response);
}

export function readAccumulatedResultsCache(request: AccumulatedResultsRequest) {
  return readCache<AccumulatedResultsResponse>(cacheKey("results", request));
}

export function writeAccumulatedResultsCache(request: AccumulatedResultsRequest, response: AccumulatedResultsResponse) {
  writeCache(cacheKey("results", request), response);
  writeCache(LATEST_RESULTS_KEY, response);
}
