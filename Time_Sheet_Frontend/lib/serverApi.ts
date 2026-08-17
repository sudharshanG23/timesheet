const DEFAULT_API_URL = "http://localhost:8000";

function normalizeBaseUrl(value: string | undefined): string {
  const trimmed = (value || "").trim();
  if (!trimmed) return "";
  return trimmed.replace(/\/+$/, "");
}

export function getServerApiUrls(): string[] {
  const candidates = [
    normalizeBaseUrl(process.env.INTERNAL_API_URL),
    normalizeBaseUrl(process.env.NEXT_PUBLIC_API_URL),
    DEFAULT_API_URL,
  ].filter(Boolean);

  return [...new Set(candidates)];
}

export function getServerApiUrl(): string {
  return getServerApiUrls()[0] || DEFAULT_API_URL;
}
