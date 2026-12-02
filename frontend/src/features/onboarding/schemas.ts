import { z } from 'zod';
import {
  ACTIVITY_LEVELS,
  ALLERGEN_CODES,
  ALLERGY_SEVERITIES,
  DIET_TYPES,
  GOALS,
  MEAL_PERIODS,
  type MealWindow,
  WORK_SCHEDULES,
} from '@/types/api';

/** Converts form strings to numbers; empty → undefined. */
const toNumber = (v: unknown) => {
  if (v === '' || v === null || v === undefined) return undefined;
  if (typeof v === 'number') return Number.isNaN(v) ? undefined : v;
  const n = Number(String(v).replace(',', '.'));
  return Number.isNaN(n) ? v : n;
};

export const requiredNumber = (msg: string, min: number, max: number, unit = '') =>
  z.preprocess(
    toNumber,
    z
      .number({ error: msg })
      .min(min, `Enter a value of at least ${min}${unit}`)
      .max(max, `Enter a value of at most ${max}${unit}`),
  );

export const optionalNumber = (min: number, max: number, unit = '') =>
  z.preprocess(
    toNumber,
    z
      .number({ error: 'Enter a number' })
      .min(min, `Enter a value of at least ${min}${unit}`)
      .max(max, `Enter a value of at most ${max}${unit}`)
      .optional(),
  );

const optionalEnum = <T extends readonly [string, ...string[]]>(values: T) =>
  z.preprocess((v) => (v === '' || v === null ? undefined : v), z.enum(values).optional());

export const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;

export function ageOn(birthDate: string, today = new Date()): number {
  const [y, m, d] = birthDate.split('-').map(Number);
  let age = today.getFullYear() - y;
  const md = today.getMonth() + 1 - m || today.getDate() - d;
  if (md < 0) age -= 1;
  return age;
}

// ---- Step 1: About you ----
export const aboutSchema = z.object({
  birth_date: z.string().superRefine((v, ctx) => {
    const fail = (message: string) => ctx.addIssue({ code: 'custom', message });
    if (!v) return fail('Enter your date of birth');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(v) || Number.isNaN(new Date(`${v}T00:00:00`).getTime()))
      return fail('Enter a valid date');
    if (new Date(`${v}T00:00:00`) >= new Date()) return fail('Date of birth must be in the past');
    const age = ageOn(v);
    if (age < 13) return fail('You need to be at least 13 to use this app');
    if (age > 110) return fail('Enter a valid date of birth');
  }),
  sex_for_calculation: optionalEnum(['male', 'female'] as const),
  height_cm: requiredNumber('Enter your height', 100, 250, ' cm'),
  weight_kg: requiredNumber('Enter your weight', 25, 300, ' kg'),
  target_weight_kg: optionalNumber(25, 300, ' kg'),
});
export type AboutInput = z.input<typeof aboutSchema>;
export type AboutValues = z.output<typeof aboutSchema>;

// ---- Step 2: Activity & goal ----
export const activitySchema = z.object({
  activity_level: z.enum(ACTIVITY_LEVELS, { error: 'Choose your activity level' }),
  exercise_days_per_week: optionalNumber(0, 7, ' days'),
  goal: z.enum(GOALS, { error: 'Choose a goal' }),
});
export type ActivityInput = z.input<typeof activitySchema>;
export type ActivityValues = z.output<typeof activitySchema>;

// ---- Step 3: Diet & foods ----
export const allergySchema = z.object({
  allergen_code: z.enum(ALLERGEN_CODES),
  severity: z.enum(ALLERGY_SEVERITIES),
  notes: z.string().max(200).nullable(),
});

export const dietSchema = z.object({
  diet_type: z.enum(DIET_TYPES, { error: 'Choose your diet type' }),
  cuisines: z.array(z.string()).max(12),
  liked_foods: z.array(z.string().max(60)).max(30),
  disliked_foods: z.array(z.string().max(60)).max(30),
  allergies: z.array(allergySchema).refine(
    (list) => new Set(list.map((a) => a.allergen_code)).size === list.length,
    'Each allergen can only be added once',
  ),
});
export type DietInput = z.input<typeof dietSchema>;
export type DietValues = z.output<typeof dietSchema>;

// ---- Step 4: Routine ----
export const mealWindowSchema = z
  .object({
    meal_period: z.enum(MEAL_PERIODS),
    start_time: z.string().regex(TIME_RE, 'Use HH:MM'),
    end_time: z.string().regex(TIME_RE, 'Use HH:MM'),
    enabled: z.boolean(),
  })
  .refine((w) => !w.enabled || w.start_time !== w.end_time, {
    path: ['end_time'],
    message: 'End time must differ from start time',
  });

export const mealWindowsSchema = z
  .array(mealWindowSchema)
  .refine((ws) => ws.some((w) => w.enabled), 'Turn on at least one meal window');

export const routineSchema = z.object({
  wake_time: z.string().regex(TIME_RE, 'Enter a wake-up time'),
  sleep_time: z.string().regex(TIME_RE, 'Enter a sleep time'),
  work_schedule: z.enum(WORK_SCHEDULES, { error: 'Choose your work schedule' }),
  meal_windows: mealWindowsSchema,
  can_cook: z.boolean(),
  cooking_time_minutes: optionalNumber(0, 240, ' minutes'),
  budget_per_day_inr: optionalNumber(0, 100000),
  city: z.string().trim().max(80).optional(),
  timezone: z.string().min(1, 'Choose your timezone'),
});
export type RoutineInput = z.input<typeof routineSchema>;
export type RoutineValues = z.output<typeof routineSchema>;

// ---- Step 5: Health (optional, consent-gated) ----
export interface HealthValues {
  consent: boolean;
  is_pregnant: boolean;
  eating_disorder_history: boolean;
  conditions: string;
  medications: string;
  clinician_instructions: string;
}

export function hasHealthData(v: Omit<HealthValues, 'consent'>): boolean {
  return (
    v.is_pregnant ||
    v.eating_disorder_history ||
    v.conditions.trim() !== '' ||
    v.medications.trim() !== '' ||
    v.clinician_instructions.trim() !== ''
  );
}

export const healthSchema = z
  .object({
    consent: z.boolean(),
    is_pregnant: z.boolean(),
    eating_disorder_history: z.boolean(),
    conditions: z.string().max(1000),
    medications: z.string().max(1000),
    clinician_instructions: z.string().max(2000),
  })
  .refine((v: HealthValues) => !hasHealthData(v) || v.consent, {
    path: ['consent'],
    message: 'Please give consent to save health information, or skip this step',
  });

export const DEFAULT_MEAL_WINDOWS: MealWindow[] = [
  { meal_period: 'breakfast', start_time: '07:30', end_time: '09:30', enabled: true },
  { meal_period: 'mid_morning', start_time: '10:30', end_time: '11:30', enabled: false },
  { meal_period: 'lunch', start_time: '12:30', end_time: '14:30', enabled: true },
  { meal_period: 'evening_snack', start_time: '16:30', end_time: '18:00', enabled: true },
  { meal_period: 'dinner', start_time: '19:30', end_time: '21:30', enabled: true },
  { meal_period: 'late_night', start_time: '22:30', end_time: '23:30', enabled: false },
];

/** Merge saved windows over defaults so every period appears once, in order. */
export function normaliseMealWindows(saved: MealWindow[] | undefined | null): MealWindow[] {
  const byPeriod = new Map((saved ?? []).map((w) => [w.meal_period, w]));
  return DEFAULT_MEAL_WINDOWS.map((d) => {
    const s = byPeriod.get(d.meal_period);
    return s ? { ...s, start_time: s.start_time.slice(0, 5), end_time: s.end_time.slice(0, 5) } : d;
  });
}

export const CUISINES = [
  'North Indian',
  'South Indian',
  'Punjabi',
  'Gujarati',
  'Maharashtrian',
  'Bengali',
  'Rajasthani',
  'Hyderabadi',
  'Kerala',
  'Indo-Chinese',
  'Continental',
  'Mediterranean',
];
