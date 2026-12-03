import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { ledgerFixture } from '@/test/fixtures';
import { API, server } from '@/test/server';
import { marker, renderRoute, signIn, testUser } from '@/test/utils';
import type { MealPeriod } from '@/types/api';
import { MissedMealCard } from './MissedMealCard';

const show = (missed: MealPeriod[]) =>
  renderRoute(<MissedMealCard ledger={ledgerFixture({ missed_meal_periods: missed })} />, {
    path: '/app',
    extraRoutes: [marker('/app/log/text', 'Check page')],
  });

describe('missed meal question', () => {
  beforeEach(() => {
    localStorage.clear();
    signIn();
  });

  it('asks nothing when no meal was missed', () => {
    show([]);
    expect(screen.queryByRole('region')).not.toBeInTheDocument();
  });

  it('asks earliest first, then the next, and remembers skipped meals for that person', async () => {
    const first = show(['breakfast', 'lunch']);
    expect(screen.getByText('What did you have for breakfast?')).toBeInTheDocument();
    await first.user.click(screen.getByRole('button', { name: "I didn't eat breakfast" }));
    expect(screen.getByText('What did you have for lunch?')).toBeInTheDocument();
    first.unmount();
    const again = show(['breakfast', 'lunch']);
    expect(screen.getByText('What did you have for lunch?')).toBeInTheDocument();
    again.unmount();
    signIn(testUser({ id: 'u2' }));
    show(['breakfast', 'lunch']);
    expect(screen.getByText('What did you have for breakfast?')).toBeInTheDocument();
  });

  it('sends the foods to the check page with the meal already chosen', async () => {
    const parsed = { drafts: [], unmatched: ['idli'] };
    server.use(http.post(`${API}/logs/parse-text`, () => HttpResponse.json(parsed)));
    const { user, router } = show(['breakfast']);
    await user.type(screen.getByRole('textbox'), '2 idlis');
    await user.click(screen.getByRole('button', { name: 'Find foods' }));
    expect(await screen.findByText('Check page')).toBeInTheDocument();
    expect(router.state.location.state).toEqual({ text: '2 idlis', parsed, period: 'breakfast' });
  });
});
