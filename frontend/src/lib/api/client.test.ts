import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { useAuthStore } from '@/stores/auth';
import { API, server } from '@/test/server';
import { api, ApiError, buildUrl, NetworkError } from './client';

const setTokens = (access: string | null, refresh: string | null) =>
  useAuthStore.setState({ accessToken: access, refreshToken: refresh, user: null });

describe('api client', () => {
  it('builds URLs with the base URL and skips empty query values', () => {
    expect(buildUrl('/foods', { q: 'dal', page: 2, category: '', diet_type: undefined })).toBe(`${API}/foods?q=dal&page=2`);
  });

  it('attaches the bearer token and parses JSON', async () => {
    setTokens('tok-a', 'ref-a');
    server.use(
      http.get(`${API}/auth/me`, ({ request }) =>
        request.headers.get('authorization') === 'Bearer tok-a'
          ? HttpResponse.json({ id: 'u1' })
          : HttpResponse.json({ error: { code: 'UNAUTHORIZED', message: 'no', details: null } }, { status: 401 }),
      ),
    );
    await expect(api('/auth/me')).resolves.toEqual({ id: 'u1' });
  });

  it('does not attach a token when auth is false', async () => {
    setTokens('tok-a', 'ref-a');
    let seen: string | null = 'unset';
    server.use(
      http.post(`${API}/auth/login`, ({ request }) => {
        seen = request.headers.get('authorization');
        return HttpResponse.json({ ok: true });
      }),
    );
    await api('/auth/login', { method: 'POST', body: {}, auth: false });
    expect(seen).toBeNull();
  });

  it('parses the error envelope into ApiError', async () => {
    server.use(
      http.post(`${API}/logs`, () =>
        HttpResponse.json(
          { error: { code: 'VALIDATION_ERROR', message: 'Quantity must be positive', details: { fields: { quantity: 'Must be > 0' } } } },
          { status: 422 },
        ),
      ),
    );
    const err = await api('/logs', { method: 'POST', body: {} }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    const apiErr = err as ApiError;
    expect(apiErr.status).toBe(422);
    expect(apiErr.code).toBe('VALIDATION_ERROR');
    expect(apiErr.message).toBe('Quantity must be positive');
    expect(apiErr.fieldErrors()).toEqual({ quantity: 'Must be > 0' });
  });

  it('falls back to a status-derived code when the body is not an envelope', async () => {
    server.use(http.get(`${API}/foods/x`, () => new HttpResponse('oops', { status: 500 })));
    const err = (await api('/foods/x').catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(500);
    expect(err.message).toMatch(/something went wrong/i);
  });

  it('wraps network failures in NetworkError', async () => {
    server.use(http.get(`${API}/health`, () => HttpResponse.error()));
    await expect(api('/health')).rejects.toBeInstanceOf(NetworkError);
  });

  it('returns undefined for 204 responses', async () => {
    server.use(http.delete(`${API}/logs/1`, () => new HttpResponse(null, { status: 204 })));
    await expect(api('/logs/1', { method: 'DELETE' })).resolves.toBeUndefined();
  });

  describe('refresh-token rotation', () => {
    it('refreshes on 401, stores the rotated pair and retries the request', async () => {
      setTokens('expired', 'refresh-1');
      let refreshBody: unknown = null;
      server.use(
        http.get(`${API}/ledger/today`, ({ request }) =>
          request.headers.get('authorization') === 'Bearer fresh'
            ? HttpResponse.json({ local_date: '2026-12-02' })
            : HttpResponse.json({ error: { code: 'UNAUTHORIZED', message: 'expired', details: null } }, { status: 401 }),
        ),
        http.post(`${API}/auth/refresh`, async ({ request }) => {
          refreshBody = await request.json();
          return HttpResponse.json({ access_token: 'fresh', refresh_token: 'refresh-2', token_type: 'bearer', expires_in: 1800 });
        }),
      );

      await expect(api('/ledger/today')).resolves.toEqual({ local_date: '2026-12-02' });
      expect(refreshBody).toEqual({ refresh_token: 'refresh-1' });
      expect(useAuthStore.getState().accessToken).toBe('fresh');
      expect(useAuthStore.getState().refreshToken).toBe('refresh-2');
    });

    it('shares a single refresh between concurrent 401s', async () => {
      setTokens('expired', 'refresh-1');
      let refreshCalls = 0;
      const guarded = ({ request }: { request: Request }) =>
        request.headers.get('authorization') === 'Bearer fresh'
          ? HttpResponse.json({ ok: true })
          : HttpResponse.json({ error: { code: 'UNAUTHORIZED', message: 'expired', details: null } }, { status: 401 });
      server.use(
        http.get(`${API}/a`, guarded),
        http.get(`${API}/b`, guarded),
        http.get(`${API}/c`, guarded),
        http.post(`${API}/auth/refresh`, async () => {
          refreshCalls += 1;
          await new Promise((r) => setTimeout(r, 20));
          return HttpResponse.json({ access_token: 'fresh', refresh_token: 'refresh-2', token_type: 'bearer', expires_in: 1800 });
        }),
      );
      const results = await Promise.all([api('/a'), api('/b'), api('/c')]);
      expect(results).toEqual([{ ok: true }, { ok: true }, { ok: true }]);
      expect(refreshCalls).toBe(1);
    });

    it('clears the session and throws when refresh fails', async () => {
      setTokens('expired', 'revoked');
      server.use(
        http.get(`${API}/profile`, () =>
          HttpResponse.json({ error: { code: 'UNAUTHORIZED', message: 'Session expired', details: null } }, { status: 401 }),
        ),
        http.post(`${API}/auth/refresh`, () =>
          HttpResponse.json({ error: { code: 'UNAUTHORIZED', message: 'Invalid refresh token', details: null } }, { status: 401 }),
        ),
      );
      const err = (await api('/profile').catch((e: unknown) => e)) as ApiError;
      expect(err).toBeInstanceOf(ApiError);
      expect(err.code).toBe('UNAUTHORIZED');
      expect(useAuthStore.getState().accessToken).toBeNull();
      expect(useAuthStore.getState().refreshToken).toBeNull();
    });

    it('does not try to refresh when there is no refresh token', async () => {
      setTokens('expired', null);
      let refreshCalls = 0;
      server.use(
        http.get(`${API}/profile`, () =>
          HttpResponse.json({ error: { code: 'UNAUTHORIZED', message: 'expired', details: null } }, { status: 401 }),
        ),
        http.post(`${API}/auth/refresh`, () => {
          refreshCalls += 1;
          return HttpResponse.json({});
        }),
      );
      await expect(api('/profile')).rejects.toBeInstanceOf(ApiError);
      expect(refreshCalls).toBe(0);
    });

    it('does not refresh for 403 responses', async () => {
      setTokens('tok', 'refresh-1');
      let refreshCalls = 0;
      server.use(
        http.get(`${API}/admin/stats`, () =>
          HttpResponse.json({ error: { code: 'FORBIDDEN', message: 'Admins only', details: null } }, { status: 403 }),
        ),
        http.post(`${API}/auth/refresh`, () => {
          refreshCalls += 1;
          return HttpResponse.json({});
        }),
      );
      const err = (await api('/admin/stats').catch((e: unknown) => e)) as ApiError;
      expect(err.code).toBe('FORBIDDEN');
      expect(refreshCalls).toBe(0);
      expect(useAuthStore.getState().accessToken).toBe('tok');
    });
  });
});
