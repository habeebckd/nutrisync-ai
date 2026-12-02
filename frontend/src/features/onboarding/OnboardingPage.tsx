import { useQueries, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import { ErrorState, FullPageSpinner } from '@/components/feedback/states';
import { BrandLogo } from '@/components/layout/BrandLogo';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/misc';
import { useLogout } from '@/features/auth/hooks';
import { ApiError, errorMessage } from '@/lib/api/client';
import { profileApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { clamp, detectTimezone, label } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';
import type { Allergy, MealWindow, Profile, ProfilePatch } from '@/types/api';
import { type HealthValues, hasHealthData, normaliseMealWindows } from './schemas';
import { AboutStep } from './steps/AboutStep';
import { ActivityStep } from './steps/ActivityStep';
import { DietStep } from './steps/DietStep';
import { HealthStep } from './steps/HealthStep';
import { RoutineStep } from './steps/RoutineStep';

export const STEP_TITLES = ['About you', 'Activity & goal', 'Diet & foods', 'Routine', 'Health'] as const;
const TOTAL = STEP_TITLES.length;

const STEP_FOR_FIELD: Record<string, number> = {
  birth_date: 1,
  height_cm: 1,
  weight_kg: 1,
  activity_level: 2,
  goal: 2,
  diet_type: 3,
  timezone: 4,
};

/** Normalise nullish strings from the form into the PATCH body. */
const orNull = <T,>(v: T | undefined | ''): T | null => (v === undefined || v === '' ? null : v);

export default function OnboardingPage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const logout = useLogout();
  const user = useAuthStore((s) => s.user);
  const setUser = useAuthStore((s) => s.setUser);
  const headingRef = useRef<HTMLDivElement>(null);

  const [profileQ, scheduleQ, allergiesQ] = useQueries({
    queries: [
      { queryKey: qk.profile, queryFn: profileApi.get },
      { queryKey: qk.mealSchedule, queryFn: profileApi.getMealSchedule },
      { queryKey: qk.allergies, queryFn: profileApi.getAllergies },
    ],
  });

  const [step, setStep] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Resume from the saved step once the profile loads.
  useEffect(() => {
    if (step === null && profileQ.data) setStep(clamp(profileQ.data.onboarding_step ?? 1, 1, TOTAL));
  }, [profileQ.data, step]);

  // Move focus to the step heading for screen-reader and keyboard users.
  useEffect(() => {
    headingRef.current?.querySelector('h1')?.focus();
  }, [step]);

  useEffect(() => {
    if (user?.onboarding_completed) navigate('/app', { replace: true });
  }, [user, navigate]);

  if (!profileQ.data || scheduleQ.isPending || allergiesQ.isPending || step === null) {
    if (profileQ.isError) {
      return (
        <div className="mx-auto max-w-md p-6">
          <ErrorState error={profileQ.error} onRetry={() => void profileQ.refetch()} />
        </div>
      );
    }
    return <FullPageSpinner label="Loading your profile" />;
  }

  const profile: Profile = profileQ.data;
  // Missing schedule/allergies are non-fatal: fall back to defaults.
  const mealWindows: MealWindow[] = normaliseMealWindows(scheduleQ.data);
  const allergies: Allergy[] = allergiesQ.data ?? [];

  async function run(fn: () => Promise<void>) {
    setSaving(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setSaving(false);
    }
  }

  async function saveProfile(patch: ProfilePatch, nextStep: number) {
    const updated = await profileApi.patch({ ...patch, onboarding_step: nextStep });
    if (updated && typeof updated === 'object') qc.setQueryData(qk.profile, { ...profile, ...updated });
    else await qc.invalidateQueries({ queryKey: qk.profile });
  }

  const advance = (to: number) => {
    setStep(to);
    window.scrollTo?.({ top: 0 });
  };

  async function complete() {
    try {
      const res = await profileApi.completeOnboarding();
      qc.setQueryData(qk.targetCurrent, res.target);
      qc.setQueryData(qk.profile, res.profile);
      if (user) setUser({ ...user, onboarding_completed: true });
      void qc.invalidateQueries({ queryKey: qk.me });
      navigate('/onboarding/targets', { replace: true });
    } catch (e) {
      if (e instanceof ApiError && e.code === 'VALIDATION_ERROR') {
        const missing = Object.keys(e.fieldErrors());
        const firstStep = Math.min(...missing.map((f) => STEP_FOR_FIELD[f] ?? TOTAL));
        if (Number.isFinite(firstStep) && firstStep < TOTAL) {
          advance(firstStep);
          throw new Error(`Some details are missing: ${missing.map(label).join(', ')}. Please check this step.`);
        }
      }
      throw e;
    }
  }

  const back = step > 1 ? () => advance(step - 1) : undefined;
  const common = { profile, saving, error, onBack: back };

  return (
    <div className="min-h-dvh bg-gradient-to-b from-brand-50 to-background dark:from-brand-900/20">
      <header className="mx-auto flex max-w-2xl items-center justify-between px-4 py-4">
        <BrandLogo to="/onboarding" />
        <div className="flex items-center gap-1">
          <ThemeToggle />
          <Button variant="ghost" size="sm" onClick={logout}>
            Log out
          </Button>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-2xl px-4 pb-16">
        <div className="mb-4 space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
            <span>
              Step {step} of {TOTAL} · {STEP_TITLES[step - 1]}
            </span>
            <span>{Math.round(((step - 1) / TOTAL) * 100)}% done</span>
          </div>
          <Progress value={step - 1} max={TOTAL} label="Onboarding progress" />
        </div>
        <Card className="p-5 md:p-8">
          <div ref={headingRef} className="[&_h1]:outline-none" key={step}>
            {step === 1 && (
              <AboutStep
                {...common}
                onSubmit={(v) =>
                  run(async () => {
                    await saveProfile(
                      {
                        birth_date: v.birth_date,
                        sex_for_calculation: orNull(v.sex_for_calculation),
                        height_cm: v.height_cm,
                        weight_kg: v.weight_kg,
                        target_weight_kg: v.target_weight_kg ?? null,
                        timezone: profile.timezone ?? detectTimezone(),
                      },
                      2,
                    );
                    advance(2);
                  })
                }
              />
            )}
            {step === 2 && (
              <ActivityStep
                {...common}
                onSubmit={(v) =>
                  run(async () => {
                    await saveProfile(
                      { activity_level: v.activity_level, goal: v.goal, exercise_days_per_week: v.exercise_days_per_week ?? null },
                      3,
                    );
                    advance(3);
                  })
                }
              />
            )}
            {step === 3 && (
              <DietStep
                {...common}
                allergies={allergies}
                onSubmit={(v) =>
                  run(async () => {
                    await profileApi.putAllergies(v.allergies);
                    qc.setQueryData(qk.allergies, v.allergies);
                    await saveProfile(
                      { diet_type: v.diet_type, cuisines: v.cuisines, liked_foods: v.liked_foods, disliked_foods: v.disliked_foods },
                      4,
                    );
                    advance(4);
                  })
                }
              />
            )}
            {step === 4 && (
              <RoutineStep
                {...common}
                mealWindows={mealWindows}
                onSubmit={(v) =>
                  run(async () => {
                    await profileApi.putMealSchedule(v.meal_windows);
                    qc.setQueryData(qk.mealSchedule, v.meal_windows);
                    await saveProfile(
                      {
                        wake_time: v.wake_time,
                        sleep_time: v.sleep_time,
                        work_schedule: v.work_schedule,
                        can_cook: v.can_cook,
                        cooking_time_minutes: v.can_cook ? (v.cooking_time_minutes ?? null) : null,
                        budget_per_day_inr: v.budget_per_day_inr ?? null,
                        city: orNull(v.city?.trim()),
                        timezone: v.timezone,
                      },
                      5,
                    );
                    advance(5);
                  })
                }
              />
            )}
            {step === 5 && (
              <HealthStep
                {...common}
                onSkip={() => run(complete)}
                onSubmit={(v: HealthValues) =>
                  run(async () => {
                    if (hasHealthData(v)) {
                      await profileApi.putHealth({
                        consent: true,
                        is_pregnant: v.is_pregnant,
                        eating_disorder_history: v.eating_disorder_history,
                        conditions: v.conditions.trim() || null,
                        medications: v.medications.trim() || null,
                        clinician_instructions: v.clinician_instructions.trim() || null,
                      });
                    }
                    await complete();
                  })
                }
              />
            )}
          </div>
        </Card>
        <p className="mt-4 text-center text-xs text-muted-foreground">
          Your answers are saved after each step, so you can come back later.
        </p>
      </main>
    </div>
  );
}
