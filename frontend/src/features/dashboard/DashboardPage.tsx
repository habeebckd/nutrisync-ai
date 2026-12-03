import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bot, ChefHat, Droplets, MessageSquareText, PlusCircle, Repeat, Search, ShoppingBag } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { EmptyState, ErrorState, ListSkeleton } from '@/components/feedback/states';
import { EnergyRing, MacroBar, MACROS } from '@/components/nutrition';
import { HEALTH_NOTE, HealthAlertList } from '@/features/log/HealthAlertDialog';
import { RecommendationCard } from '@/components/RecommendationCard';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Alert, Progress, Skeleton, Tabs, TabsList, TabsTrigger } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { ledgerApi, logsApi, recommendationsApi, waterApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog, invalidateAfterWater, qk } from '@/lib/api/queryKeys';
import { fmt, greeting, label, shiftDate, todayLocal } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';
import { toast } from '@/stores/ui';
import type { DailyLedger, MealPeriod, RecommendationMode } from '@/types/api';

import { AddFoodCard } from './AddFoodCard';
import { MissedMealCard } from './MissedMealCard';

type Mode = 'all' | RecommendationMode;

function LedgerCard({ ledger }: { ledger: DailyLedger }) {
  const t = ledger.target;
  return (
    <Card>
      <CardContent className="grid items-center gap-6 pt-5 sm:grid-cols-[auto_1fr]">
        <EnergyRing consumed={ledger.consumed.kcal} target={t.energy_kcal} className="mx-auto" />
        <div className="space-y-3.5">
          {MACROS.map((m) => (
            <MacroBar
              key={m.key}
              label={m.label}
              consumed={ledger.consumed[m.key]}
              target={t[m.key]}
              barClassName={m.bar}
            />
          ))}
          {(ledger.uncertainty.estimated_share > 0 || ledger.uncertainty.unknown_items > 0) && (
            <p className="text-xs text-muted-foreground">
              {Math.round(ledger.uncertainty.estimated_share * 100)}% of today&apos;s values are estimated
              {ledger.uncertainty.unknown_items > 0 && ` · ${ledger.uncertainty.unknown_items} item(s) with unknown nutrition`}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

function RemainingCard({ ledger }: { ledger: DailyLedger }) {
  const r = ledger.remaining;
  const items = [
    { label: 'Energy', value: r.kcal, unit: 'kcal' },
    { label: 'Protein', value: r.protein_g, unit: 'g' },
    { label: 'Carbs', value: r.carbs_g, unit: 'g' },
    { label: 'Fat', value: r.fat_g, unit: 'g' },
    { label: 'Fibre', value: r.fibre_g, unit: 'g' },
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle>Still to go today</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <dl className="grid grid-cols-3 gap-2 sm:grid-cols-5">
          {items.map((i) => (
            <div key={i.label} className="rounded-xl bg-muted px-3 py-2">
              <dt className="text-xs text-muted-foreground">{i.label}</dt>
              <dd className="font-semibold tabular-nums">
                {fmt(i.value)} <span className="text-xs font-normal">{i.unit}</span>
              </dd>
            </div>
          ))}
        </dl>
        {ledger.guidance.length > 0 && (
          <ul className="space-y-1 text-sm text-muted-foreground">
            {ledger.guidance.map((g) => (
              <li key={g}>{g}</li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function NextMealCard({ period }: { period: MealPeriod | null }) {
  const [mode, setMode] = useState<Mode>('all');
  const params = { meal_period: period, mode, limit: 3 };
  const q = useQuery({ queryKey: qk.recommendationsFor(params), queryFn: () => recommendationsApi.get(params) });
  return (
    <section aria-labelledby="next-meal-title" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="next-meal-title" className="text-lg font-semibold">
          Next meal{period ? ` · ${label(period)}` : ''}
        </h2>
        <Tabs value={mode} onValueChange={(v) => setMode(v as Mode)}>
          <TabsList aria-label="How will you eat?">
            <TabsTrigger value="all">All</TabsTrigger>
            <TabsTrigger value="order">
              <ShoppingBag aria-hidden /> Order
            </TabsTrigger>
            <TabsTrigger value="cook">
              <ChefHat aria-hidden /> Cook
            </TabsTrigger>
            <TabsTrigger value="log">
              <PlusCircle aria-hidden /> Log
            </TabsTrigger>
          </TabsList>
        </Tabs>
      </div>
      {q.isPending && (
        <div className="grid gap-3 md:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-44" />
          ))}
        </div>
      )}
      {q.isError && <ErrorState error={q.error} onRetry={() => void q.refetch()} />}
      {q.data && (
        <>
          {q.data.supervision_notice && <Alert variant="warning">{q.data.supervision_notice}</Alert>}
          {q.data.items.length === 0 ? (
            <EmptyState
              title="No suggestions right now"
              description="We could not find options that fit safely. Try another mode, or log what you have."
              action={
                <Button asChild variant="outline" size="sm">
                  <Link to="/app/log">Log a meal</Link>
                </Button>
              }
            />
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              {q.data.items.map((r, i) => (
                <RecommendationCard key={`${r.name}-${i}`} r={r} />
              ))}
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>{q.data.excluded_count > 0 && `${q.data.excluded_count} option(s) hidden by your allergy and diet settings.`}</span>
            <Link to="/app/recommendations" className="font-medium text-primary hover:underline">
              See more suggestions
            </Link>
          </div>
        </>
      )}
    </section>
  );
}

function QuickLog({ period }: { period: MealPeriod | null }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const repeat = useMutation({
    mutationFn: () => logsApi.repeat(shiftDate(todayLocal(), -1), period ?? 'lunch'),
    onSuccess: (logs) => {
      void invalidateAfterFoodLog(qc);
      toast({ title: 'Repeated', description: `${logs?.length ?? 0} item(s) copied from yesterday.`, variant: 'success' });
    },
    onError: (e) => toast({ title: 'Nothing repeated', description: errorMessage(e), variant: 'error' }),
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Quick log</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Button variant="outline" onClick={() => navigate('/app/log')}>
          <Search /> Search
        </Button>
        <Button variant="outline" onClick={() => navigate('/app/log/text')}>
          <MessageSquareText /> Type it
        </Button>
        <Button variant="outline" onClick={() => navigate('/app/log/photo')}>
          <PlusCircle /> Photo
        </Button>
        <Button variant="outline" onClick={() => repeat.mutate()} loading={repeat.isPending} disabled={!period}>
          <Repeat /> Repeat
        </Button>
      </CardContent>
    </Card>
  );
}

function WaterCard({ ledger }: { ledger: DailyLedger }) {
  const qc = useQueryClient();
  const add = useMutation({
    mutationFn: (ml: number) => waterApi.add(ml),
    onSuccess: () => void invalidateAfterWater(qc),
    onError: (e) => toast({ title: 'Could not add water', description: errorMessage(e), variant: 'error' }),
  });
  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle className="flex items-center gap-2">
          <Droplets className="size-4 text-water" aria-hidden /> Water
        </CardTitle>
        <Link to="/app/water" className="text-sm font-medium text-primary hover:underline">
          Details
        </Link>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm tabular-nums">
          <span className="text-xl font-semibold">{fmt(ledger.water_ml / 1000, 2)} L</span>{' '}
          <span className="text-muted-foreground">of {fmt(ledger.target.water_ml / 1000, 1)} L</span>
        </p>
        <Progress value={ledger.water_ml} max={ledger.target.water_ml || 1} barClassName="bg-water" label="Water today" />
        <div className="flex gap-2">
          {[250, 500].map((ml) => (
            <Button key={ml} size="sm" variant="secondary" onClick={() => add.mutate(ml)} disabled={add.isPending}>
              + {ml} ml
            </Button>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const ledger = useQuery({ queryKey: qk.ledgerFor('today'), queryFn: ledgerApi.today });
  const first = user?.full_name?.split(' ')[0] ?? 'there';

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          {greeting()}, {first}
        </h1>
        <p className="text-sm text-muted-foreground">
          {ledger.data?.current_meal_period ? (
            <>
              It&apos;s <Badge className="align-middle">{label(ledger.data.current_meal_period)}</Badge> time
            </>
          ) : (
            "Here's your day so far"
          )}
        </p>
      </div>

      {ledger.isPending && <ListSkeleton rows={2} />}
      {ledger.isError && <ErrorState error={ledger.error} onRetry={() => void ledger.refetch()} title="We could not load today" />}
      {ledger.data && (
        <>
          {ledger.data.target.restricted && (
            <Alert variant="warning" title="Professional guidance recommended">
              {ledger.data.target.restriction_reason ?? 'Your targets are set to maintenance.'} Please speak with a doctor or
              registered dietitian for personalised advice.
            </Alert>
          )}
          <MissedMealCard ledger={ledger.data} />
          <AddFoodCard />
          {(ledger.data.health_alerts ?? []).length > 0 && (
            <Card role="region" aria-labelledby="health-title" className="border-warning">
              <CardHeader>
                <CardTitle id="health-title">Health alert for today</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <HealthAlertList alerts={ledger.data.health_alerts ?? []} />
                <p className="text-xs text-muted-foreground">{HEALTH_NOTE}</p>
              </CardContent>
            </Card>
          )}
          <LedgerCard ledger={ledger.data} />
          <RemainingCard ledger={ledger.data} />
          <NextMealCard period={ledger.data.current_meal_period ?? null} />
          <div className="grid gap-4 md:grid-cols-2">
            <QuickLog period={ledger.data.current_meal_period ?? null} />
            <WaterCard ledger={ledger.data} />
          </div>
        </>
      )}

      <Card className="flex flex-wrap items-center justify-between gap-3 p-5">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-accent text-accent-foreground">
            <Bot className="size-5" aria-hidden />
          </span>
          <div>
            <p className="font-medium">Not sure what to eat?</p>
            <p className="text-sm text-muted-foreground">Ask the assistant — it explains and drafts, you decide.</p>
          </div>
        </div>
        <Button asChild>
          <Link to="/app/ai">Ask AI</Link>
        </Button>
      </Card>
    </div>
  );
}
