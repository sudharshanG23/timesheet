/**
 * Base API service with auth token handling
 */

import { fetchData } from "@/lib/fetcher";

export interface PaginationParams {
    skip?: number;
    limit?: number;
    [key: string]: string | number | boolean | undefined;
}

export interface ApiResponse<T> {
    data: T;
    total?: number;
}

export interface ApiRequestOptions extends RequestInit {
    token?: string | null;
    timeout?: number;
    responseType?: "json" | "blob";
}

/**
 * Authenticated fetch wrapper
 */
export async function apiFetch<T>(
    endpoint: string,
    options: ApiRequestOptions = {},
): Promise<T> {
    // Authorization header is injected by Next.js middleware from the HttpOnly cookie.
    const { token: _ignored, ...rest } = options;
    return fetchData<T>(endpoint, rest);
}

/**
 * GET request with auth
 */
export async function apiGet<T>(
    endpoint: string,
    params?: Record<string, string | number | boolean | undefined>,
    options?: ApiRequestOptions,
): Promise<T> {
    let url = endpoint;
    if (params) {
        const searchParams = new URLSearchParams();
        Object.entries(params).forEach(([key, value]) => {
            if (value !== undefined) {
                searchParams.append(key, String(value));
            }
        });
        const queryString = searchParams.toString();
        if (queryString) {
            url = `${endpoint}?${queryString}`;
        }
    }
    return apiFetch<T>(url, { method: "GET", ...options });
}

/**
 * POST request with auth
 */
export async function apiPost<T>(
    endpoint: string,
    data?: unknown,
    options?: ApiRequestOptions,
): Promise<T> {
    return apiFetch<T>(endpoint, {
        method: "POST",
        body: data ? JSON.stringify(data) : undefined,
        ...options,
    });
}

/**
 * PUT request with auth
 */
export async function apiPut<T>(
    endpoint: string,
    data?: unknown,
    options?: ApiRequestOptions,
): Promise<T> {
    return apiFetch<T>(endpoint, {
        method: "PUT",
        body: data ? JSON.stringify(data) : undefined,
        ...options,
    });
}

/**
 * PATCH request with auth
 */
export async function apiPatch<T>(
    endpoint: string,
    data?: unknown,
    options?: ApiRequestOptions,
): Promise<T> {
    return apiFetch<T>(endpoint, {
        method: "PATCH",
        body: data ? JSON.stringify(data) : undefined,
        ...options,
    });
}

/**
 * DELETE request with auth
 */
export async function apiDelete(endpoint: string, options?: ApiRequestOptions): Promise<void> {
    await apiFetch<void>(endpoint, { method: "DELETE", ...options });
}

/**
 * Upload a file (FormData POST). Does NOT set Content-Type so the browser
 * can include the multipart boundary automatically.
 */
export async function apiUpload<T>(
    endpoint: string,
    formData: FormData,
): Promise<T> {
    const path = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
    const response = await fetch(path, {
        method: "POST",
        body: formData,
        // No Content-Type: browser sets multipart/form-data with boundary
        // Authorization header injected by middleware from HttpOnly cookie
    });
    if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || `Upload failed: ${response.status}`);
    }
    return response.json() as Promise<T>;
}

/**
 * Fetch ALL items from a paginated endpoint by iterating pages until the
 * server-reported total is reached or a hard safety ceiling is hit.
 *
 * Previously this only fetched the first page of `page_size=500`, silently
 * truncating lookup data on any tenant with >500 rows in a master list. Use
 * the optional `pageSize` override to tune request count vs payload size.
 */
const APIGETALL_HARD_LIMIT = 5000;

export async function apiGetAll<T>(
    endpoint: string,
    params?: Record<string, string | number | boolean | undefined>,
    options?: ApiRequestOptions,
    pageSize: number = 500,
): Promise<T[]> {
    const collected: T[] = [];
    let page = 1;
    let total: number | undefined;

    while (collected.length < APIGETALL_HARD_LIMIT) {
        const result = await apiGet<{ items: T[]; total?: number; page?: number; page_size?: number }>(
            endpoint,
            { ...params, page, page_size: pageSize },
            options,
        );
        const batch = Array.isArray(result?.items) ? result.items : [];
        collected.push(...batch);
        if (typeof result?.total === "number") {
            total = result.total;
        }
        // Stop when: server returned no more rows, we've reached the known
        // total, or the batch was short (last page).
        if (batch.length === 0) break;
        if (total !== undefined && collected.length >= total) break;
        if (batch.length < pageSize) break;
        page += 1;
    }

    if (collected.length >= APIGETALL_HARD_LIMIT) {
        // eslint-disable-next-line no-console
        console.warn(
            `[apiGetAll] Hit hard ceiling of ${APIGETALL_HARD_LIMIT} rows for ${endpoint}; results may be truncated.`,
        );
    }
    return collected;
}
