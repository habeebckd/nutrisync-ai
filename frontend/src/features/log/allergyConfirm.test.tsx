import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { logsApi } from '@/lib/api/endpoints';
import { API, server } from '@/test/server';
import { renderRoute, signIn } from '@/test/utils';
import { AllergyConfirmDialog } from './AllergyConfirmDialog';

const body = { food_id: 'f1', quantity: 1, unit: 'g' };
let acks: (string | null)[] = [];

beforeEach(() => {
  acks = [];
  signIn();
  server.use(
    http.post(`${API}/logs`, ({ request }) => {
      const ack = new URL(request.url).searchParams.get('acknowledge_allergens');
      acks.push(ack);
      return ack === 'true'
        ? HttpResponse.json({ id: 'l1' }, { status: 201 })
        : HttpResponse.json(
            { error: { code: 'ALLERGY_CONFIRMATION_REQUIRED', message: 'Conflict', details: { reasons: ['Paneer: Contains milk/dairy'] } } },
            { status: 409 },
          );
    }),
  );
});

describe('allergy confirmation', () => {
  it('saves only after the person chooses to log anyway', async () => {
    const { user } = renderRoute(<AllergyConfirmDialog />);
    const result = logsApi.create(body);
    expect(await screen.findByText('Paneer: Contains milk/dairy')).toBeInTheDocument();
    expect(acks).toEqual([null]);
    await user.click(screen.getByRole('button', { name: 'Log it anyway' }));
    await expect(result).resolves.toMatchObject({ id: 'l1' });
    expect(acks).toEqual([null, 'true']);
  });

  it.each(['Do not log', 'Close'])('saves nothing after %s', async (name) => {
    const { user } = renderRoute(<AllergyConfirmDialog />);
    const result = logsApi.create(body).catch((e: Error) => e.message);
    await user.click(await screen.findByRole('button', { name }));
    expect(await result).toMatch(/not logged/i);
    expect(acks).toEqual([null]);
  });
});
