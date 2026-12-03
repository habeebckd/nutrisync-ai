import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, ArrowLeft, Search, ShieldCheck, ShieldX } from 'lucide-react';
import type * as React from 'react';
import { useEffect, useState } from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router';
import { ConfidenceChip, EmptyState, ErrorState, ListSkeleton, QueryView } from '@/components/feedback/states';
import { FoodImage } from '@/components/FoodImage';
import { NutrientGrid, NutrientLine } from '@/components/nutrition';
import { RecommendationCard } from '@/components/RecommendationCard';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { Input, Select } from '@/components/ui/input';
import { Alert, PageHeader } from '@/components/ui/misc';
import { LogFoodForm } from '@/features/log/LogFoodForm';
import { foodsApi, recommendationsApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { allergenLabel, label } from '@/lib/utils';
import { DIET_TYPES, MEAL_PERIODS, type FoodSummary, type MealPeriod, type Nutrients, type RecommendationMode, type SafetyResult } from '@/types/api';

export function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function scaleNutrients(n: Nutrients, factor: number): Nutrients {
  const f = (v: number | null) => (v === null ? null : Math.round(v * factor * 10) / 10);
  return { kcal: f(n.kcal), protein_g: f(n.protein_g), carbs_g: f(n.carbs_g), fat_g: f(n.fat_g), fibre_g: f(n.fibre_g) };
}

export function FoodRow({ food, action }: { food: FoodSummary; action?: React.ReactNode }) {
  return (
    <li className="flex items-center justify-between gap-3 rounded-xl border border-border bg-card p-3.5">
      <FoodImage kind="foods" id={food.id} name={food.name} category={food.category} className="size-14 shrink-0 rounded-lg" />
      <div className="min-w-0 flex-1">
        <Link to={`/app/foods/${food.id}`} className="font-medium hover:underline">
          {food.name}
        </Link>
        <div className="mt-0.5 flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">
            {food.default_serving ? `${food.default_serving.label} · ` : 'per 100 g · '}
          </span>
          <NutrientLine
            className="text-xs"
            n={food.default_serving ? scaleNutrients(food.per_100g, food.default_serving.grams / 100) : food.per_100g}
          />
          <ConfidenceChip confidence={food.confidence} />
        </div>
      </div>
      {action}
    </li>
  );
}

export function DiscoverPage() {
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState(params.get('q') ?? '');
  const diet = params.get('diet_type') ?? '';
  const debounced = useDebounced(q.trim());
  const search = { q: debounced, diet_type: diet, page: 1, page_size: 20 };
  const foods = useQuery({ queryKey: qk.foods(search), queryFn: () => foodsApi.search(search) });

  return (
    <div>
      <PageHeader
        title="Discover"
        description="Search Indian foods and see nutrition, servings and whether they suit you."
        actions={
          <Button asChild variant="outline" size="sm">
            <Link to="/app/recommendations">Suggestions for me</Link>
          </Button>
        }
      />
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input
            aria-label="Search foods"
            placeholder="Try dal, poha, paneer…"
            className="pl-10"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setParams((p) => {
                p.set('q', e.target.value);
                return p;
              }, { replace: true });
            }}
          />
        </div>
        <Select
          aria-label="Diet filter"
          className="sm:w-48"
          value={diet}
          onChange={(e) =>
            setParams((p) => {
              if (e.target.value) p.set('diet_type', e.target.value);
              else p.delete('diet_type');
              return p;
            })
          }
        >
          <option value="">Any diet</option>
          {DIET_TYPES.map((d) => (
            <option key={d} value={d}>
              {label(d)}
            </option>
          ))}
        </Select>
      </div>
      <QueryView
        query={foods}
        isEmpty={(d) => d.items.length === 0}
        empty={<EmptyState icon={Search} title="No foods found" description="Try a different spelling or a local name." />}
      >
        {(d) => (
          <>
            <p className="mb-2 text-xs text-muted-foreground">{d.total} result(s)</p>
            <ul className="space-y-2">
              {d.items.map((f) => (
                <FoodRow key={f.id} food={f} />
              ))}
            </ul>
          </>
        )}
      </QueryView>
    </div>
  );
}

const safetyMeta: Record<SafetyResult['verdict'] | 'escalate', { variant: 'success' | 'warning' | 'danger'; title: string; Icon: typeof ShieldCheck }> = {
  ok: { variant: 'success', title: 'No known conflict with your allergies or diet', Icon: ShieldCheck },
  warn: { variant: 'warning', title: 'Check before eating', Icon: AlertTriangle },
  exclude: { variant: 'danger', title: 'Not suitable for you', Icon: ShieldX },
  escalate: { variant: 'danger', title: 'Please check with a professional', Icon: ShieldX },
};

export function SafetyPanel({ foodId }: { foodId: string }) {
  const q = useQuery({ queryKey: qk.foodSafety(foodId), queryFn: () => foodsApi.safety(foodId) });
  if (q.isPending) return <ListSkeleton rows={1} />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => void q.refetch()} title="Safety check unavailable" />;
  return <SafetyAlert result={q.data} />;
}

export function SafetyAlert({ result }: { result: SafetyResult }) {
  const meta = safetyMeta[result.escalate && result.verdict !== 'exclude' ? 'escalate' : result.verdict] ?? safetyMeta.warn;
  const lines = [...(result.reasons ?? []), ...(result.warnings ?? [])];
  return (
    <Alert variant={meta.variant} title={meta.title} role="status">
      {lines.length > 0 && (
        <ul className="mt-1 list-disc space-y-0.5 pl-4">
          {lines.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      )}
      <p className="mt-1 text-xs opacity-90">Medication interaction checks are limited and not comprehensive.</p>
    </Alert>
  );
}

export function FoodDetailPage() {
  const { id = '' } = useParams();
  const location = useLocation();
  const [open, setOpen] = useState(Boolean((location.state as { log?: boolean } | null)?.log));
  const food = useQuery({ queryKey: qk.food(id), queryFn: () => foodsApi.get(id) });

  return (
    <div className="space-y-4">
      <Button asChild variant="ghost" size="sm">
        <Link to="/app/discover">
          <ArrowLeft /> Discover
        </Link>
      </Button>
      <QueryView query={food}>
        {(f) => (
          <>
            <PageHeader
              title={f.name}
              description={[f.cuisine, f.category, label(f.diet_type)].filter(Boolean).join(' · ')}
              actions={<Button onClick={() => setOpen(true)}>Log this food</Button>}
            />
            <FoodImage kind="foods" id={f.id} name={f.name} category={f.category} credit className="h-56 w-full rounded-card sm:h-72" />
            <SafetyPanel foodId={f.id} />
            <Card>
              <CardHeader className="flex-row items-center justify-between">
                <CardTitle>Nutrition per 100 g</CardTitle>
                <ConfidenceChip confidence={f.confidence} />
              </CardHeader>
              <CardContent className="space-y-2">
                <NutrientGrid n={f.per_100g} />
                <p className="text-xs text-muted-foreground">
                  Source: {f.data_source ?? 'Unknown'}
                  {f.source_ref ? ` (${f.source_ref})` : ''}. Values shown as — are unknown.
                </p>
              </CardContent>
            </Card>
            {f.servings.length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle>Servings</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="flex flex-wrap gap-2">
                    {f.servings.map((s) => (
                      <li key={`${s.unit}-${s.label}`}>
                        <Badge variant="muted">
                          {s.label} = {s.grams} g
                        </Badge>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            )}
            <Card>
              <CardHeader>
                <CardTitle>Allergens and ingredients</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {f.allergen_status === 'unknown' ? (
                  <Alert variant="warning">Allergen information unknown — not verified safe.</Alert>
                ) : f.allergens.length ? (
                  <ul className="flex flex-wrap gap-2">
                    {f.allergens.map((a) => (
                      <li key={a.allergen_code}>
                        <Badge variant={a.presence === 'contains' ? 'danger' : 'warning'}>
                          {a.presence === 'contains' ? 'Contains' : 'May contain'} {allergenLabel(a.allergen_code)}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-muted-foreground">No allergens declared for this food.</p>
                )}
                {f.ingredients.length > 0 && (
                  <p className="text-muted-foreground">Ingredients: {f.ingredients.map((i) => i.ingredient_name).join(', ')}</p>
                )}
                {f.aliases.length > 0 && (
                  <p className="text-muted-foreground">
                    Also known as: {f.aliases.map((a) => (typeof a === 'string' ? a : a.alias)).join(', ')}
                  </p>
                )}
              </CardContent>
            </Card>
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogContent title="Log food">
                <LogFoodForm foodId={f.id} onDone={() => setOpen(false)} />
              </DialogContent>
            </Dialog>
          </>
        )}
      </QueryView>
    </div>
  );
}

export function RecommendationsPage() {
  const [period, setPeriod] = useState<MealPeriod | ''>('');
  const [mode, setMode] = useState<'all' | RecommendationMode>('all');
  const params = { meal_period: period || null, mode, limit: 12 };
  const q = useQuery({ queryKey: qk.recommendationsFor(params), queryFn: () => recommendationsApi.get(params) });
  return (
    <div>
      <PageHeader title="Suggestions" description="Options that fit what you still need today, after safety checks." />
      <div className="mb-4 flex flex-wrap gap-2">
        <Select aria-label="Meal" className="w-auto" value={period} onChange={(e) => setPeriod(e.target.value as MealPeriod | '')}>
          <option value="">Current meal</option>
          {MEAL_PERIODS.map((p) => (
            <option key={p} value={p}>
              {label(p)}
            </option>
          ))}
        </Select>
        <Select aria-label="Mode" className="w-auto" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
          <option value="all">Order, cook or log</option>
          <option value="order">Order</option>
          <option value="cook">Cook</option>
          <option value="log">Log</option>
        </Select>
      </div>
      <QueryView query={q}>
        {(d) => (
          <div className="space-y-4">
            {d.supervision_notice && <Alert variant="warning">{d.supervision_notice}</Alert>}
            {d.items.length === 0 ? (
              <EmptyState title="No safe suggestions found" description="Try a different meal or mode. If this keeps happening, a professional can help plan meals." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {d.items.map((r, i) => (
                  <RecommendationCard key={`${r.name}-${i}`} r={r} />
                ))}
              </div>
            )}
            {d.excluded_count > 0 && (
              <p className="text-xs text-muted-foreground">{d.excluded_count} option(s) were hidden by your allergy and diet settings.</p>
            )}
          </div>
        )}
      </QueryView>
    </div>
  );
}
