import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { ledgerFixture, recFixture, recResponse } from '@/test/fixtures';
import { API, server } from '@/test/server';
import { renderRoute, signIn, testTarget } from '@/test/utils';
import DashboardPage from './DashboardPage';

describe('DashboardPage', () => {
  it('shows the meal period, energy ring, macros, remaining and recommendations', async () => {
    signIn();
    server.use(
      http.get(`${API}/ledger/today`, () => HttpResponse.json(ledgerFixture())),
      http.get(`${API}/recommendations`, ({ request }) => {
        const url = new URL(request.url);
        expect(url.searchParams.get('meal_period')).toBe('lunch');
        return HttpResponse.json(
          recResponse([
            recFixture(),
            recFixture({ name: 'Paneer wrap', mode: 'order', provider: 'swiggy_mock', is_mock: true, price_inr: null, food_id: null }),
          ]),
        );
      }),
    );
    renderRoute(<DashboardPage />, { path: '/app' });

    expect(await screen.findByText('Lunch')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /760 of 1,900 kcal eaten, 1,140 kcal remaining/ })).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Protein' })).toHaveAttribute('aria-valuetext', '30 of 80 g');
    expect(screen.getByText('A protein-rich lunch would help you reach your target.')).toBeInTheDocument();
    expect(await screen.findByText('Rajma chawal')).toBeInTheDocument();
    expect(screen.getByText('Paneer wrap')).toBeInTheDocument();
    // Mock provider labelled, missing price never invented.
    expect(screen.getByText('Demo data')).toBeInTheDocument();
    expect(screen.getByText(/Price unavailable/)).toBeInTheDocument();
    expect(screen.getAllByText('Estimated').length).toBeGreaterThan(0);
    expect(screen.getByRole('link', { name: 'Ask AI' })).toBeInTheDocument();
  });

  it('shows a supervision notice and restricted-target guidance', async () => {
    signIn();
    server.use(
      http.get(`${API}/ledger/today`, () =>
        HttpResponse.json(ledgerFixture({ target: testTarget({ restricted: true, restriction_reason: 'Pregnancy: maintenance targets.' }) })),
      ),
      http.get(`${API}/recommendations`, () =>
        HttpResponse.json(recResponse([], { supervision_notice: 'Please follow guidance from your healthcare professional.' })),
      ),
    );
    renderRoute(<DashboardPage />, { path: '/app' });
    expect(await screen.findByText(/Pregnancy: maintenance targets/)).toBeInTheDocument();
    expect(await screen.findByText('Please follow guidance from your healthcare professional.')).toBeInTheDocument();
    expect(screen.getByText('No suggestions right now')).toBeInTheDocument();
  });

  it('shows an error with retry when the ledger fails and recovers', async () => {
    signIn();
    let calls = 0;
    server.use(
      http.get(`${API}/ledger/today`, () => {
        calls += 1;
        return calls === 1
          ? HttpResponse.json({ error: { code: 'PROVIDER_UNAVAILABLE', message: 'Service is busy', details: null } }, { status: 503 })
          : HttpResponse.json(ledgerFixture());
      }),
      http.get(`${API}/recommendations`, () => HttpResponse.json(recResponse([]))),
    );
    const { user } = renderRoute(<DashboardPage />, { path: '/app' });
    expect(await screen.findByText('Service is busy')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /retry/i }));
    expect(await screen.findByRole('img', { name: /kcal remaining/ })).toBeInTheDocument();
  });

  it('adds water and refreshes the ledger', async () => {
    signIn();
    let water = 750;
    let posted: unknown;
    server.use(
      http.get(`${API}/ledger/today`, () => HttpResponse.json(ledgerFixture({ water_ml: water }))),
      http.get(`${API}/recommendations`, () => HttpResponse.json(recResponse([]))),
      http.post(`${API}/water`, async ({ request }) => {
        posted = await request.json();
        water += 250;
        return HttpResponse.json({ id: 'w1', amount_ml: 250, logged_at: new Date().toISOString(), local_date: '2026-12-02' }, { status: 201 });
      }),
    );
    const { user } = renderRoute(<DashboardPage />, { path: '/app' });
    expect(await screen.findByText('0.75 L')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '+ 250 ml' }));
    await waitFor(() => expect(screen.getByText('1 L')).toBeInTheDocument());
    expect(posted).toEqual({ amount_ml: 250 });
  });

  it('switches recommendations mode to order', async () => {
    signIn();
    const modes: string[] = [];
    server.use(
      http.get(`${API}/ledger/today`, () => HttpResponse.json(ledgerFixture())),
      http.get(`${API}/recommendations`, ({ request }) => {
        modes.push(new URL(request.url).searchParams.get('mode') ?? '');
        return HttpResponse.json(recResponse([recFixture()]));
      }),
    );
    const { user } = renderRoute(<DashboardPage />, { path: '/app' });
    await screen.findByText('Rajma chawal');
    await user.click(screen.getByRole('tab', { name: /order/i }));
    await waitFor(() => expect(modes).toContain('order'));
    expect(modes[0]).toBe('all');
  });
});
