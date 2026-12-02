import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { foodDetailFixture } from '@/test/fixtures';
import { API, server } from '@/test/server';
import { marker, renderRoute, signIn } from '@/test/utils';
import { estimateNutrients } from './LogFoodForm';
import { ManualLogPage, TextLogPage } from './pages';

const summary = (({ servings: _s, aliases: _a, allergens: _al, ingredients: _i, allergen_status: _st, ...rest }) => rest)(foodDetailFixture());

describe('estimateNutrients', () => {
  it('scales per-100g values by serving grams, quantity and fraction', () => {
    const food = foodDetailFixture();
    expect(estimateNutrients(food, 'katori', 2, 0.5)).toEqual({ kcal: 180, protein_g: 9, carbs_g: 22.5, fat_g: 6, fibre_g: 4.5 });
    expect(estimateNutrients(food, 'g', 50, 1)?.kcal).toBe(60);
  });

  it('keeps unknown nutrients unknown', () => {
    const food = foodDetailFixture({ per_100g: { kcal: 100, protein_g: null, carbs_g: null, fat_g: null, fibre_g: null } });
    expect(estimateNutrients(food, 'katori', 1, 1)).toMatchObject({ kcal: 150, protein_g: null });
  });
});

describe('manual logging flow', () => {
  it('searches, picks serving, quantity and fraction, logs, and invalidates ledger/logs/recommendations', async () => {
    signIn();
    let body: unknown;
    server.use(
      http.get(`${API}/foods`, ({ request }) => {
        expect(new URL(request.url).searchParams.get('q')).toBe('dal');
        return HttpResponse.json({ items: [summary], page: 1, page_size: 15, total: 1 });
      }),
      http.get(`${API}/foods/f-dal`, () => HttpResponse.json(foodDetailFixture())),
      http.post(`${API}/logs`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ id: 'l1' }, { status: 201 });
      }),
    );
    const { user, qc } = renderRoute(<ManualLogPage />, { path: '/app/log' });
    const spy = vi.spyOn(qc, 'invalidateQueries');

    await user.type(screen.getByLabelText('Search foods to log'), 'dal');
    await user.click(await screen.findByRole('button', { name: 'Log Dal tadka' }));
    const qty = await screen.findByLabelText('Quantity');
    await user.clear(qty);
    await user.type(qty, '2');
    await user.click(screen.getByText('Half'));
    expect(screen.getByText('180')).toBeInTheDocument(); // live estimate (kcal)
    await user.click(screen.getByRole('button', { name: 'Log food' }));

    await waitFor(() => expect(body).toBeDefined());
    expect(body).toEqual({ food_id: 'f-dal', quantity: 2, unit: 'katori', consumed_fraction: 0.5, status: 'confirmed' });
    await waitFor(() => {
      const keys = spy.mock.calls.map((c) => (c[0] as { queryKey: string[] }).queryKey[0]);
      expect(keys).toEqual(expect.arrayContaining(['ledger', 'logs', 'recommendations']));
    });
  });

  it('validates quantity before saving', async () => {
    signIn();
    let posted = false;
    server.use(
      http.get(`${API}/foods`, () => HttpResponse.json({ items: [summary], page: 1, page_size: 15, total: 1 })),
      http.get(`${API}/foods/f-dal`, () => HttpResponse.json(foodDetailFixture())),
      http.post(`${API}/logs`, () => {
        posted = true;
        return HttpResponse.json({});
      }),
    );
    const { user } = renderRoute(<ManualLogPage />, { path: '/app/log' });
    await user.type(screen.getByLabelText('Search foods to log'), 'dal');
    await user.click(await screen.findByRole('button', { name: 'Log Dal tadka' }));
    const qty = await screen.findByLabelText('Quantity');
    await user.clear(qty);
    await user.type(qty, '0');
    await user.click(screen.getByRole('button', { name: 'Log food' }));
    expect(await screen.findByText('Quantity must be more than 0')).toBeInTheDocument();
    expect(posted).toBe(false);
  });
});

describe('AI text logging', () => {
  it('parses text into editable drafts and only saves after confirmation', async () => {
    signIn();
    const created: unknown[] = [];
    server.use(
      http.post(`${API}/logs/parse-text`, async ({ request }) => {
        expect(await request.json()).toEqual({ text: '2 rotis and dal' });
        return HttpResponse.json({
          drafts: [
            { food_id: 'f-roti', name: 'Roti', quantity: 2, unit: 'piece', confidence: 'estimated', nutrients: { kcal: 240, protein_g: 8, carbs_g: 44, fat_g: 4, fibre_g: 6 } },
            { food_id: 'f-dal', name: 'Dal tadka', quantity: 1, unit: 'katori', confidence: 'estimated', nutrients: null },
          ],
          unmatched: ['achaar'],
        });
      }),
      http.post(`${API}/logs`, async ({ request }) => {
        created.push(await request.json());
        return HttpResponse.json({ id: `l${created.length}` }, { status: 201 });
      }),
    );
    const { user } = renderRoute(<TextLogPage />, { path: '/app/log/text', extraRoutes: [marker('/app', 'Dashboard')] });
    await user.type(screen.getByLabelText('What did you eat?'), '2 rotis and dal');
    await user.click(screen.getByRole('button', { name: 'Find foods' }));

    expect(await screen.findByText('Roti')).toBeInTheDocument();
    expect(screen.getByText(/achaar/)).toBeInTheDocument();
    expect(created).toHaveLength(0);

    const qty = screen.getByLabelText('Quantity for Roti');
    await user.clear(qty);
    await user.type(qty, '3');
    await user.click(screen.getByLabelText('Dal tadka'));
    await user.click(screen.getByRole('button', { name: /Confirm and log 1 item/ }));

    expect(await screen.findByText('Dashboard')).toBeInTheDocument();
    expect(created).toEqual([{ food_id: 'f-roti', quantity: 3, unit: 'piece', status: 'confirmed', source: 'ai_text' }]);
  });
});
