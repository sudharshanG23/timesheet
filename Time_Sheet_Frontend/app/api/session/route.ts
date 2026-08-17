/**
 * Next.js API route: POST /api/session  → login (set HttpOnly cookie)
 *                    DELETE /api/session → logout (clear cookie)
 *
 * Proxies credentials to FastAPI, then sets access_token as HttpOnly cookie
 * so it is never readable by JavaScript (XSS protection).
 */
import { NextRequest, NextResponse } from "next/server";
import { getServerApiUrls } from "@/lib/serverApi";

const COOKIE_NAME = "access_token";
const MAX_AGE_SESSION = undefined; // session cookie
const MAX_AGE_PERSISTENT = 60 * 60 * 24 * 30; // 30 days

function extractErrorDetail(payload: Record<string, unknown>, fallback: string): string {
  const detail = payload.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (detail !== undefined) {
    try {
      const serialized = JSON.stringify(detail);
      if (serialized && serialized !== "{}") {
        return serialized;
      }
    } catch {
      // fall through to fallback
    }
  }

  const message = payload.message;
  if (typeof message === "string" && message.trim()) {
    return message;
  }

  const error = payload.error;
  if (typeof error === "string" && error.trim()) {
    return error;
  }

  return fallback;
}

export async function POST(req: NextRequest) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ detail: "Invalid request body" }, { status: 400 });
  }

  const { email, password, keepLoggedIn } = body as {
    email: string;
    password: string;
    keepLoggedIn?: boolean;
  };

  const apiBaseUrls = getServerApiUrls();
  let apiRes: Response | null = null;
  let lastErrorStatus = 503;
  let lastErrorDetail =
    "Authentication service is unavailable. Verify the backend server is running and INTERNAL_API_URL or NEXT_PUBLIC_API_URL points to it.";

  for (const apiBaseUrl of apiBaseUrls) {
    try {
      // Try the configured backend targets in order so local dev can
      // gracefully fall back from Docker-only hostnames like "backend".
      const candidateRes = await fetch(`${apiBaseUrl}/api/auth/login/json`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      let payload: Record<string, unknown> = {};
      try {
        payload = await candidateRes.clone().json() as Record<string, unknown>;
      } catch {
        const text = (await candidateRes.clone().text().catch(() => "")).trim();
        if (text) {
          payload = { detail: text };
        }
      }

      if (candidateRes.ok) {
        apiRes = candidateRes;
        lastErrorDetail = "";
        lastErrorStatus = 200;
        break;
      }

      lastErrorStatus = candidateRes.status;
      lastErrorDetail = extractErrorDetail(payload, `Authentication failed via ${apiBaseUrl}`);

      // Keep trying other targets only for backend/service misconfiguration
      // problems. For auth/validation failures, return the backend's answer.
      if (candidateRes.status < 500 && candidateRes.status !== 404) {
        apiRes = candidateRes;
        break;
      }
    } catch {
      continue;
    }
  }

  if (!apiRes) {
    return NextResponse.json(
      { detail: lastErrorDetail },
      { status: lastErrorStatus },
    );
  }

  const data = await apiRes.json().catch(() => ({})) as Record<string, unknown>;

  if (!apiRes.ok) {
    return NextResponse.json(
      { detail: extractErrorDetail(data, lastErrorDetail || "Login failed") },
      { status: apiRes.status },
    );
  }

  const token = data.access_token as string | undefined;
  if (!token) {
    return NextResponse.json({ detail: "No token in response" }, { status: 502 });
  }

  const response = NextResponse.json({
    force_password_reset: data.force_password_reset ?? false,
    // Expose a non-sensitive indicator for the client (NOT the token itself)
    authenticated: !data.force_password_reset,
    // Return force-reset token only when needed (short-lived, limited scope)
    ...(data.force_password_reset ? { reset_token: token } : {}),
  });

  if (!data.force_password_reset) {
    const isSecure = process.env.NODE_ENV === "production" && process.env.NEXT_PUBLIC_API_URL?.startsWith("https");
    
    response.cookies.set(COOKIE_NAME, token, {
      httpOnly: true,
      secure: isSecure,
      sameSite: "strict",
      path: "/",
      ...(keepLoggedIn ? { maxAge: MAX_AGE_PERSISTENT } : {}),
    });
    response.cookies.set("auth_session", "1", {
      httpOnly: false,
      secure: isSecure,
      sameSite: "strict",
      path: "/",
      ...(keepLoggedIn ? { maxAge: MAX_AGE_PERSISTENT } : {}),
    });
  }

  return response;
}

export async function DELETE(_req: NextRequest) {
  const response = NextResponse.json({ ok: true });
  // Clear both cookies
  response.cookies.set(COOKIE_NAME, "", { httpOnly: true, path: "/", maxAge: 0 });
  response.cookies.set("auth_session", "", { httpOnly: false, path: "/", maxAge: 0 });
  return response;
}
