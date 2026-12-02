import type { DailyLedger, FoodDetail, Order, Recommendation, RecommendationResponse } from '@/types/api';
import { testTarget } from './utils';

export const ledgerFixture = (over: Partial<DailyLedger> = {}): DailyLedger => ({
  local_date: '2026-12-02',
  timezone: 'Asia/Kolkata',
  target: testTarget(),
  consumed: { kcal: 760, protein_g: 30, carbs_g: 100, fat_g: 25, fibre_g: 10 },
  remaining: { kcal: 1140, protein_g: 50, carbs_g: 140, fat_g: 35, fibre_g: 20 },
  percent: { kcal: 40, protein_g: 37.5, carbs_g: 41.7, fat_g: 41.7, fibre_g: 33.3 },
  water_ml: 750,
  current_meal_period: 'lunch',
  remaining_meal_periods: ['lunch', 'evening_snack', 'dinner'],
  uncertainty: { estimated_share: 0.4, unknown_items: 1 },
  guidance: ['A protein-rich lunch would help you reach your target.'],
  logs_count: 3,
  ...over,
});

export const recFixture = (over: Partial<Recommendation> = {}): Recommendation => ({
  food_id: 'f-rajma',
  recipe_id: null,
  name: 'Rajma chawal',
  mode: 'log',
  serving: { label: '1 plate', grams: 350 },
  nutrients: { kcal: 520, protein_g: 19, carbs_g: 80, fat_g: 10, fibre_g: 12 },
  confidence: 'estimated',
  data_source: 'seed',
  score: 0.9,
  reasons: ['Good protein and fibre for what you still need'],
  warnings: [],
  price_inr: null,
  provider: null,
  availability: 'unknown',
  is_mock: false,
  ...over,
});

export const recResponse = (items: Recommendation[], over: Partial<RecommendationResponse> = {}): RecommendationResponse => ({
  meal_period: 'lunch',
  remaining: ledgerFixture().remaining,
  supervision_notice: null,
  items,
  excluded_count: 0,
  weights: {},
  ...over,
});

export const foodDetailFixture = (over: Partial<FoodDetail> = {}): FoodDetail => ({
  id: 'f-dal',
  name: 'Dal tadka',
  category: 'dal',
  cuisine: 'North Indian',
  diet_type: 'veg',
  state: 'cooked',
  per_100g: { kcal: 120, protein_g: 6, carbs_g: 15, fat_g: 4, fibre_g: 3 },
  confidence: 'estimated',
  data_source: 'seed',
  default_serving: { unit: 'katori', label: '1 katori', grams: 150 },
  servings: [{ unit: 'katori', label: '1 katori', grams: 150 }],
  aliases: ['dal fry'],
  allergens: [],
  allergen_status: 'declared',
  ingredients: [],
  ...over,
});

export const orderFixture = (over: Partial<Order> = {}): Order => ({
  id: 'o1',
  provider: 'swiggy_mock',
  external_order_id: null,
  status: 'awaiting_confirmation',
  items: [{ external_item_id: 'm1', name: 'Paneer tikka bowl', quantity: 2, price_inr: 249 }],
  delivery_address_label: 'Home',
  total_inr: 538,
  payment_method: 'cash_on_delivery',
  is_mock: true,
  confirmed_at: null,
  created_at: '2026-12-02T12:00:00+05:30',
  ...over,
});
