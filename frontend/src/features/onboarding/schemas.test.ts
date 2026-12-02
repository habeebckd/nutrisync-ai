import { describe, expect, it } from 'vitest';
import {
  aboutSchema,
  ageOn,
  DEFAULT_MEAL_WINDOWS,
  dietSchema,
  healthSchema,
  mealWindowsSchema,
  normaliseMealWindows,
  routineSchema,
} from './schemas';

describe('onboarding schemas', () => {
  it('computes age correctly around birthdays', () => {
    const today = new Date(2026, 11, 2); // 2 Dec 2026
    expect(ageOn('2000-12-02', today)).toBe(26);
    expect(ageOn('2000-12-03', today)).toBe(25);
    expect(ageOn('2000-11-30', today)).toBe(26);
  });

  it('coerces numeric strings and validates ranges in About you', () => {
    const ok = aboutSchema.safeParse({ birth_date: '1995-04-10', sex_for_calculation: '', height_cm: '165', weight_kg: '62.5', target_weight_kg: '' });
    expect(ok.success).toBe(true);
    expect(ok.data).toMatchObject({ height_cm: 165, weight_kg: 62.5, target_weight_kg: undefined, sex_for_calculation: undefined });

    const bad = aboutSchema.safeParse({ birth_date: '', height_cm: '20', weight_kg: '', target_weight_kg: '' });
    expect(bad.success).toBe(false);
    const byPath = Object.fromEntries(bad.error!.issues.map((i) => [i.path.join('.'), i.message]));
    expect(byPath.birth_date).toBe('Enter your date of birth');
    expect(byPath.height_cm).toBe('Enter a value of at least 100 cm');
    expect(byPath.weight_kg).toBe('Enter your weight');
  });

  it('rejects future birth dates and under-13s', () => {
    const future = aboutSchema.safeParse({ birth_date: '2999-01-01', height_cm: 160, weight_kg: 60 });
    expect(future.success).toBe(false);
    const young = new Date();
    young.setFullYear(young.getFullYear() - 10);
    const tooYoung = aboutSchema.safeParse({ birth_date: young.toISOString().slice(0, 10), height_cm: 140, weight_kg: 35 });
    expect(tooYoung.success).toBe(false);
  });

  it('rejects duplicate allergens and accepts contract codes', () => {
    const base = { diet_type: 'veg', cuisines: [], liked_foods: [], disliked_foods: [] };
    expect(
      dietSchema.safeParse({ ...base, allergies: [{ allergen_code: 'peanut', severity: 'allergy', notes: null }] }).success,
    ).toBe(true);
    expect(
      dietSchema.safeParse({
        ...base,
        allergies: [
          { allergen_code: 'peanut', severity: 'allergy', notes: null },
          { allergen_code: 'peanut', severity: 'intolerance', notes: null },
        ],
      }).success,
    ).toBe(false);
    expect(dietSchema.safeParse({ ...base, allergies: [{ allergen_code: 'gluten', severity: 'allergy', notes: null }] }).success).toBe(
      false,
    );
  });

  it('requires at least one enabled meal window and distinct times', () => {
    expect(mealWindowsSchema.safeParse(DEFAULT_MEAL_WINDOWS).success).toBe(true);
    expect(mealWindowsSchema.safeParse(DEFAULT_MEAL_WINDOWS.map((w) => ({ ...w, enabled: false }))).success).toBe(false);
    const same = DEFAULT_MEAL_WINDOWS.map((w, i) => (i === 0 ? { ...w, end_time: w.start_time } : w));
    const r = mealWindowsSchema.safeParse(same);
    expect(r.success).toBe(false);
    expect(r.error!.issues[0].path).toEqual([0, 'end_time']);
  });

  it('allows windows that cross midnight', () => {
    const late = DEFAULT_MEAL_WINDOWS.map((w) =>
      w.meal_period === 'late_night' ? { ...w, start_time: '23:30', end_time: '00:30', enabled: true } : w,
    );
    expect(mealWindowsSchema.safeParse(late).success).toBe(true);
  });

  it('validates the routine step', () => {
    const r = routineSchema.safeParse({
      wake_time: '7am',
      sleep_time: '23:00',
      work_schedule: '',
      meal_windows: DEFAULT_MEAL_WINDOWS,
      can_cook: true,
      cooking_time_minutes: '',
      budget_per_day_inr: '400',
      city: 'Pune',
      timezone: 'Asia/Kolkata',
    });
    expect(r.success).toBe(false);
    const paths = r.error!.issues.map((i) => i.path[0]);
    expect(paths).toEqual(expect.arrayContaining(['wake_time', 'work_schedule']));
  });

  it('normalises saved meal windows over defaults', () => {
    const merged = normaliseMealWindows([{ meal_period: 'lunch', start_time: '13:00:00', end_time: '14:00:00', enabled: true }]);
    expect(merged).toHaveLength(6);
    expect(merged.find((w) => w.meal_period === 'lunch')).toMatchObject({ start_time: '13:00', end_time: '14:00' });
  });

  it('requires consent only when health details are entered', () => {
    const empty = { consent: false, is_pregnant: false, eating_disorder_history: false, conditions: '', medications: '', clinician_instructions: '' };
    expect(healthSchema.safeParse(empty).success).toBe(true);
    const withData = healthSchema.safeParse({ ...empty, conditions: 'hypertension' });
    expect(withData.success).toBe(false);
    expect(withData.error!.issues[0].path).toEqual(['consent']);
    expect(healthSchema.safeParse({ ...empty, conditions: 'hypertension', consent: true }).success).toBe(true);
  });
});
