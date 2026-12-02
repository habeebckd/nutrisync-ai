import { act, screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, server } from '@/test/server';
import { marker, renderRoute, signIn } from '@/test/utils';
import { TextLogPage } from './pages';
import { PhotoLogPage } from './PhotoLogPage';

vi.mock('@/lib/image', () => ({ shrinkImage: () => Promise.resolve({ image_base64: 'AAAA', media_type: 'image/jpeg' }) }));

const status = (available: boolean) => http.get(`${API}/logs/parse-image`, () => HttpResponse.json({ available }));
const draft = { food_id: 'f1', name: 'Roti', quantity: 2, unit: 'piece', confidence: 'estimated', nutrients: null, warnings: ['Check it'] };

afterEach(() => vi.unstubAllGlobals());

describe('photo logging', () => {
  it('sends nothing until the person agrees, then opens drafts', async () => {
    signIn();
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    let body: unknown;
    server.use(
      status(true),
      http.post(`${API}/logs/parse-image`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ drafts: [draft], unmatched: [] });
      }),
    );
    const { user } = renderRoute(<PhotoLogPage />, { path: '/app/log/photo', extraRoutes: [{ path: '/app/log/text', element: <TextLogPage /> }] });
    await user.upload(screen.getByLabelText('Choose or take a photo'), new File(['x'], 'a.jpg', { type: 'image/jpeg' }));
    const button = await screen.findByRole('button', { name: 'Find foods in picture' });
    expect(button).toBeDisabled();
    await user.click(screen.getByRole('checkbox'));
    await user.click(button);
    expect(await screen.findByLabelText('Quantity for Roti')).toHaveValue(2);
    expect(screen.getByText('Check it')).toBeInTheDocument();
    expect(body).toEqual({ image_base64: 'AAAA', media_type: 'image/jpeg', kind: 'meal', consent: true });
  });

  it('says so when the server cannot read photos', async () => {
    signIn();
    server.use(status(false));
    renderRoute(<PhotoLogPage />);
    expect(await screen.findByText('Photo reading is off')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Find foods in picture' })).not.toBeInTheDocument();
  });

  it('leaves receipt items unticked', async () => {
    signIn();
    renderRoute(<TextLogPage />, {
      path: '/app/log/text',
      initialState: { parsed: { drafts: [draft], unmatched: [] }, source: 'receipt' },
      extraRoutes: [marker('/app', 'Dashboard')],
    });
    expect(screen.getByRole('checkbox', { name: 'Roti' })).not.toBeChecked();
  });
});

describe('voice logging', () => {
  it('puts speech in the box without logging it', async () => {
    signIn();
    let instance: { onresult?: (e: unknown) => void; onend?: () => void } = {};
    vi.stubGlobal(
      'SpeechRecognition',
      class {
        constructor() {
          instance = this as typeof instance;
        }
        start() {}
        stop() {}
        abort() {}
      },
    );
    const { user } = renderRoute(<TextLogPage />);
    await user.click(screen.getByRole('button', { name: 'Speak' }));
    act(() => {
      instance.onresult?.({ results: [[{ transcript: 'two rotis and dal' }]] });
      instance.onend?.();
    });
    expect(screen.getByLabelText('What did you eat?')).toHaveValue('two rotis and dal');
    expect(screen.getByRole('button', { name: 'Speak' })).toBeInTheDocument();
  });

  it('explains when voice is not supported', () => {
    signIn();
    renderRoute(<TextLogPage />);
    expect(screen.getByText(/Voice does not work in this browser/)).toBeInTheDocument();
  });
});
