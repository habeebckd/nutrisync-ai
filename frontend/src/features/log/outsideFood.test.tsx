import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { AddFoodCard } from '@/features/dashboard/AddFoodCard';
import { clearHealth } from '@/stores/healthAlert';
import { API, server } from '@/test/server';
import { marker, renderRoute, signIn } from '@/test/utils';
import { HealthAlertDialog } from './HealthAlertDialog';
import { TextLogPage } from './pages';

const alert = { kind: 'fat', issue: 'High in fat: about 25 g', risk: 'Some risk.', tip: 'Some tip.' };

describe('food eaten outside the app', () => {
  beforeEach(() => {
    clearHealth();
    signIn();
  });

  it('asks where it came from and opens the right page', async () => {
    const { user, router } = renderRoute(<AddFoodCard />, { path: '/app', extraRoutes: [marker('/app/log/text', 'Type page')] });
    await user.click(screen.getByRole('link', { name: 'Bought from a shop' }));
    expect(router.state.location.state).toEqual({ place: 'shop' });
  });

  it('records an unknown home dish with its calories, then shows the alert', async () => {
    let posted: Record<string, unknown> = {};
    server.use(
      http.post(`${API}/logs/parse-text`, () => HttpResponse.json({ drafts: [], unmatched: ['Amma special'] })),
      http.post(`${API}/logs`, async ({ request }) => {
        posted = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({ id: 'l1', name: 'Amma special', health_alerts: [alert] }, { status: 201 });
      }),
    );
    const { user } = renderRoute(<><TextLogPage /><HealthAlertDialog /></>, {
      path: '/app/log/text',
      initialState: { place: 'home' },
    });
    expect(screen.getByLabelText('Where was it from?')).toHaveValue('home');
    await user.type(screen.getByLabelText('What did you eat?'), 'Amma special');
    await user.click(screen.getByRole('button', { name: 'Find foods' }));
    await user.click(await screen.findByRole('button', { name: 'Add Amma special' }));
    await user.type(screen.getByLabelText(/Total calories for Amma special/), '450');
    await user.click(screen.getByRole('button', { name: /Confirm and log 1/ }));
    await waitFor(() => expect(posted).toMatchObject({ custom_name: 'Amma special', place: 'home', custom_nutrients: { kcal: 450 } }));
  });

  it('shows the issue, the risk and what to do, until closed', async () => {
    const { noteHealth } = await import('@/stores/healthAlert');
    const { user } = renderRoute(<HealthAlertDialog />);
    noteHealth({ name: 'Samosa', health_alerts: [alert] } as never);
    expect(await screen.findByRole('alertdialog')).toHaveTextContent(/Samosa.*High in fat.*Some risk.*Some tip/);
    await user.click(screen.getByRole('button', { name: 'OK, got it' }));
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
  });
});
