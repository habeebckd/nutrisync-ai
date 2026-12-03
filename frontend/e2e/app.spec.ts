import { execFileSync } from 'node:child_process';
import { type APIRequestContext, expect, type Page, test } from '@playwright/test';

const API = process.env.E2E_API_URL ?? 'http://localhost:8000/api/v1';
const PROJECT = process.env.E2E_COMPOSE_PROJECT; // needed for the admin test only
const PASSWORD = 'made-up-e2e-password-1';
const unique = () => `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;

/** A made-up person who has finished set-up and has a milk allergy. */
async function createPerson(request: APIRequestContext) {
  const email = unique();
  const res = await request.post(`${API}/auth/register`, { data: { email, password: PASSWORD, full_name: 'Test Person' } });
  expect(res.status()).toBe(201);
  const headers = { Authorization: `Bearer ${(await res.json()).access_token}` };
  const profile = {
    birth_date: '1994-05-10', sex_for_calculation: 'female', height_cm: 160, weight_kg: 60,
    activity_level: 'light', goal: 'maintain', diet_type: 'veg', timezone: 'Asia/Kolkata',
  };
  expect((await request.patch(`${API}/profile`, { headers, data: profile })).ok()).toBe(true);
  expect((await request.put(`${API}/profile/allergies`, { headers, data: [{ allergen_code: 'milk', severity: 'allergy' }] })).ok()).toBe(true);
  expect((await request.post(`${API}/profile/complete-onboarding`, { headers })).ok()).toBe(true);
  return { email, headers };
}

async function signIn(page: Page, email: string) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByRole('button', { name: /log in|sign in/i }).click();
  await expect(page).toHaveURL(/\/app/);
}

/** Fails the test on script errors and on failed API calls the test did not expect. */
function watch(page: Page, allowed: number[] = []) {
  const problems: string[] = [];
  page.on('pageerror', (e) => problems.push(e.message));
  page.on('response', (r) => {
    if (r.url().startsWith(API) && r.status() >= 400 && !allowed.includes(r.status())) problems.push(`${r.status()} ${r.url()}`);
  });
  return problems;
}

test('a new person can sign up', async ({ page }) => {
  const problems = watch(page, [404]);
  await page.goto('/register');
  await page.getByLabel('Your name').fill('Test Person');
  await page.getByLabel('Email').fill(unique());
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByLabel('Confirm password').fill(PASSWORD);
  for (const box of await page.getByRole('checkbox').all()) await box.check();
  await page.getByRole('button', { name: /create|sign up/i }).click();
  await expect(page).toHaveURL(/onboarding/);
  expect(problems).toEqual([]);
});

test('logging a listed allergen asks first', async ({ page, request }) => {
  const { email, headers } = await createPerson(request);
  const problems = watch(page, [409]);
  await signIn(page, email);
  await page.goto('/app/log/text');
  await page.getByLabel('What did you eat?').fill('100 g paneer');
  await page.getByRole('button', { name: 'Find foods' }).click();
  const save = page.getByRole('button', { name: /Confirm and log 1 item/ });
  const count = async () => ((await (await request.get(`${API}/logs`, { headers })).json()) as unknown[]).length;

  await save.click();
  await expect(page.getByRole('alertdialog')).toContainText('milk');
  await page.getByRole('button', { name: 'Do not log' }).click();
  await expect(page.getByRole('alertdialog')).toBeHidden();
  expect(await count()).toBe(0);

  await save.click();
  await page.getByRole('button', { name: 'Log it anyway' }).click();
  await expect(page).toHaveURL(/\/app$/);
  expect(await count()).toBe(1);
  expect(problems).toEqual([]);
});

test('a recipe serving can be logged and counts as a home meal', async ({ page, request }) => {
  const { email, headers } = await createPerson(request);
  const problems = watch(page);
  const recipes = (await (await request.get(`${API}/recipes`, { headers })).json()) as { id: string; safety_notes: string[] }[];
  const safe = recipes.find((r) => !r.safety_notes.some((n) => n.startsWith('Contains milk')))!;
  await signIn(page, email);
  await page.goto(`/app/recipes/${safe.id}`);
  await page.getByRole('button', { name: 'Log a serving' }).click();
  await expect(page).toHaveURL(/\/app$/);
  const stats = await (await request.get(`${API}/analytics/summary`, { headers })).json();
  expect(stats.home_vs_ordered.home).toBe(1);
  expect(problems).toEqual([]);
});

test('main screens open without errors', async ({ page, request }) => {
  const { email } = await createPerson(request);
  const problems = watch(page);
  await signIn(page, email);
  for (const path of ['', '/discover', '/log', '/log/text', '/log/photo', '/log/barcode', '/recipes', '/pantry', '/grocery', '/water', '/analytics', '/ai', '/settings/notifications', '/orders', '/planner', '/body', '/history', '/report', '/settings/health', '/settings/integrations', '/settings/privacy', '/recommendations']) {
    await page.goto(`/app${path}`);
    await expect(page.locator('main h1').first()).toBeVisible();
  }
  expect(problems).toEqual([]);
});

test('photo reading says when it is off', async ({ page, request }) => {
  const { email } = await createPerson(request);
  await signIn(page, email);
  await page.goto('/app/log/photo');
  await expect(page.getByText('Photo reading is off')).toBeVisible();
});

test('ordinary people cannot open admin', async ({ page, request }) => {
  const { email, headers } = await createPerson(request);
  expect((await request.get(`${API}/admin/stats`, { headers })).status()).toBe(403);
  await signIn(page, email);
  await page.goto('/app/admin');
  await expect(page.getByRole('heading', { name: 'Admin portal' })).toBeHidden();
});

test('admin pages work', async ({ page, request }) => {
  test.skip(!PROJECT, 'set E2E_COMPOSE_PROJECT');
  const { email } = await createPerson(request);
  execFileSync('docker', ['compose', '-p', PROJECT!, 'exec', '-T', 'db', 'psql', '-U', 'nutrisync', '-c', `UPDATE users SET role='admin' WHERE email='${email}'`]);
  const problems = watch(page);
  await signIn(page, email);
  await page.goto('/app/admin');
  await expect(page.getByRole('heading', { name: 'Admin portal' })).toBeVisible();
  for (const tab of ['Overview', 'Foods', 'Safety rules', 'Feature flags', 'Audit log', 'AI usage']) {
    await page.getByRole('tab', { name: tab }).click();
    await expect(page.getByRole('tabpanel')).toBeVisible();
    await page.waitForLoadState('networkidle');
  }

  await page.getByRole('tab', { name: 'Foods' }).click();
  const food = `E2E food ${Date.now()}`;
  await page.getByLabel('New food name').fill(food);
  await page.getByLabel('Diet type').selectOption('vegan');
  await page.getByRole('button', { name: 'Add food' }).click();
  await expect(page.getByText(/Food created/)).toBeVisible();
  await page.getByLabel('Filter foods').fill(food);
  await expect(page.getByRole('switch', { name: `${food} active` })).toBeVisible();

  await page.getByRole('tab', { name: 'Safety rules' }).click();
  const message = `E2E rule ${Date.now()}`;
  await page.getByLabel('User-facing message').fill(message);
  await page.getByLabel('Source (citation)').fill('E2E test only');
  await page.getByLabel('Trigger (JSON)').fill('{"food_terms": ["e2e-made-up-food"], "medication_terms": ["e2e-made-up-medicine"]}');
  await page.getByRole('button', { name: 'Create draft' }).click();
  await expect(page.getByText(message)).toBeVisible();
  expect(problems).toEqual([]);
});

test('a missed breakfast is asked about and logged as breakfast', async ({ page, request }) => {
  const { email, headers } = await createPerson(request);
  // The question depends on the time of day, so only that part of the reply is fixed.
  let missed = ['breakfast', 'lunch'];
  await page.route('**/ledger/today', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), missed_meal_periods: missed } });
  });
  await signIn(page, email);
  await page.getByLabel('What you had for breakfast').fill('2 idli');
  await page.getByRole('button', { name: 'Find foods' }).click();
  await expect(page.getByLabel('Meal', { exact: true })).toHaveValue('breakfast');
  missed = ['lunch'];
  await page.getByRole('button', { name: /Confirm and log 1 item/ }).click();
  await expect(page.getByText('What did you have for lunch?')).toBeVisible();
  const logs = (await (await request.get(`${API}/logs`, { headers })).json()) as { meal_period: string }[];
  expect(logs.map((l) => l.meal_period)).toEqual(['breakfast']);
});

test('shop food is logged by hand and an unhealthy portion shows an alert', async ({ page, request }) => {
  const { email, headers } = await createPerson(request);
  await signIn(page, email);
  await page.getByRole('link', { name: 'Bought from a shop' }).click();
  await expect(page.getByLabel('Where was it from?')).toHaveValue('shop');
  await page.getByLabel('What did you eat?').fill('2 samosa, zzmystery snack');
  await page.getByRole('button', { name: 'Find foods' }).click();
  await page.getByRole('button', { name: 'Add zzmystery snack' }).click();
  await page.getByRole('button', { name: /Confirm and log 2 item/ }).click();
  const alert = page.getByRole('alertdialog');
  await expect(alert).toContainText('High in fat');
  await expect(alert).toContainText('Risk:');
  if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}/alert.png` });
  await page.getByRole('button', { name: 'OK, got it' }).click();
  await expect(alert).toBeHidden();
  const logs = (await (await request.get(`${API}/logs`, { headers })).json()) as { place: string }[];
  expect(logs.map((l) => l.place)).toEqual(['shop', 'shop']);
  if (process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}/home.png` });
});
