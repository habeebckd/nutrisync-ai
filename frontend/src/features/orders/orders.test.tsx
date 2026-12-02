import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { orderFixture } from '@/test/fixtures';
import { API, server } from '@/test/server';
import { marker, renderRoute, signIn } from '@/test/utils';
import { OrderReviewPage, OrdersPage } from './pages';

const review = (id = 'o1') =>
  renderRoute(<OrderReviewPage />, {
    path: '/app/orders/review',
    initialEntry: `/app/orders/review?order=${id}`,
    extraRoutes: [marker('/app/orders', 'Order history')],
  });

async function checkAll(user: ReturnType<typeof review>['user']) {
  await user.click(screen.getByLabelText('The items and quantities are correct'));
  await user.click(screen.getByLabelText(/Deliver to "Home"/));
  await user.click(screen.getByLabelText(/I agree to pay the total/));
  await user.click(screen.getByLabelText(/Payment method: Cash on delivery/));
}

describe('order confirmation', () => {
  it('requires every checkbox, then confirms with an Idempotency-Key and echoed details', async () => {
    signIn();
    let headers: Headers | undefined;
    let body: unknown;
    server.use(
      http.get(`${API}/orders/o1`, () => HttpResponse.json(orderFixture())),
      http.post(`${API}/orders/o1/confirm`, async ({ request }) => {
        headers = request.headers;
        body = await request.json();
        return HttpResponse.json(orderFixture({ status: 'placed' }));
      }),
    );
    const { user } = review();
    expect(await screen.findByText('Demo order')).toBeInTheDocument();
    expect(screen.getByText('₹538.00')).toBeInTheDocument();
    const place = screen.getByRole('button', { name: /Place order/ });
    expect(place).toBeDisabled();

    await user.click(screen.getByLabelText('The items and quantities are correct'));
    await user.click(screen.getByLabelText(/Deliver to "Home"/));
    await user.click(screen.getByLabelText(/I agree to pay the total/));
    expect(place).toBeDisabled();
    await user.click(screen.getByLabelText(/Payment method: Cash on delivery/));
    expect(place).toBeEnabled();

    await user.click(place);
    expect(await screen.findByText('Order history')).toBeInTheDocument();
    expect(headers?.get('idempotency-key')).toMatch(/^[0-9a-f-]{36}$/i);
    expect(body).toEqual({ confirm_items: true, confirm_address: true, confirm_total_inr: 538, confirm_payment_method: 'cash_on_delivery' });
  });

  it('reuses the same Idempotency-Key on retry and resets checks after a 409 total mismatch', async () => {
    signIn();
    const keys: (string | null)[] = [];
    server.use(
      http.get(`${API}/orders/o1`, () => HttpResponse.json(orderFixture())),
      http.post(`${API}/orders/o1/confirm`, ({ request }) => {
        keys.push(request.headers.get('idempotency-key'));
        return keys.length === 1
          ? HttpResponse.json({ error: { code: 'PROVIDER_UNAVAILABLE', message: 'Provider busy', details: null } }, { status: 503 })
          : HttpResponse.json({ error: { code: 'CONFLICT', message: 'Total changed', details: null } }, { status: 409 });
      }),
    );
    const { user } = review();
    await screen.findByText('Demo order');
    await checkAll(user);
    await user.click(screen.getByRole('button', { name: /Place order/ }));
    expect(await screen.findByText('Provider busy')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Place order/ }));
    expect(await screen.findByText(/total or details changed/i)).toBeInTheDocument();
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
    await waitFor(() => expect(screen.getByRole('button', { name: /Place order/ })).toBeDisabled());
  });

  it('cannot confirm when the provider returns no total', async () => {
    signIn();
    server.use(http.get(`${API}/orders/o1`, () => HttpResponse.json(orderFixture({ total_inr: null }))));
    const { user } = review();
    await screen.findByText(/did not return a total/);
    await checkAll(user);
    expect(screen.getByRole('button', { name: /Place order/ })).toBeDisabled();
    expect(screen.getAllByText('Price unavailable').length).toBeGreaterThan(0);
  });
});

describe('order history', () => {
  it('logs consumption with a fraction for a placed order', async () => {
    signIn();
    let body: unknown;
    server.use(
      http.get(`${API}/orders`, () => HttpResponse.json([orderFixture({ status: 'delivered' })])),
      http.post(`${API}/orders/o1/log-consumption`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json([]);
      }),
    );
    const { user } = renderRoute(<OrdersPage />, { path: '/app/orders' });
    await user.click(await screen.findByRole('button', { name: /Did you eat this/ }));
    await user.selectOptions(screen.getByLabelText('2 × Paneer tikka bowl'), '0.5');
    await user.click(screen.getByRole('button', { name: 'Log consumption' }));
    await waitFor(() => expect(body).toEqual({ items: [{ external_item_id: 'm1', consumed_fraction: 0.5 }] }));
    expect(screen.getByText('Demo data')).toBeInTheDocument();
  });
});
