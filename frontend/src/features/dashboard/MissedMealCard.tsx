import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Clock, Repeat } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Alert } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { logsApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog } from '@/lib/api/queryKeys';
import { label, shiftDate } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';
import { toast } from '@/stores/ui';
import type { DailyLedger, MealPeriod } from '@/types/api';

/** "I didn't eat" answers, kept on this device for one day only. */
const storageKey = (userId: string) => `nutrisync-skipped-${userId}`;

function readSkipped(userId: string, date: string): MealPeriod[] {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey(userId)) ?? 'null') as { date: string; meals: MealPeriod[] } | null;
    return saved?.date === date && Array.isArray(saved.meals) ? saved.meals : [];
  } catch {
    return [];
  }
}

/** Asks about main meals whose time has passed with nothing logged, earliest first. */
export function MissedMealCard({ ledger }: { ledger: DailyLedger }) {
  const userId = useAuthStore((s) => s.user?.id) ?? '';
  const date = ledger.local_date;
  const [, refresh] = useState(0);
  const skipped = readSkipped(userId, date);
  const open = (ledger.missed_meal_periods ?? []).filter((p) => !skipped.includes(p));
  const period = open[0];
  if (!period) return null;

  const skip = () => {
    try {
      localStorage.setItem(storageKey(userId), JSON.stringify({ date, meals: [...skipped, period] }));
    } catch {
      toast({ title: 'Could not save that answer on this device', variant: 'error' });
    }
    refresh((n) => n + 1);
  };
  return <MissedMealQuestion key={period} period={period} date={date} more={open.length - 1} onSkip={skip} />;
}

function MissedMealQuestion({ period, date, more, onSkip }: { period: MealPeriod; date: string; more: number; onSkip: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [text, setText] = useState('');
  const meal = label(period).toLowerCase();
  const find = useMutation({
    mutationFn: () => logsApi.parseText(text.trim()),
    onSuccess: (parsed) => navigate('/app/log/text', { state: { text: text.trim(), parsed, period } }),
  });
  const repeat = useMutation({
    mutationFn: () => logsApi.repeat(shiftDate(date, -1), period),
    onSuccess: (logs) => {
      if (!logs?.length) {
        toast({ title: `No ${meal} logged yesterday` });
        return;
      }
      void invalidateAfterFoodLog(qc);
      toast({ title: `Logged ${meal}`, description: `${logs.length} item(s) copied from yesterday.`, variant: 'success' });
    },
    onError: (e) => toast({ title: 'Nothing copied', description: errorMessage(e), variant: 'error' }),
  });
  const busy = find.isPending || repeat.isPending;

  return (
    <Card role="region" aria-labelledby="missed-meal-title" className="border-primary/40">
      <CardHeader>
        <CardTitle id="missed-meal-title" className="flex items-center gap-2">
          <Clock className="size-4 text-primary" aria-hidden /> What did you have for {meal}?
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">
          Nothing is logged for {meal} today.{more > 0 && ` We'll ask about ${more} more meal${more === 1 ? '' : 's'} next.`}
        </p>
        <form
          className="flex flex-col gap-2 sm:flex-row"
          onSubmit={(e) => {
            e.preventDefault();
            if (!busy && text.trim().length >= 2) find.mutate();
          }}
        >
          <Input
            aria-label={`What you had for ${meal}`}
            placeholder="2 idlis and sambar"
            maxLength={500}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <Button type="submit" disabled={text.trim().length < 2 || busy} loading={find.isPending}>
            Find foods
          </Button>
        </form>
        {find.isError && <Alert variant="danger">{errorMessage(find.error)}</Alert>}
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => repeat.mutate()} disabled={busy} loading={repeat.isPending}>
            <Repeat /> Same as yesterday
          </Button>
          <Button size="sm" variant="ghost" onClick={onSkip} disabled={busy}>
            I didn&apos;t eat {meal}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
