// Thin fetch wrapper: same-origin cookies, CSRF header on writes, uniform errors.
export interface Ref { id: number; code: string; name: string }
export interface Role extends Ref { description: string; parent_id: number | null }
export interface User {
  id: number; email: string; first_name: string; last_name: string;
  status: "active" | "inactive" | "suspended";
  role: Role; location: Ref; team: Ref; permissions: string[];
  last_login_at: string | null; password_changed_at: string; created_at: string; is_locked: boolean;
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface AuditLog {
  id: number; created_at: string; event_type: string; success: boolean;
  user_id: number | null; email: string | null; ip_address: string | null; details: Record<string, unknown> | null;
}

export class ApiError extends Error {
  constructor(public status: number, message: string, public fieldErrors: Record<string, string> = {}) {
    super(message);
  }
}

let onUnauthorized: () => void = () => {};
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn; };

function csrfToken(): string {
  const m = document.cookie.match(/(?:^|; )csrf_token=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

export async function api<T = unknown>(path: string, opts: { method?: string; body?: unknown; query?: Record<string, string | number | undefined> } = {}): Promise<T> {
  const method = opts.method ?? "GET";
  const qs = opts.query
    ? "?" + new URLSearchParams(Object.entries(opts.query).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)])).toString()
    : "";
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken();

  let res: Response;
  try {
    res = await fetch(`/api${path}${qs}`, { method, headers, credentials: "same-origin", body: opts.body === undefined ? undefined : JSON.stringify(opts.body) });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const fieldErrors: Record<string, string> = {};
    for (const e of data.errors ?? []) fieldErrors[e.field] ??= e.message;
    const message = res.status === 429 ? "Too many requests. Please wait a moment and try again." : typeof data.detail === "string" ? data.detail : "Something went wrong";
    if (res.status === 401 && !path.startsWith("/auth/login")) onUnauthorized();
    throw new ApiError(res.status, message, fieldErrors);
  }
  return data as T;
}

export const can = (user: User | null, perm: string) => !!user?.permissions.includes(perm);
export const fullName = (u: Pick<User, "first_name" | "last_name">) => `${u.first_name} ${u.last_name}`;
export const fmtDate = (iso: string | null) => (iso ? new Date(iso).toLocaleString() : "—");

export const PASSWORD_RULES: [string, (p: string) => boolean][] = [
  ["At least 10 characters", (p) => p.length >= 10],
  ["A lowercase letter", (p) => /[a-z]/.test(p)],
  ["An uppercase letter", (p) => /[A-Z]/.test(p)],
  ["A digit", (p) => /\d/.test(p)],
  ["A special character", (p) => /[^A-Za-z0-9]/.test(p)],
];
