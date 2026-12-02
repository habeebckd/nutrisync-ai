import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { useAuthStore } from '@/stores/auth';
import { API, server } from '@/test/server';
import { marker, renderRoute, signIn, testTarget, testUser } from '@/test/utils';
import type { Profile } from '@/types/api';
import OnboardingPage from './OnboardingPage';
import TargetsRevealPage from './TargetsRevealPage';

const emptyProfile = (over: Partial<Profile> = {}): Profile => ({
  birth_date: null,
  sex_for_calculation: null,
  height_cm: null,
  weight_kg: null,
  target_weight_kg: null,
  activity_level: null,
  exercise_days_per_week: null,
  goal: null,
  diet_type: null,
  cuisines: null,
  liked_foods: null,
  disliked_foods: null,
  timezone: null,
  city: null,
  budget_per_day_inr: null,
  can_cook: null,
  cooking_time_minutes: null,
  wake_time: null,
  sleep_time: null,
  work_schedule: null,
  onboarding_step: null,
  onboarding_completed_at: null,
  ...over,
});

function mockProfile(profile: Profile) {
  const patches: Record<string, unknown>[] = [];
  let current = profile;
  server.use(
    http.get(`${API}/profile`, () => HttpResponse.json(current)),
    http.get(`${API}/profile/meal-schedule`, () => HttpResponse.json([])),
    http.get(`${API}/profile/allergies`, () => HttpResponse.json([])),
    http.patch(`${API}/profile`, async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      patches.push(body);
      current = { ...current, ...body } as Profile;
      return HttpResponse.json(current);
    }),
  );
  return patches;
}

describe('OnboardingPage', () => {
  it('validates step 1 and saves it progressively with PATCH /profile', async () => {
    signIn(testUser({ onboarding_completed: false }));
    const patches = mockProfile(emptyProfile());
    const { user } = renderRoute(<OnboardingPage />, { path: '/onboarding' });

    expect(await screen.findByText(/Step 1 of 5/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    expect(await screen.findByText('Enter your date of birth')).toBeInTheDocument();
    expect(screen.getByText('Enter your height')).toBeInTheDocument();
    expect(patches).toHaveLength(0);

    fireEvent.change(screen.getByLabelText('Date of birth'), { target: { value: '1994-06-15' } });
    await user.type(screen.getByLabelText('Height (cm)'), '168');
    await user.type(screen.getByLabelText('Weight (kg)'), '64');
    await user.click(screen.getByRole('button', { name: 'Continue' }));

    expect(await screen.findByText(/Step 2 of 5/)).toBeInTheDocument();
    expect(patches).toHaveLength(1);
    expect(patches[0]).toMatchObject({
      birth_date: '1994-06-15',
      height_cm: 168,
      weight_kg: 64,
      target_weight_kg: null,
      sex_for_calculation: null,
      onboarding_step: '2',
    });
    expect(typeof patches[0].timezone).toBe('string');
  });

  it('resumes at the saved step and saves allergies with contract codes', async () => {
    signIn(testUser({ onboarding_completed: false }));
    const patches = mockProfile(emptyProfile({ onboarding_step: 3 }));
    let allergies: unknown;
    server.use(
      http.put(`${API}/profile/allergies`, async ({ request }) => {
        const body = (await request.json()) as object[];
        allergies = body;
        return HttpResponse.json(body);
      }),
    );
    const { user } = renderRoute(<OnboardingPage />, { path: '/onboarding' });
    expect(await screen.findByText(/Step 3 of 5/)).toBeInTheDocument();

    await user.click(screen.getByRole('radio', { name: /Vegetarian No meat/i }));
    await user.click(screen.getByRole('button', { name: 'Peanut' }));
    await user.click(screen.getByRole('button', { name: 'Wheat / gluten' }));
    await user.selectOptions(screen.getByLabelText('Wheat / gluten'), 'intolerance');
    await user.click(screen.getByRole('button', { name: 'Continue' }));

    expect(await screen.findByText(/Step 4 of 5/)).toBeInTheDocument();
    expect(allergies).toEqual([
      { allergen_code: 'peanut', severity: 'allergy', notes: null },
      { allergen_code: 'wheat_gluten', severity: 'intolerance', notes: null },
    ]);
    expect(patches.at(-1)).toMatchObject({ diet_type: 'veg', onboarding_step: '4' });
  });

  it('requires consent before saving health details', async () => {
    signIn(testUser({ onboarding_completed: false }));
    mockProfile(emptyProfile({ onboarding_step: 5 }));
    const { user } = renderRoute(<OnboardingPage />, { path: '/onboarding' });
    expect(await screen.findByText(/Step 5 of 5/)).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Medical conditions/), 'hypertension');
    await user.click(screen.getByRole('button', { name: 'Save and finish' }));
    expect(await screen.findByText(/Please give consent/)).toBeInTheDocument();
  });

  it('lets users skip health and completes onboarding', async () => {
    signIn(testUser({ onboarding_completed: false }));
    mockProfile(emptyProfile({ onboarding_step: 5 }));
    let healthCalled = false;
    server.use(
      http.put(`${API}/profile/health`, () => {
        healthCalled = true;
        return HttpResponse.json({});
      }),
      http.post(`${API}/profile/complete-onboarding`, () =>
        HttpResponse.json({ profile: emptyProfile({ onboarding_step: 5 }), target: testTarget() }),
      ),
      http.get(`${API}/auth/me`, () => HttpResponse.json(testUser())),
    );
    const { user } = renderRoute(<OnboardingPage />, {
      path: '/onboarding',
      extraRoutes: [marker('/onboarding/targets', 'Targets reveal'), marker('/app', 'Dashboard')],
    });
    expect(await screen.findByText(/Step 5 of 5/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Skip for now' }));
    expect(await screen.findByText(/Targets reveal|Dashboard/)).toBeInTheDocument();
    expect(healthCalled).toBe(false);
    await waitFor(() => expect(useAuthStore.getState().user?.onboarding_completed).toBe(true));
  });

  it('sends consent with health details when given', async () => {
    signIn(testUser({ onboarding_completed: false }));
    mockProfile(emptyProfile({ onboarding_step: 5 }));
    let health: unknown;
    server.use(
      http.put(`${API}/profile/health`, async ({ request }) => {
        health = await request.json();
        return HttpResponse.json({});
      }),
      http.post(`${API}/profile/complete-onboarding`, () =>
        HttpResponse.json({ profile: emptyProfile(), target: testTarget({ restricted: true, restriction_reason: 'Pregnancy' }) }),
      ),
      http.get(`${API}/auth/me`, () => HttpResponse.json(testUser())),
    );
    const { user } = renderRoute(<OnboardingPage />, {
      path: '/onboarding',
      extraRoutes: [marker('/onboarding/targets', 'Targets reveal'), marker('/app', 'Dashboard')],
    });
    expect(await screen.findByText(/Step 5 of 5/)).toBeInTheDocument();
    await user.click(screen.getByLabelText(/I am pregnant/));
    await user.click(screen.getByLabelText(/I consent/));
    await user.click(screen.getByRole('button', { name: 'Save and finish' }));
    expect(await screen.findByText(/Targets reveal|Dashboard/)).toBeInTheDocument();
    expect(health).toMatchObject({ consent: true, is_pregnant: true, conditions: null });
  });
});

describe('MealWindowEditor in routine step', () => {
  it('blocks continuing when every meal window is off', async () => {
    signIn(testUser({ onboarding_completed: false }));
    mockProfile(emptyProfile({ onboarding_step: 4 }));
    const { user } = renderRoute(<OnboardingPage />, { path: '/onboarding' });
    expect(await screen.findByText(/Step 4 of 5/)).toBeInTheDocument();
    const editor = screen.getByRole('group', { name: 'Meal windows' });
    for (const sw of within(editor).getAllByRole('switch')) {
      if (sw.getAttribute('aria-checked') === 'true') await user.click(sw);
    }
    await user.selectOptions(screen.getByLabelText('Work schedule'), 'day');
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    expect(await screen.findByText('Turn on at least one meal window')).toBeInTheDocument();
  });
});

describe('TargetsRevealPage', () => {
  it('shows targets, formula explanation and a restriction notice', async () => {
    signIn();
    server.use(
      http.get(`${API}/targets/current`, () =>
        HttpResponse.json(testTarget({ restricted: true, restriction_reason: 'Under 18: maintenance targets only.' })),
      ),
    );
    renderRoute(<TargetsRevealPage />, { path: '/onboarding/targets' });
    expect(await screen.findByText('1,900')).toBeInTheDocument();
    expect(screen.getByText(/Mifflin–St Jeor/)).toBeInTheDocument();
    expect(screen.getByText(/Under 18: maintenance targets only/)).toBeInTheDocument();
    expect(screen.getByText('Activity factor 1.375 (lightly active)')).toBeInTheDocument();
  });

  it('offers retry on error', async () => {
    signIn();
    server.use(
      http.get(`${API}/targets/current`, () =>
        HttpResponse.json({ error: { code: 'NOT_FOUND', message: 'No target yet', details: null } }, { status: 404 }),
      ),
    );
    renderRoute(<TargetsRevealPage />, { path: '/onboarding/targets' });
    expect(await screen.findByText('No target yet')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
  });
});
