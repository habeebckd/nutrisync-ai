import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { API, server } from '@/test/server';
import { renderRoute, signIn } from '@/test/utils';
import AssistantPage from './AssistantPage';

describe('AssistantPage', () => {
  it('renders proposed actions as confirm buttons that call the real endpoint', async () => {
    signIn();
    let logBody: unknown;
    server.use(
      http.post(`${API}/assistant/chat`, () =>
        HttpResponse.json({
          conversation_id: 'c1',
          reply: 'Two rotis and dal come to about 420 kcal.',
          tool_calls: [{ name: 'draft_food_log', summary: 'Drafted a food log' }],
          proposed_actions: [
            { type: 'create_food_log', payload: { food_id: 'f-roti', custom_name: 'Roti', quantity: 2, unit: 'piece' }, requires_confirmation: true },
          ],
        }),
      ),
      http.post(`${API}/logs`, async ({ request }) => {
        logBody = await request.json();
        return HttpResponse.json({ id: 'l1' }, { status: 201 });
      }),
    );
    const { user } = renderRoute(<AssistantPage />, { path: '/app/ai' });
    await user.type(screen.getByLabelText('Message'), 'Log 2 rotis{Enter}');
    expect(await screen.findByText(/about 420 kcal/)).toBeInTheDocument();
    expect(screen.getByText('Looked up your food')).toBeInTheDocument();
    expect(logBody).toBeUndefined();
    await user.click(screen.getByRole('button', { name: 'Confirm' }));
    await waitFor(() => expect(logBody).toMatchObject({ food_id: 'f-roti', quantity: 2, unit: 'piece', status: 'confirmed' }));
    expect(await screen.findByText('Confirmed')).toBeInTheDocument();
  });
});
