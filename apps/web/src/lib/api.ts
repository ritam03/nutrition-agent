import { getAccessToken } from "./auth";
import { API_URL } from "./config";

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
  ) {
    super(typeof detail === "string" ? detail : messageOf(detail) ?? `Request failed (${status})`);
  }
}

function messageOf(detail: unknown): string | undefined {
  if (detail && typeof detail === "object" && "message" in detail) {
    return String((detail as { message: unknown }).message);
  }
  if (Array.isArray(detail)) return "Please check the form and try again.";
  return undefined;
}

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const token = await getAccessToken();
  if (!token) throw new ApiError(401, "sign in required");
  const res = await fetch(`${API_URL}${path}`, {
    method: init.method ?? (init.body === undefined ? "GET" : "POST"),
    headers: {
      Authorization: `Bearer ${token}`,
      ...(init.body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(res.status, (data as { detail?: unknown }).detail);
  }
  return (await res.json()) as T;
}

/** Where a signed-in user should be: the form, the interview, or their profile. */
export async function nextStep(): Promise<"/login" | "/onboarding" | "/interview" | "/profile"> {
  try {
    await api("/v1/me");
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return "/login";
    if (e instanceof ApiError && e.status === 404) return "/onboarding";
    throw e;
  }
  try {
    await api("/v1/profiles/latest");
    return "/profile";
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return "/interview";
    throw e;
  }
}
