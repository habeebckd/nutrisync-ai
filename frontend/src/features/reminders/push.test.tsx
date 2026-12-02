import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import * as push from '@/lib/push';
import { API, server } from '@/test/server';
import { renderRoute, signIn } from '@/test/utils';
import { PushToggle } from './PushToggle';

const serve = (available: boolean) =>
  server.use(http.get(`${API}/notifications/push`, () => HttpResponse.json({ available, public_key: available ? 'KEY' : null })));

describe('push reminders', () => {
  it('turns on only after a click', async () => {
    signIn();
    serve(true);
    vi.spyOn(push, 'pushSupported').mockReturnValue(true);
    vi.spyOn(push, 'currentPush').mockResolvedValue(null);
    const enable = vi.spyOn(push, 'enablePush').mockResolvedValue();
    const { user } = renderRoute(<PushToggle />);
    const button = await screen.findByRole('button', { name: 'Turn on on this device' });
    expect(enable).not.toHaveBeenCalled();
    await user.click(button);
    expect(enable).toHaveBeenCalledWith('KEY');
  });

  it('says when the server is not set up', async () => {
    signIn();
    serve(false);
    vi.spyOn(push, 'pushSupported').mockReturnValue(true);
    vi.spyOn(push, 'currentPush').mockResolvedValue(null);
    renderRoute(<PushToggle />);
    expect(await screen.findByText(/not set up on this server/)).toBeInTheDocument();
  });
});
