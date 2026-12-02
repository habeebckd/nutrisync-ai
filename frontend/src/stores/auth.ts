import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import type { TokenPair, User } from '@/types/api';

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: User | null;
  setSession: (tokens: TokenPair, user?: User | null) => void;
  setTokens: (tokens: TokenPair) => void;
  setUser: (user: User | null) => void;
  clear: () => void;
}

/**
 * Session store. Tokens are persisted so a session survives reloads
 * (access token is short-lived, refresh token is rotated on every use).
 * Tokens are never logged.
 */
export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      setSession: (tokens, user) =>
        set((s) => ({
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
          user: user === undefined ? s.user : user,
        })),
      setTokens: (tokens) => set({ accessToken: tokens.access_token, refreshToken: tokens.refresh_token }),
      setUser: (user) => set({ user }),
      clear: () => set({ accessToken: null, refreshToken: null, user: null }),
    }),
    {
      name: 'nutrisync-auth',
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ accessToken: s.accessToken, refreshToken: s.refreshToken, user: s.user }),
    },
  ),
);

export const hasSession = () => {
  const s = useAuthStore.getState();
  return Boolean(s.accessToken || s.refreshToken);
};
