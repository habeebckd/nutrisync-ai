import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import { useNavigate } from 'react-router';
import { authApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { disablePush } from '@/lib/push';
import { useAuthStore } from '@/stores/auth';
import type { AuthResponse, LoginRequest, RegisterRequest } from '@/types/api';

function useStoreSession() {
  const setSession = useAuthStore((s) => s.setSession);
  const qc = useQueryClient();
  return (res: AuthResponse) => {
    qc.clear();
    setSession(res, res.user);
    qc.setQueryData(qk.me, res.user);
  };
}

export function useLogin() {
  const store = useStoreSession();
  return useMutation({ mutationFn: (body: LoginRequest) => authApi.login(body), onSuccess: store });
}

export function useRegister() {
  const store = useStoreSession();
  return useMutation({ mutationFn: (body: RegisterRequest) => authApi.register(body), onSuccess: store });
}

/** Current user, kept in sync with the auth store. */
export function useMe(enabled = true) {
  const setUser = useAuthStore((s) => s.setUser);
  const query = useQuery({ queryKey: qk.me, queryFn: authApi.me, enabled, staleTime: 60_000, retry: false });
  useEffect(() => {
    if (query.data) setUser(query.data);
  }, [query.data, setUser]);
  return query;
}

export function useLogout() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  return () => {
    const { refreshToken, clear } = useAuthStore.getState();
    if (refreshToken) {
      // Best effort: revoke server-side; local session is cleared regardless.
      authApi.logout(refreshToken).catch(() => undefined);
    }
    // The next person on this browser must not get these reminders. The server drops the dead address.
    void disablePush().catch(() => undefined);
    clear();
    qc.clear();
    navigate('/login', { replace: true });
  };
}
