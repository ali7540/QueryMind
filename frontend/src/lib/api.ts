import { ApiError } from "@/lib/errors";
import type { ApiErrorEnvelope } from "@/lib/types";

let tokenGetter: () => string | null = () => null;
let refreshHandler: () => Promise<string | null> = async () => null;

export function configureApiAuth(
  getToken: () => string | null,
  onRefresh: () => Promise<string | null>,
) {
  tokenGetter = getToken;
  refreshHandler = onRefresh;
}

const SKIP_REFRESH_PATHS = new Set([
  "/api/auth/login",
  "/api/auth/register",
  "/api/auth/google",
  "/api/auth/refresh",
  "/api/auth/logout",
]);

async function parseError(res: Response): Promise<ApiError> {
  try {
    const data = (await res.json()) as Partial<ApiErrorEnvelope>;
    if (data.error && typeof data.error.code === "string") {
      return new ApiError(
        data.error.code,
        data.error.message ?? "Request failed.",
        res.status,
        data.error.details ?? {},
      );
    }
  } catch {
    // Non-JSON error body
  }
  return new ApiError("INTERNAL_ERROR", `Request failed with status ${res.status}.`, res.status);
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const makeRequest = (token: string | null) => {
    const headers = new Headers(init.headers);
    if (!headers.has("Content-Type") && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    return fetch(path, {
      ...init,
      headers,
      credentials: "include",
    });
  };

  let res = await makeRequest(tokenGetter());

  if (res.status === 401 && !SKIP_REFRESH_PATHS.has(path)) {
    const newToken = await refreshHandler();
    if (newToken) {
      res = await makeRequest(newToken);
    }
  }

  if (!res.ok) {
    throw await parseError(res);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}
