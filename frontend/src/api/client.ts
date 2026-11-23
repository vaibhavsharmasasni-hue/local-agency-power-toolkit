// Centralized API request helper for the FastAPI CRM backend.
// Configurable base URL via VITE_API_BASE_URL env var (defaults to
// http://127.0.0.1:8000/api/v1 for local development).
// Tenant identity is resolved by the backend — no X-Client-Id header is sent.

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  body?: any;

  constructor(message: string, status: number, body?: any) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

type RequestOptions = {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  timeoutMs?: number;
};

async function request<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    method = "GET",
    body,
    headers,
    signal,
    timeoutMs,
  } = options;

  const url = `${BASE_URL}${path}`;
  const abortController = new AbortController();
  const timeoutId =
    timeoutMs !== undefined ? setTimeout(() => abortController.abort(), timeoutMs) : null;

  const combinedSignal: AbortSignal | undefined =
    signal || timeoutId !== null ? abortController.signal : undefined;

  if (signal) {
    signal.addEventListener("abort", () => abortController.abort(), { once: true });
  }

  try {
    const res = await fetch(url, {
      method,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...headers,
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: combinedSignal,
    });

    if (timeoutId !== null) clearTimeout(timeoutId);

    if (!res.ok) {
      let detail = `Request failed with status ${res.status}`;
      let body: any = undefined;
      try {
        body = await res.json();
        detail = body?.detail ?? detail;
      } catch {
        // ignore non-JSON error bodies
      }
      throw new ApiError(detail, res.status, body);
    }

    if (res.status === 204 || res.headers.get("content-length") === "0") {
      return undefined as unknown as T;
    }

    return (await res.json()) as T;
  } catch (err) {
    if (timeoutId !== null) clearTimeout(timeoutId);
    if (err instanceof ApiError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError("Request was cancelled", 0, { cancelled: true });
    }
    throw new ApiError(
      err instanceof Error ? err.message : "Unknown request error",
      0,
      err
    );
  }
}

export const api = {
  get: <T>(path: string, options?: Omit<RequestOptions, "method" | "body">) =>
    request<T>(path, { ...options, method: "GET" }),

  post: <T>(
    path: string,
    body?: unknown,
    options?: Omit<RequestOptions, "method" | "body">
  ) => request<T>(path, { ...options, method: "POST", body }),

  put: <T>(
    path: string,
    body?: unknown,
    options?: Omit<RequestOptions, "method" | "body">
  ) => request<T>(path, { ...options, method: "PUT", body }),

  delete: <T>(
    path: string,
    options?: Omit<RequestOptions, "method" | "body">
  ) => request<T>(path, { ...options, method: "DELETE" }),
};

export { BASE_URL };
