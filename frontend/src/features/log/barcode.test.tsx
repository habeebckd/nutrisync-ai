import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { API, server } from '@/test/server';
import { renderRoute, signIn } from '@/test/utils';
import { AllergyConfirmDialog } from './AllergyConfirmDialog';
import { BarcodeLogPage, scalePer100 } from './BarcodeLogPage';

const product = {
  barcode: '3017620422003',
  name: 'Spread',
  brand: 'Brand',
  per_100: { kcal: 539, protein_g: 6.3, carbs_g: 57.5, fat_g: null, fibre_g: null },
  confidence: 'estimated',
  data_source: 'open_food_facts',
  attribution: 'Data from Open Food Facts',
  safety: { verdict: 'exclude', escalate: false, reasons: ['Contains milk/dairy, which you listed as an allergy.'], warnings: [] },
};

describe('barcode logging', () => {
  it('keeps unknown nutrients unknown', () => {
    expect(scalePer100(product.per_100, 50)).toEqual({ kcal: 269.5, protein_g: 3.15, carbs_g: 28.75, fat_g: null, fibre_g: null });
  });

  it('shows the safety result and source, and logs only after a click', async () => {
    signIn();
    let body: unknown;
    server.use(
      http.get(`${API}/foods/barcode/3017620422003`, () => HttpResponse.json(product)),
      http.post(`${API}/logs`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ id: 'l1' }, { status: 201 });
      }),
    );
    const { user } = renderRoute(<><BarcodeLogPage /><AllergyConfirmDialog /></>);
    await user.type(screen.getByLabelText('Barcode number'), '3017620422003');
    await user.click(screen.getByRole('button', { name: 'Find product' }));
    expect(await screen.findByText('Not suitable for you')).toBeInTheDocument();
    expect(screen.getByText('Data from Open Food Facts')).toBeInTheDocument();
    expect(body).toBeUndefined();

    const amount = screen.getByLabelText('How much did you have?');
    await user.clear(amount);
    expect(screen.getByRole('button', { name: 'Log this' })).toBeDisabled();
    await user.type(amount, '50');
    await user.click(screen.getByRole('button', { name: 'Log this' }));
    await user.click(await screen.findByRole('button', { name: 'Do not log' }));
    expect(body).toBeUndefined();
    await user.click(screen.getByRole('button', { name: 'Log this' }));
    await user.click(await screen.findByRole('button', { name: 'Log it anyway' }));
    await waitFor(() =>
      expect(body).toEqual({
        custom_name: 'Spread (Brand)',
        custom_nutrients: { kcal: 269.5, protein_g: 3.15, carbs_g: 28.75, fat_g: null, fibre_g: null },
        quantity: 50,
        unit: 'g',
        status: 'confirmed',
        source: 'barcode',
      }),
    );
  });

  it('shows a clear message when nothing is found', async () => {
    signIn();
    server.use(
      http.get(`${API}/foods/barcode/96385074`, () =>
        HttpResponse.json({ error: { code: 'NOT_FOUND', message: 'We could not find this product', details: null } }, { status: 404 }),
      ),
    );
    const { user } = renderRoute(<BarcodeLogPage />);
    await user.type(screen.getByLabelText('Barcode number'), '96385074');
    await user.click(screen.getByRole('button', { name: 'Find product' }));
    expect(await screen.findByText(/could not find this product/i)).toBeInTheDocument();
  });
});
