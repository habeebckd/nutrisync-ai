import type { QueryClient } from '@tanstack/react-query';

/** Central query keys. Prefix arrays let us invalidate whole families. */
export const qk = {
  me: ['me'] as const,
  profile: ['profile'] as const,
  mealSchedule: ['profile', 'meal-schedule'] as const,
  health: ['profile', 'health'] as const,
  allergies: ['profile', 'allergies'] as const,
  targets: ['targets'] as const,
  targetCurrent: ['targets', 'current'] as const,
  targetHistory: ['targets', 'history'] as const,
  ledger: ['ledger'] as const,
  ledgerFor: (date: string | 'today') => ['ledger', date] as const,
  logs: ['logs'] as const,
  logsFor: (date: string) => ['logs', date] as const,
  recommendations: ['recommendations'] as const,
  recommendationsFor: (params: object) => ['recommendations', params] as const,
  foods: (params: object) => ['foods', params] as const,
  food: (id: string) => ['food', id] as const,
  foodImage: (kind: string, id: string) => ['food-image', kind, id] as const,
  foodSafety: (id: string) => ['food', id, 'safety'] as const,
  water: ['water'] as const,
  waterFor: (date: string) => ['water', date] as const,
  metrics: ['metrics'] as const,
  analytics: ['analytics'] as const,
  analyticsFor: (range: string, end?: string) => ['analytics', range, end ?? 'latest'] as const,
  recipes: (params: object) => ['recipes', params] as const,
  recipe: (id: string, servings?: number) => ['recipe', id, servings ?? 'default'] as const,
  pantry: ['pantry'] as const,
  grocery: ['grocery'] as const,
  mealPlan: (weekStart: string) => ['meal-plan', weekStart] as const,
  providers: ['providers'] as const,
  providerSearch: (provider: string, q: string, period?: string | null) =>
    ['provider-search', provider, q, period ?? ''] as const,
  orders: ['orders'] as const,
  order: (id: string) => ['orders', id] as const,
  notifications: ['notifications'] as const,
  remindersDue: ['notifications', 'due'] as const,
  admin: (section: string, params?: object) => ['admin', section, params ?? {}] as const,
};

/** Logging or editing food changes the ledger, the log list and next-meal recommendations. */
export function invalidateAfterFoodLog(qc: QueryClient) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: qk.ledger }),
    qc.invalidateQueries({ queryKey: qk.logs }),
    qc.invalidateQueries({ queryKey: qk.recommendations }),
    qc.invalidateQueries({ queryKey: qk.analytics }),
  ]);
}

export function invalidateAfterWater(qc: QueryClient) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: qk.water }),
    qc.invalidateQueries({ queryKey: qk.ledger }),
    qc.invalidateQueries({ queryKey: qk.analytics }),
  ]);
}

/** Profile, allergy or health changes affect targets, safety and recommendations. */
export function invalidateAfterProfile(qc: QueryClient) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: qk.profile }),
    qc.invalidateQueries({ queryKey: qk.targets }),
    qc.invalidateQueries({ queryKey: qk.ledger }),
    qc.invalidateQueries({ queryKey: qk.recommendations }),
    qc.invalidateQueries({ queryKey: ['food'] }),
  ]);
}
