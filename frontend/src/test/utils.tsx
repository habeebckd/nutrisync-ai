import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactElement } from 'react';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router';
import { useAuthStore } from '@/stores/auth';
import type { NutritionTarget, User } from '@/types/api';

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity, staleTime: 0 }, mutations: { retry: false } },
  });
}

/**
 * Render an element at `path` inside a memory router. Extra routes can be given
 * so navigation targets render a recognisable marker.
 */
export function renderRoute(
  element: ReactElement,
  { path = '/', initialEntry, initialState, extraRoutes = [] }: { path?: string; initialEntry?: string; initialState?: unknown; extraRoutes?: RouteObject[] } = {},
) {
  const qc = makeQueryClient();
  const router = createMemoryRouter([{ path, element }, ...extraRoutes], { initialEntries: initialState === undefined ? [initialEntry ?? path] : [{ pathname: path, state: initialState }] });
  const user = userEvent.setup();
  const utils = render(
    <QueryClientProvider client={qc}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { ...utils, user, router, qc };
}

export const marker = (path: string, text: string): RouteObject => ({ path, element: <p>{text}</p> });

export const testUser = (over: Partial<User> = {}): User => ({
  id: 'u1',
  email: 'asha@example.com',
  full_name: 'Asha Rao',
  role: 'user',
  onboarding_completed: true,
  created_at: '2026-11-01T10:00:00+05:30',
  ...over,
});

export function signIn(user: User = testUser()) {
  useAuthStore.setState({ accessToken: 'access-1', refreshToken: 'refresh-1', user });
}

export const testTarget = (over: Partial<NutritionTarget> = {}): NutritionTarget => ({
  id: 't1',
  version: 1,
  formula: 'mifflin_st_jeor_v1',
  effective_from: '2026-12-01',
  bmr_kcal: 1400,
  tdee_kcal: 1900,
  energy_kcal: 1900,
  protein_g: 80,
  carbs_g: 240,
  fat_g: 60,
  fibre_g: 30,
  water_ml: 2500,
  restricted: false,
  restriction_reason: null,
  assumptions: ['Activity factor 1.375 (lightly active)'],
  inputs: {},
  ...over,
});
