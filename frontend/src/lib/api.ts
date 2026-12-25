const CONFIGURED_API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function getApiBase(): string {
  if (typeof window !== "undefined") {
    try {
      const url = new URL(CONFIGURED_API_BASE);
      const isLocalConfig = url.hostname === "localhost" || url.hostname === "127.0.0.1";
      const isLocalWindow =
        window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1";
      if (isLocalConfig && isLocalWindow) {
        url.hostname = window.location.hostname;
        return url.toString().replace(/\/$/, "");
      }
    } catch {
      return CONFIGURED_API_BASE;
    }
  }
  return CONFIGURED_API_BASE;
}

export const API_BASE = CONFIGURED_API_BASE;

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${getApiBase()}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const msg =
      typeof errBody.detail === "string"
        ? errBody.detail
        : typeof errBody.error === "string"
          ? errBody.error
          : `Request failed (${res.status})`;
    const error = new Error(msg) as Error & { status?: number };
    error.status = res.status;
    throw error;
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export async function streamSSE(
  path: string,
  init: RequestInit,
  onEvent: (eventName: string, data: unknown) => void,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch(`${getApiBase()}${path}`, {
    ...init,
    credentials: "include",
    signal,
  });
  if (!res.ok || !res.body) {
    throw new Error(`Stream failed (${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      if (!frame.trim() || frame.startsWith(":")) continue;
      let eventName = "message";
      const dataLines: string[] = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trim());
        }
      }
      if (dataLines.length > 0) {
        try {
          onEvent(eventName, JSON.parse(dataLines.join("\n")));
        } catch {
          onEvent(eventName, dataLines.join("\n"));
        }
      }
    }
  }
}
