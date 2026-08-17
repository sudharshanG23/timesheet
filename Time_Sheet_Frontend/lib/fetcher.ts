/**
 * API Fetcher - Centralized HTTP client with error handling
 */

import { env } from "./env";

export class ApiError extends Error {
  constructor(
    public status: number,
    public statusText: string,
    message?: string,
  ) {
    super(message || `API Error: ${status} ${statusText}`);
    this.name = "ApiError";
  }
}

interface FetchOptions extends RequestInit {
  timeout?: number;
  token?: string | null;
  responseType?: "json" | "blob";
  /**
   * Internal: how many times this request has already been retried after a
   * 401/refresh cycle. Callers should never set this. The fetcher allows at
   * most one refresh-then-retry per logical request to avoid loops when the
   * refreshed token is also rejected (e.g. revoked user, role removed).
   */
  _refreshRetryCount?: number;
}

// Prevent multiple simultaneous refresh attempts
let refreshPromise: Promise<string | null> | null = null;

function getTokenFromCookie(): string | null {
  // Token is now stored as HttpOnly — JS cannot read it.
  // The middleware injects Authorization header from the HttpOnly cookie.
  return null;
}

async function attemptTokenRefresh(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    try {
      // Attempt refresh via the FastAPI endpoint (middleware will inject the current token)
      const response = await fetch("/api/auth/refresh", { method: "POST" });

      if (!response.ok) return null;

      const data = await response.json() as Record<string, unknown>;
      if (data?.access_token) {
        // Store the new token via the session route as an HttpOnly cookie
        await fetch("/api/session/oauth", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ token: data.access_token }),
        });
        // Return a truthy sentinel; actual token is in HttpOnly cookie
        return "refreshed";
      }
      return null;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

/**
 * Fetch data from API with automatic error handling and timeout
 */
export async function fetchData<T>(
  endpoint: string,
  options: FetchOptions = {},
): Promise<T> {
  const {
    timeout = env.apiTimeout,
    token,
    headers = {},
    responseType = "json",
    ...fetchOptions
  } = options;

  // Client-side: use relative URLs so requests go through Next.js rewrites,
  // which allows proxy.ts to inject the Authorization header from the HttpOnly cookie.
  // Server-side (SSR): use the absolute internal API URL.
  const path = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = typeof window !== 'undefined'
    ? path  // relative → Next.js → proxy.ts injects auth header → FastAPI
    : `${env.apiUrl.endsWith('/') ? env.apiUrl.slice(0, -1) : env.apiUrl}${path}`;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const response = await fetch(url, {
      ...fetchOptions,
      signal: controller.signal,
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        ...(token && { Authorization: `Bearer ${token}` }),
        ...headers,
      },
    });

    if (!response.ok) {
      // Try to read the FastAPI error body (e.g. {"detail": "..."})
      let errorMessage = `Failed to fetch ${endpoint}`;
      try {
        const body = await response.clone().json();
        if (body?.detail) {
          errorMessage = typeof body.detail === "string"
            ? body.detail
            : JSON.stringify(body.detail);
        }
      } catch {
        // ignore – body may not be JSON
      }

      if (response.status === 401 && !endpoint.includes("/api/auth/login") && !endpoint.includes("/api/auth/refresh")) {
        // Attempt token refresh before redirecting to login — but only once
        // per logical request. If the retried call also returns 401, the
        // user's session is genuinely invalid (e.g. revoked, deleted, role
        // changed) and we must redirect to /login.
        if (typeof window !== "undefined") {
          const retryCount = options._refreshRetryCount ?? 0;
          if (retryCount < 1) {
            const refreshed = await attemptTokenRefresh();
            if (refreshed) {
              // Small backoff to give the new HttpOnly cookie time to settle
              // in the browser jar and to avoid hammering the API on flaky
              // networks. 250ms → 1000ms → 4000ms staircase (cap at 1 retry
              // means only the first delay is ever used today).
              const delayMs = 250 * Math.pow(4, retryCount);
              await new Promise((resolve) => setTimeout(resolve, delayMs));
              clearTimeout(timeoutId);
              return fetchData<T>(endpoint, {
                ...options,
                token: undefined,
                _refreshRetryCount: retryCount + 1,
              });
            }
          }
          // Refresh failed, or we already retried — clear session and redirect.
          document.cookie = "auth_session=; path=/; expires=Thu, 01 Jan 1970 00:00:00 UTC; samesite=strict";
          fetch("/api/session", { method: "DELETE" }).catch(() => {});
          window.location.href = `/login?redirect=${encodeURIComponent(window.location.pathname)}`;
          return new Promise(() => { }) as Promise<T>;
        }
      }

      throw new ApiError(response.status, response.statusText, errorMessage);
    }

    if (responseType === "blob") {
      return response.blob() as unknown as Promise<T>;
    }

    // 204 No Content (or empty body) — nothing to parse
    if (response.status === 204 || response.headers.get("content-length") === "0") {
      return undefined as unknown as T;
    }

    return response.json() as Promise<T>;
  } catch (error) {
    if (
      controller.signal.aborted ||
      (error instanceof DOMException && error.name === "AbortError") ||
      (error instanceof Error &&
        (error.message.includes("signal is aborted") || error.message.includes("aborted without reason")))
    ) {
      const seconds = Number.isFinite(timeout) ? Math.max(1, Math.round(timeout / 1000)) : 30;
      throw new ApiError(408, "Request Timeout", `Request timed out after ${seconds}s`);
    }
    if (error instanceof TypeError && error.message === "Failed to fetch") {
      throw new ApiError(0, "Network Error", "Unable to connect to the server");
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Async data fetching hook
 * Handles loading, error, and data states automatically
 */
import { useEffect, useState, useRef } from "react";

interface UseAsyncState<T> {
  data: T | null;
  error: Error | null;
  loading: boolean;
}

export function useAsync<T>(
  fn: () => Promise<T>,
  deps?: React.DependencyList,
): UseAsyncState<T> {
  const [state, setState] = useState<UseAsyncState<T>>({
    data: null,
    error: null,
    loading: true,
  });

  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;

    const execute = async () => {
      try {
        const result = await fn();
        if (isMountedRef.current) {
          setState({ data: result, error: null, loading: false });
        }
      } catch (err) {
        if (isMountedRef.current) {
          setState({
            data: null,
            error: err instanceof Error ? err : new Error(String(err)),
            loading: false,
          });
        }
      }
    };

    execute();

    return () => {
      isMountedRef.current = false;
    };
  }, deps);

  return state;
}

/**
 * Refetch function helper for manual retries
 */
export async function retryFetch<T>(
  fn: () => Promise<T>,
  maxRetries = 3,
  delayMs = 1000,
): Promise<T> {
  let lastError: Error | null = null;

  for (let i = 0; i < maxRetries; i++) {
    try {
      return await fn();
    } catch (error) {
      lastError = error instanceof Error ? error : new Error(String(error));
      if (i < maxRetries - 1) {
        await new Promise((resolve) =>
          setTimeout(resolve, delayMs * Math.pow(2, i)),
        );
      }
    }
  }

  throw lastError || new Error("Max retries exceeded");
}
