/**
 * Authentication utilities - handles login, logout, token management,
 * registration, and Microsoft OAuth flow.
 * Integrated with FastAPI backend.
 */

import { fetchData } from "./fetcher";
import { env } from "./env";

const ACCESS_TOKEN_KEY = "access_token";
const AUTH_REQUEST_TIMEOUT = 90000;

// FastAPI response format
interface FastAPITokenResponse {
  access_token: string;
  token_type: string;
  force_password_reset?: boolean;
}

import type { User } from "@/types/api";

export type { User };

interface AuthResponse {
  access: string;
  user: User;
  nextPath?: string;
}

// ─────────────────────────────────────────────────────────────────────────────
// Token Management
// ─────────────────────────────────────────────────────────────────────────────

export function setToken(_token: string, _keepLoggedIn: boolean = true): void {
  // Token is managed server-side as an HttpOnly cookie via /api/session.
  // This function is kept for backward compatibility but is a no-op.
  // Use login() to authenticate, which POSTs to /api/session.
}

export function getToken(): string | null {
  // The access_token cookie is HttpOnly — inaccessible to JS by design.
  // API calls are authenticated via Next.js middleware which injects the
  // Authorization header from the HttpOnly cookie server-side.
  // Returns null; use isAuthenticated() to check login state.
  return null;
}

export function clearToken(): void {
  // Clear auth_session indicator (non-HttpOnly) so isAuthenticated() returns false
  if (typeof document !== "undefined") {
    document.cookie = "auth_session=; path=/; expires=Thu, 01 Jan 1970 00:00:00 UTC; samesite=strict";
  }
  // The HttpOnly access_token is cleared by the server via DELETE /api/session
  fetch("/api/session", { method: "DELETE" }).catch(() => {});
}

// ─────────────────────────────────────────────────────────────────────────────
// Auth State
// ─────────────────────────────────────────────────────────────────────────────

export function isAuthenticated(): boolean {
  if (typeof document === "undefined") return false;
  // Check the non-HttpOnly indicator cookie set by /api/session
  return /(?:^|; )auth_session=1/.test(document.cookie);
}

export async function getCurrentUser(): Promise<User | null> {
  if (!isAuthenticated()) return null;
  try {
    return await fetchData<User>("/api/users/me", { timeout: AUTH_REQUEST_TIMEOUT });
  } catch {
    await logout();
    return null;
  }
}

export async function validateToken(): Promise<boolean> {
  if (!isAuthenticated()) return false;
  try {
    await fetchData("/api/users/me", { method: "GET", timeout: AUTH_REQUEST_TIMEOUT });
    return true;
  } catch {
    await logout();
    return false;
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Email / Password Login
// ─────────────────────────────────────────────────────────────────────────────

export async function login(email: string, password: string, keepLoggedIn: boolean = true): Promise<AuthResponse> {
  const response = await fetch("/api/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, keepLoggedIn }),
  });

  const data = await response.json().catch(() => ({})) as Record<string, unknown>;

  if (!response.ok) {
    throw new Error((data.detail as string) || "Login failed");
  }

  // Check if user must reset password before accessing the app
  if (data.force_password_reset) {
    const error = new Error("Password reset required") as Error & {
      forcePasswordReset: boolean;
      resetToken: string;
    };
    error.forcePasswordReset = true;
    error.resetToken = data.reset_token as string;
    throw error;
  }

  // Token is now stored as HttpOnly cookie by the server
  const user = await fetchData<User>("/api/users/me", { timeout: AUTH_REQUEST_TIMEOUT });
  return { access: "", user };
}

// ─────────────────────────────────────────────────────────────────────────────
// Register (Create Account)
// ─────────────────────────────────────────────────────────────────────────────

export async function register(
  fullName: string,
  email: string,
  password: string,
  confirmPassword: string,
  organizationId?: string,
  projectInvitationCode?: string,
): Promise<{ pending: boolean; user?: User; access?: string }> {
  const res = await fetch(`${env.apiUrl}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: fullName,
      email,
      password,
      confirm_password: confirmPassword,
      organization_id: organizationId ? parseInt(organizationId, 10) : null,
      project_invitation_code: projectInvitationCode || null,
    }),
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Registration failed");
  }

  // If backend didn't return a token (pending approval) return pending flag
  if (!data.access_token) {
    return { pending: true };
  }

  const token = data.access_token as string;
  // Store token as HttpOnly cookie via the session route
  await fetch("/api/session/oauth", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  const user = await fetchData<User>("/api/users/me", { timeout: AUTH_REQUEST_TIMEOUT });
  return { pending: false, access: "", user };
}

// ─────────────────────────────────────────────────────────────────────────────
// OAuth Helpers
// ─────────────────────────────────────────────────────────────────────────────

/** Redirects the browser to the Microsoft OAuth consent screen via our backend. */
export function loginWithMicrosoft(nextPath?: string): void {
  const safeNext = nextPath && nextPath.startsWith("/") && !nextPath.startsWith("//") ? nextPath : "/home";
  const params = new URLSearchParams({ next: safeNext });
  window.location.href = `/api/auth/microsoft?${params.toString()}`;
}

/**
 * Called from the OAuth callback page (/login/oauth-callback).
 * Reads `token` query param from the URL, stores it, and fetches user.
 */
export async function handleOAuthCallback(): Promise<AuthResponse | null> {
  if (typeof window === "undefined") return null;

  // Try reading from URL fragment first (more secure), then query params (backward compat)
  let token: string | null = null;
  let oauthError: string | null = null;
  let nextPath: string | null = null;

  const hash = window.location.hash.substring(1); // remove '#'
  if (hash) {
    const hashParams = new URLSearchParams(hash);
    token = hashParams.get("token");
    oauthError = hashParams.get("error");
    nextPath = hashParams.get("next");
  }

  if (!token) {
    const params = new URLSearchParams(window.location.search);
    token = params.get("token");
    oauthError = oauthError || params.get("error");
    nextPath = nextPath || params.get("next");
  }

  if (oauthError || !token) {
    throw new Error(oauthError ?? "OAuth callback failed — no token received.");
  }

  // Clear the token from the URL for security
  window.history.replaceState(null, "", window.location.pathname);

  // Store token as HttpOnly cookie via the session route
  const sessionRes = await fetch("/api/session/oauth", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!sessionRes.ok) {
    throw new Error("Failed to establish session from OAuth token.");
  }

  const user = await fetchData<User>("/api/users/me");
  return {
    access: "",
    user,
    ...(nextPath ? { nextPath } : {}),
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// Force Password Reset
// ─────────────────────────────────────────────────────────────────────────────

export async function forceResetPassword(
  resetToken: string,
  currentPassword: string,
  newPassword: string,
  confirmPassword: string,
): Promise<AuthResponse> {
  const response = await fetchData<FastAPITokenResponse>("/api/auth/force-reset-password", {
    method: "POST",
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
      confirm_password: confirmPassword,
    }),
    token: resetToken,
    timeout: AUTH_REQUEST_TIMEOUT,
  });

  // Establish HttpOnly session with the new token
  const token = response.access_token;
  const sessionRes = await fetch("/api/session/oauth", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!sessionRes.ok) {
    throw new Error("Failed to establish session after password reset.");
  }

  const user = await fetchData<User>("/api/users/me", { timeout: AUTH_REQUEST_TIMEOUT });
  return { access: "", user };
}

// ─────────────────────────────────────────────────────────────────────────────
// Forgot / Reset Password
// ─────────────────────────────────────────────────────────────────────────────

export async function forgotPassword(email: string): Promise<{ message: string; reset_url?: string }> {
  const res = await fetch(`${env.apiUrl}/api/auth/forgot-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Request failed. Please try again.");
  return data as { message: string; reset_url?: string };
}

export async function resetPassword(
  token: string,
  newPassword: string,
  confirmPassword: string,
): Promise<{ message: string }> {
  const res = await fetch(`${env.apiUrl}/api/auth/reset-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, new_password: newPassword, confirm_password: confirmPassword }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Reset failed. Please try again.");
  return data as { message: string };
}

// ─────────────────────────────────────────────────────────────────────────────
// Logout
// ─────────────────────────────────────────────────────────────────────────────

export async function logout(): Promise<void> {
  // Best-effort server-side revocation: tell the backend to denylist the
  // current jti so the token can't be reused if it leaks. Failures here
  // are intentionally swallowed — we must still clear the local token
  // even if the network/server is unavailable.
  const token = getToken();
  if (token) {
    try {
      await fetch(`${env.apiUrl}/api/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        keepalive: true,
      });
    } catch {
      // ignore — fall through to local cleanup
    }
  }
  clearToken();
}
