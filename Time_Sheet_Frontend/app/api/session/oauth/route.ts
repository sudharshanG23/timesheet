/**
 * Next.js API route: POST /api/session/oauth
 *
 * Accepts a token (from Microsoft OAuth callback or force-reset response)
 * and establishes an HttpOnly cookie session.
 * The token is verified by calling /api/users/me before setting the cookie.
 */
import { NextRequest, NextResponse } from "next/server";
import { getServerApiUrls } from "@/lib/serverApi";

const MAX_AGE_PERSISTENT = 60 * 60 * 24 * 30; // 30 days

export async function POST(req: NextRequest) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ detail: "Invalid request body" }, { status: 400 });
  }

  const { token } = body as { token: string };
  if (!token || typeof token !== "string") {
    return NextResponse.json({ detail: "Missing token" }, { status: 400 });
  }

  const apiBaseUrls = getServerApiUrls();
  let verifyRes: Response | null = null;
  for (const apiBaseUrl of apiBaseUrls) {
    try {
      // Try the configured backend targets in order so local dev can
      // gracefully fall back from Docker-only hostnames like "backend".
      verifyRes = await fetch(`${apiBaseUrl}/api/users/me`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      break;
    } catch {
      continue;
    }
  }

  if (!verifyRes) {
    return NextResponse.json(
      {
        detail:
          "Authentication service is unavailable. Verify the backend server is running and INTERNAL_API_URL or NEXT_PUBLIC_API_URL points to it.",
      },
      { status: 503 },
    );
  }

  if (!verifyRes.ok) {
    return NextResponse.json({ detail: "Invalid token" }, { status: 401 });
  }

  const response = NextResponse.json({ ok: true });

  const isSecure = process.env.NODE_ENV === "production" && process.env.NEXT_PUBLIC_API_URL?.startsWith("https");

  response.cookies.set("access_token", token, {
    httpOnly: true,
    secure: isSecure,
    sameSite: "strict",
    path: "/",
    maxAge: MAX_AGE_PERSISTENT,
  });
  response.cookies.set("auth_session", "1", {
    httpOnly: false,
    secure: isSecure,
    sameSite: "strict",
    path: "/",
    maxAge: MAX_AGE_PERSISTENT,
  });

  return response;
}
