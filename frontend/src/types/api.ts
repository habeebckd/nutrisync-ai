/**
 * Types mirroring docs/API_CONTRACTS.md (v1, frozen). JSON is snake_case.
 *
 * Shapes the contract names but does not spell out field-by-field (FoodDetail,
 * SafetyResult, FoodLog, Recipe, PantryItem, ...) are derived from
 * docs/DATABASE_DESIGN.md and marked "inferred". UI code treats those
 * defensively (optional fields, null checks).
 */

// ---------- Shared ----------

export type Confidence = 'verified' | 'calculated' | 'estimated' | 'unknown';

export interface Nutrients {
  kcal: number | null;
  protein_g: number | null;
  carbs_g: number | null;
  fat_g: number | null;
  fibre_g: number | null;
}

export interface Paginated<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export type ErrorCode =
  | 'VALIDATION_ERROR'
  | 'UNAUTHORIZED'
  | 'FORBIDDEN'
  | 'NOT_FOUND'
  | 'CONFLICT'
  | 'RATE_LIMITED'
  | 'PROVIDER_CAPABILITY_UNSUPPORTED'
  | 'PROVIDER_UNAVAILABLE'
  | 'SAFETY_BLOCKED'
  | 'SUPERVISION_REQUIRED'
  | 'CONSENT_REQUIRED';

export interface ErrorEnvelope {
  error: {
    code: ErrorCode | string;
    message: string;
    details: Record<string, unknown> | null;
  };
}

// ---------- Health ----------

export interface HealthStatus {
  status: 'ok';
  version: string;
}

// ---------- Auth ----------

export type Role = 'user' | 'admin' | 'clinical_reviewer' | 'support';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  onboarding_completed: boolean;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: 'bearer';
  expires_in: number;
}

export type AuthResponse = TokenPair & { user: User };

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface PasswordResetConfirmRequest {
  token: string;
  new_password: string;
}

// ---------- Profile ----------

export const ACTIVITY_LEVELS = ['sedentary', 'light', 'moderate', 'active', 'very_active'] as const;
export type ActivityLevel = (typeof ACTIVITY_LEVELS)[number];

export const GOALS = ['maintain', 'healthy_eating', 'lose_weight', 'gain_muscle'] as const;
export type Goal = (typeof GOALS)[number];

export const DIET_TYPES = ['veg', 'vegan', 'egg', 'non_veg', 'jain'] as const;
export type DietType = (typeof DIET_TYPES)[number];

export const ALLERGEN_CODES = [
  'milk',
  'egg',
  'peanut',
  'tree_nut',
  'soy',
  'wheat_gluten',
  'fish',
  'shellfish',
  'sesame',
  'mustard',
  'celery',
  'lupin',
  'sulphite',
  'mollusc',
] as const;
export type AllergenCode = (typeof ALLERGEN_CODES)[number];

export const ALLERGY_SEVERITIES = ['allergy', 'intolerance', 'preference'] as const;
export type AllergySeverity = (typeof ALLERGY_SEVERITIES)[number];

export const MEAL_PERIODS = [
  'breakfast',
  'mid_morning',
  'lunch',
  'evening_snack',
  'dinner',
  'late_night',
] as const;
export type MealPeriod = (typeof MEAL_PERIODS)[number];

export const WORK_SCHEDULES = ['day', 'night', 'rotating', 'flexible'] as const;
export type WorkSchedule = (typeof WORK_SCHEDULES)[number];

export type SexForCalculation = 'male' | 'female';

/** Profile fields per DATABASE_DESIGN `profiles`; all nullable until set. */
export interface Profile {
  birth_date: string | null;
  sex_for_calculation: SexForCalculation | null;
  height_cm: number | null;
  weight_kg: number | null;
  target_weight_kg: number | null;
  activity_level: ActivityLevel | null;
  exercise_days_per_week: number | null;
  goal: Goal | null;
  diet_type: DietType | null;
  cuisines: string[] | null;
  liked_foods: string[] | null;
  disliked_foods: string[] | null;
  timezone: string | null;
  city: string | null;
  budget_per_day_inr: number | null;
  can_cook: boolean | null;
  cooking_time_minutes: number | null;
  wake_time: string | null;
  sleep_time: string | null;
  work_schedule: WorkSchedule | null;
  onboarding_step: number | null;
  onboarding_completed_at: string | null;
}

export type ProfilePatch = Partial<Omit<Profile, 'onboarding_completed_at'>>;

export interface MealWindow {
  meal_period: MealPeriod;
  start_time: string; // HH:MM
  end_time: string; // HH:MM
  enabled: boolean;
}

/** Inferred from `health_profiles`. Sensitive; never log. */
export interface HealthProfile {
  conditions: string | null;
  medications: string | null;
  clinician_instructions: string | null;
  is_pregnant: boolean | null;
  eating_disorder_history: boolean | null;
  requires_supervision: boolean;
  consent_given_at: string | null;
  consent_version?: string | null;
}

export interface HealthProfileUpdate {
  consent: boolean;
  conditions?: string | null;
  medications?: string | null;
  clinician_instructions?: string | null;
  is_pregnant?: boolean | null;
  eating_disorder_history?: boolean | null;
}

export interface Allergy {
  allergen_code: AllergenCode;
  severity: AllergySeverity;
  notes: string | null;
}

export interface CompleteOnboardingResponse {
  profile: Profile;
  target: NutritionTarget;
}

// ---------- Targets ----------

export interface NutritionTarget {
  id: string;
  version: number;
  formula: string;
  effective_from: string;
  bmr_kcal: number | null;
  tdee_kcal: number | null;
  energy_kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fibre_g: number;
  water_ml: number;
  restricted: boolean;
  restriction_reason: string | null;
  assumptions: string[];
  inputs: Record<string, unknown>;
}

export interface ProfessionalTargetRequest {
  energy_kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fibre_g: number;
  water_ml: number;
  note: string;
}

// ---------- Foods ----------

export interface ServingRef {
  unit: string;
  label: string;
  grams: number;
}

export interface FoodSummary {
  id: string;
  name: string;
  category: string | null;
  cuisine: string | null;
  diet_type: DietType | null;
  state: string | null;
  per_100g: Nutrients;
  confidence: Confidence;
  data_source: string | null;
  default_serving: ServingRef | null;
}

/** Inferred: FoodSummary + servings, aliases, allergens, ingredients, source. */
export interface FoodDetail extends FoodSummary {
  servings: (ServingRef & { id?: string })[];
  aliases: (string | { alias: string; language?: string | null; region?: string | null })[];
  allergens: { allergen_code: AllergenCode | string; presence: 'contains' | 'may_contain' }[];
  allergen_status?: 'declared' | 'unknown';
  ingredients: { ingredient_name: string; grams: number | null }[];
  source_ref?: string | null;
  verified_at?: string | null;
}

/** Safety evaluation for the current user. */
export interface SafetyResult {
  food_id?: string;
  verdict: 'ok' | 'warn' | 'exclude';
  escalate: boolean;
  reasons: string[];
  warnings: string[];
  requires_supervision?: boolean;
}

export interface BarcodeProduct {
  barcode: string;
  name: string;
  brand: string | null;
  per_100: Nutrients;
  confidence: Confidence;
  data_source: string;
  attribution: string;
  safety: SafetyResult;
}

// ---------- Logs & ledger ----------

export type LogStatus = 'draft' | 'confirmed';
export type LogSource = 'manual' | 'ai_text' | 'photo' | 'voice' | 'barcode' | 'order' | 'recipe';

/** Inferred from `food_logs`. */
export type FoodPlace = 'home' | 'shop' | 'restaurant';

export interface HealthAlert {
  kind: 'salt' | 'sugar' | 'fat' | 'energy';
  issue: string;
  risk: string;
  tip: string;
}

export interface FoodLog {
  id: string;
  food_id: string | null;
  custom_name: string | null;
  name?: string | null;
  meal_period: MealPeriod | null;
  consumed_at: string;
  local_date: string;
  quantity: number;
  unit: string;
  grams: number | null;
  consumed_fraction: number;
  source: LogSource;
  status: LogStatus;
  kcal: number | null;
  protein_g: number | null;
  carbs_g: number | null;
  fat_g: number | null;
  fibre_g: number | null;
  confidence: Confidence;
  place?: FoodPlace | null;
  /** Filled only in the reply to logging food. */
  health_alerts?: HealthAlert[];
}

export type LogInputSource = 'manual' | 'ai_text' | 'photo' | 'receipt' | 'voice' | 'barcode';

export interface CreateFoodLogRequest {
  food_id?: string;
  custom_name?: string;
  custom_nutrients?: Nutrients;
  meal_period?: MealPeriod;
  consumed_at?: string;
  quantity: number;
  unit: string;
  consumed_fraction?: number;
  status?: LogStatus;
  source?: LogInputSource;
  place?: FoodPlace;
}

export type UpdateFoodLogRequest = Partial<
  Pick<FoodLog, 'quantity' | 'unit' | 'consumed_fraction' | 'meal_period' | 'status'>
>;

/** Inferred draft returned by /logs/parse-text (not saved). */
export interface FoodLogDraft {
  food_id: string | null;
  name: string;
  quantity: number;
  unit: string;
  meal_period?: MealPeriod | null;
  grams?: number | null;
  nutrients?: Nutrients | null;
  confidence: Confidence;
  matched_text?: string;
  warnings?: string[];
}

export interface ParseImageRequest {
  image_base64: string;
  media_type: 'image/jpeg' | 'image/png' | 'image/webp';
  kind: 'meal' | 'receipt';
  consent: boolean;
}

export interface ParseTextResponse {
  drafts: FoodLogDraft[];
  unmatched: string[];
}

export interface DailyLedger {
  local_date: string;
  timezone: string;
  target: NutritionTarget;
  consumed: Nutrients;
  remaining: Nutrients;
  percent: Nutrients;
  water_ml: number;
  current_meal_period: MealPeriod | null;
  remaining_meal_periods: string[];
  /** Main meals whose time has passed today with nothing logged. */
  missed_meal_periods?: MealPeriod[];
  uncertainty: { estimated_share: number; unknown_items: number };
  guidance: string[];
  health_alerts?: HealthAlert[];
  logs_count: number;
}

// ---------- Recommendations ----------

export type RecommendationMode = 'order' | 'cook' | 'log';
export type Availability = 'available' | 'unknown' | 'unavailable';

export interface Recommendation {
  food_id: string | null;
  recipe_id: string | null;
  name: string;
  mode: RecommendationMode;
  serving: { label: string; grams: number | null };
  nutrients: Nutrients;
  confidence: Confidence;
  data_source: string | null;
  score: number;
  reasons: string[];
  warnings: string[];
  price_inr: number | null;
  provider: string | null;
  availability: Availability;
  is_mock: boolean;
  /** Inferred: provider menu item id when mode is "order". */
  external_item_id?: string | null;
}

export interface RecommendationResponse {
  meal_period: MealPeriod | null;
  remaining: Nutrients;
  supervision_notice: string | null;
  items: Recommendation[];
  excluded_count: number;
  weights: Record<string, number>;
}

// ---------- Water & body ----------

export interface WaterLog {
  id: string;
  amount_ml: number;
  logged_at: string;
  local_date: string;
}

export interface BodyMetric {
  id: string;
  recorded_at: string;
  weight_kg: number | null;
  steps: number | null;
  active_minutes: number | null;
}

export interface BodyMetricCreate {
  weight_kg?: number;
  steps?: number;
  active_minutes?: number;
  recorded_at?: string;
}

// ---------- Analytics ----------

export interface AnalyticsDay {
  local_date: string;
  consumed: Nutrients;
  target_kcal: number | null;
  water_ml: number;
  logs: number;
}

export interface AnalyticsSummary {
  days: AnalyticsDay[];
  averages: Nutrients;
  food_diversity: number;
  home_vs_ordered: { home: number; ordered: number; bought?: number; other: number };
  protein_trend: unknown;
  fibre_trend: unknown;
}

// ---------- Recipes, pantry, grocery, plan (inferred) ----------

export interface FoodImageResult {
  image: { url: string; source_url: string; author: string; licence: string } | null;
  /** The photo shows a similar food, not this one. */
  similar?: boolean;
  /** The search was busy; ask again later. */
  retry: boolean;
}

export interface RecipeSummary {
  id: string;
  title: string;
  cuisine: string | null;
  diet_type: DietType | null;
  servings: number;
  prep_minutes: number | null;
  cook_minutes: number | null;
  nutrients_per_serving?: Nutrients | null;
  confidence?: Confidence;
  pantry_match?: number | null;
}

export interface RecipeIngredient {
  food_id: string | null;
  name: string;
  grams: number | null;
  note: string | null;
  in_pantry?: boolean;
}

export interface RecipeDetail extends RecipeSummary {
  equipment: string[];
  steps: string[];
  ingredients: RecipeIngredient[];
  nutrients_per_serving: Nutrients | null;
  confidence: Confidence;
}

export interface PantryItem {
  id: string;
  food_id: string | null;
  name: string;
  quantity: number | null;
  unit: string | null;
  expires_on: string | null;
}

export type PantryItemInput = Omit<PantryItem, 'id'>;

export interface GroceryItem {
  id: string;
  name: string;
  quantity: number | null;
  unit: string | null;
  checked: boolean;
}

export interface GroceryList {
  id: string;
  title: string;
  created_at: string;
  items: GroceryItem[];
}

export interface MealPlanItem {
  id: string;
  date: string;
  meal_period: MealPeriod;
  recipe_id: string | null;
  food_id: string | null;
  name?: string | null;
  servings: number;
}

export interface MealPlan {
  id: string;
  week_start: string;
  items: MealPlanItem[];
}

// ---------- Providers & orders ----------

export interface ProviderInfo {
  provider: string;
  display_name: string;
  enabled: boolean;
  is_mock: boolean;
  capabilities: Record<string, boolean>;
  connected: boolean;
}

/** Inferred provider menu item from /providers/{provider}/search. */
export interface ProviderMenuItem {
  external_item_id: string;
  name: string;
  restaurant?: string | null;
  price_inr: number | null;
  nutrients: Nutrients;
  confidence: Confidence;
  availability?: Availability;
  is_mock: boolean;
}

export type OrderStatus = 'draft' | 'awaiting_confirmation' | 'placed' | 'failed' | 'delivered';

export interface OrderItem {
  external_item_id: string;
  name: string;
  quantity: number;
  price_inr: number | null;
}

export interface Order {
  id: string;
  provider: string;
  external_order_id: string | null;
  status: OrderStatus;
  items: OrderItem[];
  delivery_address_label: string;
  total_inr: number | null;
  payment_method: string | null;
  payment_methods_available?: string[];
  is_mock: boolean;
  confirmed_at: string | null;
  created_at: string;
}

export interface OrderDraftRequest {
  provider: string;
  items: { external_item_id: string; quantity: number }[];
  delivery_address_label: string;
}

export interface OrderConfirmRequest {
  confirm_items: true;
  confirm_address: true;
  confirm_total_inr: number;
  confirm_payment_method: string;
}

export interface LogConsumptionRequest {
  items: { external_item_id: string; consumed_fraction: number }[];
}

// ---------- Assistant ----------

export type ProposedActionType = 'create_food_log' | 'update_profile' | 'place_order';

export interface ProposedAction {
  type: ProposedActionType;
  payload: Record<string, unknown>;
  requires_confirmation: true;
  label?: string | null;
}

export interface ChatRequest {
  message: string;
  conversation_id?: string;
}

export interface ChatResponse {
  conversation_id: string;
  reply: string;
  tool_calls: { name: string; summary: string }[];
  proposed_actions: ProposedAction[];
}

// ---------- Notifications & privacy ----------

/** Inferred from `notification_preferences`. */
export interface NotificationPreferences {
  meal_reminders: boolean;
  water_reminders: boolean;
  daily_summary: boolean;
  quiet_start: string | null;
  quiet_end: string | null;
  max_per_day: number;
}

export interface Reminder {
  id: string;
  kind: 'meal' | 'water' | 'summary';
  title: string;
  body: string;
  link: string;
}

export interface DueReminders {
  max_per_day: number;
  items: Reminder[];
}

// ---------- Admin (inferred) ----------

export interface AdminFood {
  id: string;
  name: string;
  category: string | null;
  cuisine: string | null;
  diet_type: DietType | null;
  confidence: Confidence;
  data_source: string | null;
  is_active: boolean;
  kcal_100g?: number | null;
  protein_100g?: number | null;
  carbs_100g?: number | null;
  fat_100g?: number | null;
  fibre_100g?: number | null;
}

export type AdminFoodInput = Partial<Omit<AdminFood, 'id'>> & { name: string; diet_type: DietType };

export interface SafetyRule {
  id: string;
  rule_type: 'food_medication' | 'condition' | 'escalation';
  trigger: Record<string, unknown>;
  effect: 'exclude' | 'warn' | 'escalate';
  message: string;
  source: string | null;
  verified_at: string | null;
  version: number;
  status: 'draft' | 'approved' | 'retired';
  approved_by: string | null;
  approved_at: string | null;
}

export type SafetyRuleInput = Pick<SafetyRule, 'rule_type' | 'trigger' | 'effect' | 'message' | 'source'>;

export interface FeatureFlag {
  key: string;
  enabled: boolean;
  description: string | null;
  updated_at?: string | null;
}

export interface AuditLog {
  id: string;
  actor_user_id: string | null;
  action: string;
  entity: string;
  entity_id: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface AiUsageRow {
  id: string;
  user_id: string | null;
  provider: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number | null;
  tool_calls: number | null;
  created_at: string;
}

export type AdminStats = Record<string, number>;
