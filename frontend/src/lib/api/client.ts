import { config } from '@/config';
import { useAuthStore } from '@/stores/auth';
import type { ErrorEnvelope, TokenPair } from '@/types/api';

/** Error thrown for any non-2xx response, parsed from the contract error envelope. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown> | null;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }

  /** Field-level validation messages, if the backend provided them in details. */
  fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    const d = this.details;
    if (!d) return out;
    const fields = (d.fields ?? d.errors ?? d) as unknown;
    if (Array.isArray(fields)) {
      for (const f of fields) {
        if (f && typeof f === 'object') {
          const loc = (f as { loc?: unknown[]; field?: string }).loc;
          const name = (f as { field?: string }).field ?? (Array.isArray(loc) ? String(loc[loc.length - 1]) : undefined);
          const msg = (f as { msg?: string; message?: string }).msg ?? (f as { message?: string }).message;
          if (name && msg) out[name] = msg;
        }
      }
    } else if (fields && typeof fields === 'object') {
      for (const [k, v] of Object.entries(fields as Record<string, unknown>)) {
        if (typeof v === 'string') out[k] = v;
        else if (Array.isArray(v) && typeof v[0] === 'string') out[k] = v[0];
      }
    }
    return out;
  }
}

export class NetworkError extends Error {
  constructor(message = 'Could not reach the server. Check your connection and try again.') {
    super(message);
    this.name = 'NetworkError';
  }
}

const STATUS_CODES: Record<number, string> = {
  400: 'VALIDATION_ERROR',
  401: 'UNAUTHORIZED',
  403: 'FORBIDDEN',
  404: 'NOT_FOUND',
  409: 'CONFLICT',
  422: 'VALIDATION_ERROR',
  429: 'RATE_LIMITED',
  503: 'PROVIDER_UNAVAILABLE',
};

async function parseError(res: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  const env = body as Partial<ErrorEnvelope> | null;
  if (env && env.error && typeof env.error === 'object' && typeof env.error.message === 'string') {
    return new ApiError(res.status, env.error.code ?? STATUS_CODES[res.status] ?? 'ERROR', env.error.message, env.error.details ?? null);
  }
  const fallback =
    res.status >= 500 ? 'Something went wrong on our side. Please try again.' : res.statusText || 'Request failed';
  return new ApiError(res.status, STATUS_CODES[res.status] ?? 'ERROR', fallback, null);
}

export type QueryValue = string | number | boolean | null | undefined;

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  query?: Record<string, QueryValue>;
  headers?: Record<string, string>;
  /** Attach bearer token and attempt refresh on 401 (default true). */
  auth?: boolean;
  signal?: AbortSignal;
}

export function buildUrl(path: string, query?: Record<string, QueryValue>): string {
  const url = `${config.apiBaseUrl}${path.startsWith('/') ? path : `/${path}`}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v === undefined || v === null || v === '') continue;
    params.set(k, String(v));
  }
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

// Single-flight refresh: concurrent 401s share one refresh request, so a
// rotated refresh token is only ever used once.
let refreshPromise: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;
  const { refreshToken } = useAuthStore.getState();
  if (!refreshToken) return null;

  refreshPromise = (async () => {
    try {
      const res = await fetch(buildUrl('/auth/refresh'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) {
        useAuthStore.getState().clear();
        return null;
      }
      const tokens = (await res.json()) as TokenPair;
      useAuthStore.getState().setTokens(tokens);
      return tokens.access_token;
    } catch {
      // Network failure: keep the session; the caller sees the original 401.
      return null;
    } finally {
      refreshPromise = null;
    }
  })();
  return refreshPromise;
}

async function doFetch(path: string, opts: RequestOptions, token: string | null): Promise<Response> {
  const headers: Record<string, string> = { Accept: 'application/json', ...opts.headers };
  let body: BodyInit | undefined;
  if (opts.body instanceof FormData) {
    body = opts.body;
  } else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.body);
  }
  if (token && opts.auth !== false) headers.Authorization = `Bearer ${token}`;
  try {
    return await fetch(buildUrl(path, opts.query), {
      method: opts.method ?? 'GET',
      headers,
      body,
      signal: opts.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new NetworkError();
  }
}

async function parseBody<T>(res: Response): Promise<T> {
  if (res.status === 204 || res.status === 202 || res.headers.get('content-length') === '0') {
    return undefined as T;
  }
  const text = await res.text();
  if (!text) return undefined as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    return text as unknown as T;
  }
}

/**
 * Typed fetch wrapper for the NutriSync API.
 * - Adds `Authorization: Bearer` from the auth store.
 * - On 401, rotates the refresh token once and retries the request.
 * - Throws `ApiError` parsed from `{error:{code,message,details}}`.
 */
export async function api<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const useAuth = opts.auth !== false;
  const token = useAuth ? useAuthStore.getState().accessToken : null;
  let res = await doFetch(path, opts, token);

  if (res.status === 401 && useAuth && useAuthStore.getState().refreshToken) {
    const fresh = await refreshAccessToken();
    if (fresh) {
      res = await doFetch(path, opts, fresh);
    }
  }

  if (!res.ok) {
    const err = await parseError(res);
    if (res.status === 401 && useAuth) useAuthStore.getState().clear();
    throw err;
  }
  return parseBody<T>(res);
}

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError || err instanceof NetworkError) return err.message;
  if (err instanceof Error) return err.message;
  return 'Something went wrong.';
}
