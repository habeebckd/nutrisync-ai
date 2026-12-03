import { noteHealth } from '@/stores/healthAlert';
import { withAllergyConfirm } from '@/stores/allergyConfirm';
import { api } from './client';
import type {
  AdminFood,
  AdminFoodInput,
  AdminStats,
  AiUsageRow,
  Allergy,
  AnalyticsSummary,
  AuditLog,
  AuthResponse,
  BarcodeProduct,
  BodyMetric,
  BodyMetricCreate,
  ChatRequest,
  ChatResponse,
  CompleteOnboardingResponse,
  CreateFoodLogRequest,
  DailyLedger,
  DueReminders,
  FeatureFlag,
  FoodDetail,
  FoodImageResult,
  FoodLog,
  FoodSummary,
  GroceryList,
  HealthProfile,
  HealthProfileUpdate,
  LogConsumptionRequest,
  LoginRequest,
  MealPeriod,
  MealPlan,
  MealWindow,
  NotificationPreferences,
  Nutrients,
  NutritionTarget,
  Order,
  OrderConfirmRequest,
  OrderDraftRequest,
  Paginated,
  ParseImageRequest,
  ParseTextResponse,
  PantryItem,
  PantryItemInput,
  PasswordResetConfirmRequest,
  ProfessionalTargetRequest,
  Profile,
  ProfilePatch,
  ProviderInfo,
  ProviderMenuItem,
  RecipeDetail,
  RecipeSummary,
  RecommendationMode,
  RecommendationResponse,
  RegisterRequest,
  SafetyResult,
  SafetyRule,
  SafetyRuleInput,
  TokenPair,
  UpdateFoodLogRequest,
  User,
  WaterLog,
} from '@/types/api';

/** Lists may be returned bare or paginated; normalise to an array. */
export function asList<T>(data: T[] | Paginated<T> | null | undefined): T[] {
  if (!data) return [];
  return Array.isArray(data) ? data : (data.items ?? []);
}

/** The API nests a log's nutrients; the UI reads them flat. */
type WireFoodLog = FoodLog & { nutrients?: Nutrients };
const toLog = (l: WireFoodLog): FoodLog => (l.nutrients ? { ...l, ...l.nutrients } : l);
/** For food that was just logged: also shows its health alert. */
const toNewLog = (l: WireFoodLog): FoodLog => {
  const log = toLog(l);
  noteHealth(log);
  return log;
};

/** The API calls an order line's price `unit_price_inr`. */
type WireOrder = Omit<Order, 'items'> & { items: (Order['items'][number] & { unit_price_inr?: number | null })[] };
const toOrder = (o: WireOrder): Order => ({
  ...o,
  items: (o.items ?? []).map((i) => ({ ...i, price_inr: i.unit_price_inr ?? i.price_inr ?? null })),
});

/** The API stores the onboarding step as text. */
type WireProfile = Omit<Profile, 'onboarding_step'> & { onboarding_step: string | number | null };
const toProfile = (p: WireProfile): Profile => {
  const step = p.onboarding_step == null ? NaN : Number(p.onboarding_step);
  return { ...p, onboarding_step: Number.isFinite(step) ? step : null };
};

export const authApi = {
  register: (body: RegisterRequest) => api<AuthResponse>('/auth/register', { method: 'POST', body, auth: false }),
  login: (body: LoginRequest) => api<AuthResponse>('/auth/login', { method: 'POST', body, auth: false }),
  refresh: (refresh_token: string) =>
    api<TokenPair>('/auth/refresh', { method: 'POST', body: { refresh_token }, auth: false }),
  logout: (refresh_token: string) =>
    api<void>('/auth/logout', { method: 'POST', body: { refresh_token }, auth: false }),
  requestPasswordReset: (email: string) =>
    api<void>('/auth/password-reset/request', { method: 'POST', body: { email }, auth: false }),
  confirmPasswordReset: (body: PasswordResetConfirmRequest) =>
    api<void>('/auth/password-reset/confirm', { method: 'POST', body, auth: false }),
  me: () => api<User>('/auth/me'),
};

export const profileApi = {
  get: () => api<WireProfile>('/profile').then(toProfile),
  patch: ({ onboarding_step, ...rest }: ProfilePatch) =>
    api<WireProfile | undefined>('/profile', {
      method: 'PATCH',
      body: onboarding_step == null ? rest : { ...rest, onboarding_step: String(onboarding_step) },
    }).then((p) => (p ? toProfile(p) : undefined)),
  completeOnboarding: () => api<CompleteOnboardingResponse>('/profile/complete-onboarding', { method: 'POST' }),
  getMealSchedule: () => api<MealWindow[]>('/profile/meal-schedule'),
  putMealSchedule: (windows: MealWindow[]) =>
    api<MealWindow[]>('/profile/meal-schedule', { method: 'PUT', body: windows }),
  getHealth: () => api<HealthProfile>('/profile/health'),
  putHealth: (body: HealthProfileUpdate) => api<HealthProfile>('/profile/health', { method: 'PUT', body }),
  deleteHealth: () => api<void>('/profile/health', { method: 'DELETE' }),
  getAllergies: () => api<Allergy[]>('/profile/allergies'),
  putAllergies: (allergies: Allergy[]) => api<Allergy[]>('/profile/allergies', { method: 'PUT', body: allergies }),
};

export const targetsApi = {
  current: () => api<NutritionTarget>('/targets/current'),
  history: () => api<NutritionTarget[]>('/targets/history'),
  recalculate: () => api<NutritionTarget>('/targets/recalculate', { method: 'POST' }),
  professional: (body: ProfessionalTargetRequest) =>
    api<NutritionTarget>('/targets/professional', { method: 'POST', body }),
};

export interface FoodSearchParams {
  q?: string;
  diet_type?: string;
  category?: string;
  page?: number;
  page_size?: number;
}

export const foodsApi = {
  image: (kind: 'foods' | 'recipes', id: string) => api<FoodImageResult>(`/${kind}/${encodeURIComponent(id)}/image`),
  search: (params: FoodSearchParams) => api<Paginated<FoodSummary>>('/foods', { query: { ...params } }),
  get: (id: string) => api<FoodDetail>(`/foods/${encodeURIComponent(id)}`),
  barcode: (code: string) => api<BarcodeProduct>(`/foods/barcode/${encodeURIComponent(code)}`),
  safety: (id: string) => api<SafetyResult>(`/foods/${encodeURIComponent(id)}/safety`),
};

const ackQuery = (ack: boolean) => ({ acknowledge_allergens: ack || undefined });

export const logsApi = {
  list: (date?: string) => api<WireFoodLog[] | Paginated<WireFoodLog>>('/logs', { query: { date } }).then((d) => asList(d).map(toLog)),
  create: (body: CreateFoodLogRequest, { acknowledged = false } = {}) =>
    withAllergyConfirm((ack) =>
      api<WireFoodLog>('/logs', { method: 'POST', body, query: ackQuery(ack || acknowledged) }),
    ).then(toNewLog),
  update: (id: string, body: UpdateFoodLogRequest) =>
    withAllergyConfirm((ack) =>
      api<WireFoodLog>(`/logs/${encodeURIComponent(id)}`, { method: 'PATCH', body, query: ackQuery(ack) }),
    ).then(toLog),
  remove: (id: string) => api<void>(`/logs/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  confirm: (id: string) =>
    withAllergyConfirm((ack) =>
      api<WireFoodLog>(`/logs/${encodeURIComponent(id)}/confirm`, { method: 'POST', query: ackQuery(ack) }),
    ).then(toNewLog),
  repeat: (source_date: string, meal_period: MealPeriod) =>
    withAllergyConfirm((ack) =>
      api<FoodLog[]>('/logs/repeat', { method: 'POST', body: { source_date, meal_period }, query: ackQuery(ack) }),
    ).then((logs) => {
      logs?.forEach(noteHealth);
      return logs;
    }),
  imageStatus: () => api<{ available: boolean }>('/logs/parse-image'),
  parseImage: (body: ParseImageRequest) => api<ParseTextResponse>('/logs/parse-image', { method: 'POST', body }),
  parseText: (text: string) => api<ParseTextResponse>('/logs/parse-text', { method: 'POST', body: { text } }),
};

export const ledgerApi = {
  today: () => api<DailyLedger>('/ledger/today'),
  forDate: (date: string) => api<DailyLedger>('/ledger', { query: { date } }),
};

export interface RecommendationParams {
  meal_period?: MealPeriod | null;
  mode?: 'all' | RecommendationMode;
  limit?: number;
}

export const recommendationsApi = {
  get: (params: RecommendationParams = {}) =>
    api<RecommendationResponse>('/recommendations', {
      query: { meal_period: params.meal_period ?? undefined, mode: params.mode ?? 'all', limit: params.limit ?? 5 },
    }),
};

export const waterApi = {
  list: (date?: string) => api<WaterLog[] | Paginated<WaterLog>>('/water', { query: { date } }).then(asList),
  add: (amount_ml: number) => api<WaterLog>('/water', { method: 'POST', body: { amount_ml } }),
  remove: (id: string) => api<void>(`/water/${encodeURIComponent(id)}`, { method: 'DELETE' }),
};

export const metricsApi = {
  list: () => api<BodyMetric[] | Paginated<BodyMetric>>('/metrics/body').then(asList),
  add: (body: BodyMetricCreate) => api<BodyMetric>('/metrics/body', { method: 'POST', body }),
};

export const analyticsApi = {
  summary: (range: 'week' | 'month', end?: string) =>
    api<AnalyticsSummary>('/analytics/summary', { query: { range, end } }),
};

export interface RecipeSearchParams {
  q?: string;
  diet_type?: string;
  max_minutes?: number;
  use_pantry?: boolean;
}

export const recipesApi = {
  list: (params: RecipeSearchParams) =>
    api<RecipeSummary[] | Paginated<RecipeSummary>>('/recipes', { query: { ...params } }).then(asList),
  get: (id: string, servings?: number) =>
    api<RecipeDetail>(`/recipes/${encodeURIComponent(id)}`, { query: { servings } }),
  log: (id: string) =>
    withAllergyConfirm((ack) =>
      api<WireFoodLog>(`/recipes/${encodeURIComponent(id)}/log`, { method: 'POST', body: { servings: 1 }, query: ackQuery(ack) }),
    ).then(toNewLog),
};

export const pantryApi = {
  list: () => api<PantryItem[] | Paginated<PantryItem>>('/pantry').then(asList),
  create: (body: PantryItemInput) => api<PantryItem>('/pantry', { method: 'POST', body }),
  update: (id: string, body: Partial<PantryItemInput>) =>
    api<PantryItem>(`/pantry/${encodeURIComponent(id)}`, { method: 'PATCH', body }),
  remove: (id: string) => api<void>(`/pantry/${encodeURIComponent(id)}`, { method: 'DELETE' }),
};

export const groceryApi = {
  list: () => api<GroceryList[] | Paginated<GroceryList>>('/grocery-lists').then(asList),
  create: (body: { title: string; items?: { name: string; quantity?: number | null; unit?: string | null }[] }) =>
    api<GroceryList>('/grocery-lists', { method: 'POST', body }),
  fromRecipe: (recipeId: string, servings?: number) =>
    api<GroceryList>(`/grocery-lists/from-recipe/${encodeURIComponent(recipeId)}`, {
      method: 'POST',
      body: servings ? { servings } : undefined,
    }),
  updateItem: (listId: string, itemId: string, body: { checked?: boolean; quantity?: number | null }) =>
    api<unknown>(`/grocery-lists/${encodeURIComponent(listId)}/items/${encodeURIComponent(itemId)}`, {
      method: 'PATCH',
      body,
    }),
  removeItem: (listId: string, itemId: string) =>
    api<void>(`/grocery-lists/${encodeURIComponent(listId)}/items/${encodeURIComponent(itemId)}`, {
      method: 'DELETE',
    }),
};

export const mealPlansApi = {
  get: (week_start: string) =>
    api<MealPlan | MealPlan[] | null>('/meal-plans', { query: { week_start } }).then((d) =>
      Array.isArray(d) ? (d[0] ?? null) : (d ?? null),
    ),
  generate: (week_start: string) => api<MealPlan>('/meal-plans', { method: 'POST', body: { week_start } }),
};

export const providersApi = {
  list: () => api<ProviderInfo[]>('/providers'),
  search: (provider: string, q: string, meal_period?: MealPeriod | null) =>
    api<ProviderMenuItem[] | Paginated<ProviderMenuItem>>(`/providers/${encodeURIComponent(provider)}/search`, {
      query: { q, meal_period: meal_period ?? undefined },
    }).then(asList),
};

export const ordersApi = {
  draft: (body: OrderDraftRequest) => api<WireOrder>('/orders/draft', { method: 'POST', body }).then(toOrder),
  confirm: (id: string, body: OrderConfirmRequest, idempotencyKey: string) =>
    api<WireOrder>(`/orders/${encodeURIComponent(id)}/confirm`, {
      method: 'POST',
      body,
      headers: { 'Idempotency-Key': idempotencyKey },
    }).then(toOrder),
  list: () => api<WireOrder[] | Paginated<WireOrder>>('/orders').then((d) => asList(d).map(toOrder)),
  get: (id: string) => api<WireOrder>(`/orders/${encodeURIComponent(id)}`).then(toOrder),
  logConsumption: (id: string, body: LogConsumptionRequest) =>
    api<FoodLog[]>(`/orders/${encodeURIComponent(id)}/log-consumption`, { method: 'POST', body }),
};

export const assistantApi = {
  chat: (body: ChatRequest) => api<ChatResponse>('/assistant/chat', { method: 'POST', body }),
};

export const notificationsApi = {
  due: () => api<DueReminders>('/notifications/due'),
  push: () => api<{ available: boolean; public_key: string | null }>('/notifications/push'),
  pushAdd: (body: { endpoint: string; keys: { p256dh: string; auth: string } }) =>
    api<void>('/notifications/push', { method: 'POST', body }),
  pushRemove: (endpoint: string) => api<void>('/notifications/push', { method: 'DELETE', body: { endpoint } }),
  get: () => api<NotificationPreferences>('/notifications/preferences'),
  put: (body: NotificationPreferences) =>
    api<NotificationPreferences>('/notifications/preferences', { method: 'PUT', body }),
};

export const privacyApi = {
  export: () => api<unknown>('/privacy/export'),
  deleteAccount: () => api<void>('/privacy/account', { method: 'DELETE', body: { confirm: 'DELETE' } }),
};

export const adminApi = {
  foods: (q?: string) => api<AdminFood[] | Paginated<AdminFood>>('/admin/foods', { query: { q } }).then(asList),
  createFood: (body: AdminFoodInput) => api<AdminFood>('/admin/foods', { method: 'POST', body }),
  updateFood: (id: string, body: Partial<AdminFoodInput>) =>
    api<AdminFood>('/admin/foods', { method: 'PATCH', body: { id, ...body } }),
  safetyRules: () => api<SafetyRule[] | Paginated<SafetyRule>>('/admin/safety-rules').then(asList),
  createSafetyRule: (body: SafetyRuleInput) => api<SafetyRule>('/admin/safety-rules', { method: 'POST', body }),
  approveSafetyRule: (id: string) =>
    api<SafetyRule>(`/admin/safety-rules/${encodeURIComponent(id)}/approve`, { method: 'POST' }),
  featureFlags: () => api<FeatureFlag[]>('/admin/feature-flags'),
  putFeatureFlags: (flags: Pick<FeatureFlag, 'key' | 'enabled'>[]) =>
    api<FeatureFlag[]>('/admin/feature-flags', { method: 'PUT', body: flags }),
  auditLogs: (page = 1) =>
    api<AuditLog[] | Paginated<AuditLog>>('/admin/audit-logs', { query: { page, page_size: 50 } }).then(asList),
  aiUsage: () => api<AiUsageRow[] | Paginated<AiUsageRow>>('/admin/ai-usage').then(asList),
  stats: () => api<AdminStats>('/admin/stats'),
};
