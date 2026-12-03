import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Search, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router';
import { ConfidenceChip, EmptyState, QueryView } from '@/components/feedback/states';
import { NutrientLine } from '@/components/nutrition';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { Input, Select, Textarea } from '@/components/ui/input';
import { Alert, PageHeader } from '@/components/ui/misc';
import { FoodRow, useDebounced } from '@/features/foods/pages';
import { errorMessage } from '@/lib/api/client';
import { foodsApi, logsApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog, qk } from '@/lib/api/queryKeys';
import { label } from '@/lib/utils';
import { toast } from '@/stores/ui';
import { type CreateFoodLogRequest, type FoodLogDraft, type FoodPlace, type LogInputSource, MEAL_PERIODS, type MealPeriod, type ParseTextResponse } from '@/types/api';
import { LogFoodForm } from './LogFoodForm';
import { LogNav } from './LogNav';
import { VoiceButton } from './VoiceButton';

export function ManualLogPage() {
  const [q, setQ] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const debounced = useDebounced(q.trim());
  const params = { q: debounced, page: 1, page_size: 15 };
  const foods = useQuery({
    queryKey: qk.foods(params),
    queryFn: () => foodsApi.search(params),
    enabled: debounced.length >= 2,
  });

  return (
    <div>
      <PageHeader title="Log food" description="Search, pick a serving and how much you ate." />
      <LogNav />
      <div className="relative mb-4">
        <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <Input
          aria-label="Search foods to log"
          placeholder="Search foods, e.g. roti, dal, idli"
          className="pl-10"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          autoFocus
        />
      </div>
      {debounced.length < 2 ? (
        <EmptyState icon={Search} title="Start typing to search" description="Use local names too — dahi, curd and yoghurt all work." />
      ) : (
        <QueryView
          query={foods}
          isEmpty={(d) => d.items.length === 0}
          empty={
            <EmptyState
              title="No matches"
              description="Try another name, or describe the meal in your own words."
              action={
                <Button asChild variant="outline" size="sm">
                  <NavLink to="/app/log/text">Type it instead</NavLink>
                </Button>
              }
            />
          }
        >
          {(d) => (
            <ul className="space-y-2" aria-label="Search results">
              {d.items.map((f) => (
                <FoodRow
                  key={f.id}
                  food={f}
                  action={
                    <Button size="sm" variant="secondary" onClick={() => setSelected(f.id)} aria-label={`Log ${f.name}`}>
                      <Plus /> Log
                    </Button>
                  }
                />
              ))}
            </ul>
          )}
        </QueryView>
      )}
      <Dialog open={selected !== null} onOpenChange={(o) => !o && setSelected(null)}>
        <DialogContent title="Log food">{selected && <LogFoodForm foodId={selected} onDone={() => setSelected(null)} />}</DialogContent>
      </Dialog>
    </div>
  );
}

interface EditableDraft extends FoodLogDraft {
  key: string;
  include: boolean;
}

interface TextLogState {
  text?: string;
  parsed?: ParseTextResponse;
  source?: LogInputSource;
  period?: MealPeriod;
  place?: FoodPlace;
}

/** Receipt lines start unticked: buying food is not eating it. */
const toEditable = (res: ParseTextResponse, source?: LogInputSource): EditableDraft[] =>
  res.drafts.map((d, i) => ({ ...d, key: `${i}-${d.name}`, include: d.food_id !== null && source !== 'receipt' }));

export function TextLogPage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const given = location.state as TextLogState | null;
  const [text, setText] = useState<string>(given?.text ?? '');
  const [source, setSource] = useState<LogInputSource>(given?.source ?? 'ai_text');
  const [period, setPeriod] = useState<MealPeriod | ''>(given?.period ?? '');
  const [place, setPlace] = useState<FoodPlace | ''>(given?.place ?? '');
  const [drafts, setDrafts] = useState<EditableDraft[] | null>(() => (given?.parsed ? toEditable(given.parsed, given.source) : null));
  const [unmatched, setUnmatched] = useState<string[]>(given?.parsed?.unmatched ?? []);

  const parse = useMutation({
    mutationFn: (t: string) => logsApi.parseText(t),
    onSuccess: (res) => {
      if (source !== 'voice') setSource('ai_text');
      setDrafts(toEditable(res));
      setUnmatched(res.unmatched);
    },
  });

  const confirm = useMutation({
    mutationFn: async (items: EditableDraft[]) => {
      const failed: { key: string; error: unknown }[] = [];
      for (const d of items) {
        const body: CreateFoodLogRequest = {
          ...(d.food_id
            ? { food_id: d.food_id }
            : { custom_name: d.name, custom_nutrients: d.nutrients ?? { kcal: null, protein_g: null, carbs_g: null, fat_g: null, fibre_g: null } }),
          quantity: d.quantity,
          unit: d.unit,
          meal_period: period || d.meal_period || undefined,
          status: 'confirmed',
          source,
          place: place || undefined,
        };
        try {
          await logsApi.create(body);
        } catch (error) {
          failed.push({ key: d.key, error });
        }
      }
      return { saved: items.length - failed.length, failed };
    },
    onSuccess: ({ saved, failed }, items) => {
      void invalidateAfterFoodLog(qc);
      if (saved > 0) toast({ title: `Logged ${saved} item(s)`, variant: 'success' });
      if (failed.length === 0) {
        navigate('/app');
        return;
      }
      // Keep only what was not saved, so trying again cannot log anything twice.
      const left = new Set(failed.map((f) => f.key));
      const tried = new Set(items.map((i) => i.key));
      setDrafts((ds) => ds?.filter((d) => !tried.has(d.key) || left.has(d.key)) ?? null);
      toast({ title: `${failed.length} item(s) not logged`, description: errorMessage(failed[0]?.error), variant: 'error' });
    },
  });

  const update = (key: string, patch: Partial<EditableDraft>) =>
    setDrafts((ds) => ds?.map((d) => (d.key === key ? { ...d, ...patch } : d)) ?? null);
  /** Home and shop dishes we do not know can still be recorded, with or without calories. */
  const addUnknown = (name: string) => {
    setUnmatched((all) => all.filter((x) => x !== name));
    setDrafts((ds) => [
      ...(ds ?? []),
      {
        key: `own-${name}`, include: true, food_id: null, name: name.slice(0, 200), quantity: 1, unit: 'plate',
        nutrients: null, confidence: 'unknown', meal_period: period || null, warnings: [],
      } as EditableDraft,
    ]);
  };
  const chosen = drafts?.filter((d) => d.include && d.quantity > 0) ?? [];

  return (
    <div>
      <PageHeader title="Log food" description="Describe what you ate in your own words. Nothing is saved until you confirm." />
      <LogNav />
      <Card>
        <CardContent className="space-y-3 pt-5">
          <label htmlFor="meal-text" className="text-sm font-medium">
            What did you eat?
          </label>
          <Textarea
            id="meal-text"
            placeholder="2 rotis, dal and a bowl of curd"
            value={text}
            maxLength={500}
            onChange={(e) => {
              setText(e.target.value);
              if (source !== 'voice') setSource('ai_text');
            }}
          />
          <VoiceButton
            onText={(spoken) => {
              setText((t) => `${t} ${spoken}`.trim().slice(0, 500));
              setSource('voice');
            }}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Select aria-label="Meal" className="w-auto" value={period} onChange={(e) => setPeriod(e.target.value as MealPeriod | '')}>
              <option value="">Auto-detect meal</option>
              {MEAL_PERIODS.map((p) => (
                <option key={p} value={p}>
                  {label(p)}
                </option>
              ))}
            </Select>
            <Select aria-label="Where was it from?" className="w-auto" value={place} onChange={(e) => setPlace(e.target.value as FoodPlace | '')}>
              <option value="">Where from? (optional)</option>
              <option value="home">Home food</option>
              <option value="shop">Bought from a shop</option>
              <option value="restaurant">Restaurant</option>
            </Select>
            <Button onClick={() => parse.mutate(text.trim())} disabled={text.trim().length < 2} loading={parse.isPending}>
              Find foods
            </Button>
          </div>
          {parse.isError && <Alert variant="danger">{errorMessage(parse.error)}</Alert>}
        </CardContent>
      </Card>

      {drafts && (
        <section aria-labelledby="drafts-title" className="mt-5 space-y-3">
          <h2 id="drafts-title" className="text-lg font-semibold">
            Check and edit
          </h2>
          {drafts.length === 0 && <EmptyState title="We could not match anything" description="Try simpler words, or search instead." />}
          <ul className="space-y-2">
            {drafts.map((d) => (
              <li key={d.key} className="rounded-xl border border-border bg-card p-3.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <label className="flex items-center gap-2 font-medium">
                    <input
                      type="checkbox"
                      className="size-4 accent-[var(--primary)]"
                      checked={d.include}
                      onChange={(e) => update(d.key, { include: e.target.checked })}
                    />
                    {d.name}
                  </label>
                  <div className="flex items-center gap-1.5">
                    <ConfidenceChip confidence={d.confidence} />
                    {!d.food_id && <Badge variant="muted">Not in catalogue</Badge>}
                    <Button variant="ghost" size="icon" aria-label={`Remove ${d.name}`} onClick={() => setDrafts((ds) => ds?.filter((x) => x.key !== d.key) ?? null)}>
                      <Trash2 />
                    </Button>
                  </div>
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <Input
                    type="number"
                    min="0"
                    step="0.5"
                    aria-label={`Quantity for ${d.name}`}
                    className="h-9 w-24"
                    value={d.quantity}
                    onChange={(e) => update(d.key, { quantity: Number(e.target.value) })}
                  />
                  <Input
                    aria-label={`Unit for ${d.name}`}
                    className="h-9 w-32"
                    value={d.unit}
                    onChange={(e) => update(d.key, { unit: e.target.value })}
                  />
                  {!d.food_id && (
                    <Input
                      type="number"
                      min="0"
                      max="10000"
                      aria-label={`Total calories for ${d.name} (optional)`}
                      placeholder="kcal, if known"
                      className="h-9 w-36"
                      value={d.nutrients?.kcal ?? ''}
                      onChange={(e) =>
                        update(d.key, {
                          nutrients: {
                            ...(d.nutrients ?? { protein_g: null, carbs_g: null, fat_g: null, fibre_g: null }),
                            kcal: e.target.value === '' ? null : Math.min(10000, Math.max(0, Number(e.target.value))),
                          },
                        })
                      }
                    />
                  )}
                  {d.nutrients && <NutrientLine n={d.nutrients} className="text-xs" />}
                </div>
                {d.warnings && d.warnings.length > 0 && (
                  <ul className="mt-2 list-disc pl-5 text-xs text-muted-foreground" aria-label={`Notes for ${d.name}`}>
                    {d.warnings.map((w) => (
                      <li key={w}>{w}</li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
          {unmatched.length > 0 && (
            <Alert variant="info" title="Not recognised">
              <p>We do not have these in our food list. Add them anyway, or look for another name in search.</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {unmatched.map((u) => (
                  <Button key={u} size="sm" variant="outline" onClick={() => addUnknown(u)}>
                    <Plus /> Add {u}
                  </Button>
                ))}
              </div>
            </Alert>
          )}
          <Button className="w-full sm:w-auto" disabled={chosen.length === 0} loading={confirm.isPending} onClick={() => confirm.mutate(chosen)}>
            Confirm and log {chosen.length} item(s)
          </Button>
        </section>
      )}
    </div>
  );
}
