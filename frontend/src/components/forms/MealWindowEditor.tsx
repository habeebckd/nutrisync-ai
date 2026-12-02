import { Moon } from 'lucide-react';
import { Switch } from '@/components/ui/misc';
import { cn, label } from '@/lib/utils';
import type { MealWindow } from '@/types/api';

export type MealWindowErrors = Partial<Record<number, { start_time?: string; end_time?: string }>>;

const crossesMidnight = (w: MealWindow) => w.end_time < w.start_time;

/** Edit meal windows (one per period). Windows may cross midnight. */
export function MealWindowEditor({
  value,
  onChange,
  errors,
  rootError,
}: {
  value: MealWindow[];
  onChange: (v: MealWindow[]) => void;
  errors?: MealWindowErrors;
  rootError?: string;
}) {
  const update = (i: number, patch: Partial<MealWindow>) =>
    onChange(value.map((w, idx) => (idx === i ? { ...w, ...patch } : w)));

  return (
    <fieldset>
      <legend className="mb-1 text-sm font-medium">Meal windows</legend>
      <p className="mb-3 text-xs text-muted-foreground">
        We use these to know which meal is coming up. Turn off meals you usually skip.
      </p>
      <ul className="divide-y divide-border rounded-xl border border-border">
        {value.map((w, i) => {
          const rowErr = errors?.[i];
          const name = label(w.meal_period);
          return (
            <li key={w.meal_period} className={cn('flex flex-wrap items-center gap-3 p-3', !w.enabled && 'opacity-70')}>
              <div className="flex min-w-36 flex-1 items-center gap-3">
                <Switch
                  checked={w.enabled}
                  onCheckedChange={(enabled) => update(i, { enabled })}
                  aria-label={`${name} enabled`}
                />
                <span className="text-sm font-medium">{name}</span>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="time"
                  aria-label={`${name} start time`}
                  value={w.start_time}
                  disabled={!w.enabled}
                  onChange={(e) => update(i, { start_time: e.target.value })}
                  aria-invalid={rowErr?.start_time ? true : undefined}
                  className="h-9 rounded-lg border border-input bg-card px-2 text-sm focus-visible:outline-2 focus-visible:outline-ring aria-[invalid=true]:border-destructive"
                />
                <span className="text-muted-foreground" aria-hidden>
                  –
                </span>
                <input
                  type="time"
                  aria-label={`${name} end time`}
                  value={w.end_time}
                  disabled={!w.enabled}
                  onChange={(e) => update(i, { end_time: e.target.value })}
                  aria-invalid={rowErr?.end_time ? true : undefined}
                  className="h-9 rounded-lg border border-input bg-card px-2 text-sm focus-visible:outline-2 focus-visible:outline-ring aria-[invalid=true]:border-destructive"
                />
                {w.enabled && crossesMidnight(w) && (
                  <span className="inline-flex items-center gap-1 text-xs text-muted-foreground" title="Crosses midnight">
                    <Moon className="size-3.5" aria-hidden /> next day
                  </span>
                )}
              </div>
              {(rowErr?.start_time || rowErr?.end_time) && (
                <p role="alert" className="w-full text-xs font-medium text-destructive">
                  {name}: {rowErr.start_time ?? rowErr.end_time}
                </p>
              )}
            </li>
          );
        })}
      </ul>
      {rootError && (
        <p role="alert" className="mt-1.5 text-xs font-medium text-destructive">
          {rootError}
        </p>
      )}
    </fieldset>
  );
}
