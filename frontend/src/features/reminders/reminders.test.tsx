import { screen } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { API, server } from '@/test/server';
import { renderRoute, signIn, testUser } from '@/test/utils';
import type { Reminder } from '@/types/api';
import { allowedReminders, Reminders } from './Reminders';

const make = (id: string): Reminder => ({ id, kind: 'water', title: `Title ${id}`, body: 'Body', link: '/app/water' });
const serve = (ids: string[], max_per_day = 4) =>
  server.use(http.get(`${API}/notifications/due`, () => HttpResponse.json({ max_per_day, items: ids.map(make) })));

beforeEach(() => localStorage.clear());

describe('reminders', () => {
  it('respects the daily limit but keeps ones already shown', () => {
    expect(allowedReminders(['a', 'b', 'c'].map(make), [], 2).map((r) => r.id)).toEqual(['a', 'b']);
    expect(allowedReminders(['a', 'b'].map(make), ['b', 'old'], 2).map((r) => r.id)).toEqual(['b']);
  });

  it('stays dismissed after reopening the app', async () => {
    signIn();
    serve(['a']);
    const first = renderRoute(<Reminders />);
    await first.user.click(await screen.findByRole('button', { name: 'Dismiss: Title a' }));
    expect(screen.queryByText('Title a')).not.toBeInTheDocument();
    first.unmount();

    serve(['a', 'b']);
    renderRoute(<Reminders />);
    expect(await screen.findByText('Title b')).toBeInTheDocument();
    expect(screen.queryByText('Title a')).not.toBeInTheDocument();
  });

  it('does not share dismissals between accounts', async () => {
    signIn();
    serve(['a']);
    const first = renderRoute(<Reminders />);
    await first.user.click(await screen.findByRole('button', { name: 'Dismiss: Title a' }));
    first.unmount();
    signIn(testUser({ id: 'u2' }));
    renderRoute(<Reminders />);
    expect(await screen.findByText('Title a')).toBeInTheDocument();
  });
});
