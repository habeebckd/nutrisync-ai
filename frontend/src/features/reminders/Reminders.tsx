import { useQuery } from '@tanstack/react-query';
import { Bell, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { Button } from '@/components/ui/button';
import { notificationsApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { todayLocal } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';
import type { Reminder } from '@/types/api';

const POLL_MS = 5 * 60_000;

interface Seen {
  day: string;
  shown: string[];
  dismissed: string[];
}

const keyFor = (userId: string) => `nutrisync-reminders-${userId}`;

function readSeen(userId: string): Seen {
  const empty: Seen = { day: todayLocal(), shown: [], dismissed: [] };
  try {
    const s = JSON.parse(localStorage.getItem(keyFor(userId)) ?? 'null') as Seen | null;
    return s && s.day === empty.day && Array.isArray(s.shown) && Array.isArray(s.dismissed) ? s : empty;
  } catch {
    return empty;
  }
}

/** Ids that may be shown: already-shown ones stay, new ones only up to the daily limit. */
export function allowedReminders(items: Reminder[], shown: string[], maxPerDay: number): Reminder[] {
  let room = maxPerDay - shown.length;
  return items.filter((r) => shown.includes(r.id) || room-- > 0);
}

/** Shows due reminders while the app is open. Nothing is sent when it is closed. */
export function Reminders() {
  const userId = useAuthStore((s) => s.user?.id);
  const q = useQuery({
    queryKey: qk.remindersDue,
    queryFn: notificationsApi.due,
    enabled: Boolean(userId),
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: true,
  });
  const [visible, setVisible] = useState<Reminder[]>([]);

  useEffect(() => {
    if (!userId || !q.data) return;
    const seen = readSeen(userId);
    const allowed = allowedReminders(q.data.items, seen.shown, q.data.max_per_day);
    const fresh = allowed.filter((r) => !seen.shown.includes(r.id));
    if (fresh.length > 0) {
      localStorage.setItem(keyFor(userId), JSON.stringify({ ...seen, shown: [...seen.shown, ...fresh.map((r) => r.id)] }));
    }
    setVisible(allowed.filter((r) => !seen.dismissed.includes(r.id)));
    if (document.hidden && 'Notification' in window && Notification.permission === 'granted') {
      fresh.forEach((r) => {
        try {
          new Notification(r.title, { body: r.body, tag: r.id });
        } catch {
          // Some mobile browsers do not allow this; the in-app reminder still shows.
        }
      });
    }
  }, [q.data, userId]);

  if (!userId || visible.length === 0) return null;

  const dismiss = (id: string) => {
    const seen = readSeen(userId);
    localStorage.setItem(keyFor(userId), JSON.stringify({ ...seen, dismissed: [...seen.dismissed, id] }));
    setVisible((v) => v.filter((r) => r.id !== id));
  };

  return (
    <ul aria-label="Reminders" className="mb-4 space-y-2">
      {visible.map((r) => (
        <li key={r.id} className="flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3" role="status">
          <Bell className="size-4 shrink-0 text-primary" aria-hidden />
          <Link to={r.link} onClick={() => dismiss(r.id)} className="min-w-0 flex-1 text-sm hover:underline">
            <span className="block font-medium">{r.title}</span>
            <span className="block text-muted-foreground">{r.body}</span>
          </Link>
          <Button variant="ghost" size="icon" onClick={() => dismiss(r.id)} aria-label={`Dismiss: ${r.title}`}>
            <X />
          </Button>
        </li>
      ))}
    </ul>
  );
}

/** Lets the person choose browser pop-ups; only asks after a click. */
export function BrowserPermission() {
  const supported = 'Notification' in window;
  const [permission, setPermission] = useState<string>(supported ? Notification.permission : 'unsupported');
  return (
    <div className="space-y-2 py-3 text-sm">
      <p className="text-muted-foreground">
        Reminders appear while the app is open. Nothing is sent when it is closed.
      </p>
      {permission === 'default' && (
        <Button variant="outline" size="sm" onClick={() => void Notification.requestPermission().then(setPermission)}>
          Allow browser pop-ups
        </Button>
      )}
      {permission === 'granted' && <p>Browser pop-ups are on.</p>}
      {permission === 'denied' && <p>Browser pop-ups are blocked in your browser settings.</p>}
    </div>
  );
}
