import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronLeft, ChevronRight, Droplets, Pencil, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, useSearchParams } from 'react-router';
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { z } from 'zod';
import { ConfidenceChip, EmptyState, QueryView } from '@/components/feedback/states';
import { EnergyRing, MacroBar, MACROS } from '@/components/nutrition';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { Field } from '@/components/ui/field';
import { Input, Select } from '@/components/ui/input';
import { PageHeader, Progress, Tabs, TabsList, TabsTrigger } from '@/components/ui/misc';
import { FRACTIONS, useConfirmLog, useDeleteLog, useUpdateLog } from '@/features/log/hooks';
import { optionalNumber } from '@/features/onboarding/schemas';
import { errorMessage } from '@/lib/api/client';
import { analyticsApi, ledgerApi, logsApi, metricsApi, waterApi } from '@/lib/api/endpoints';
import { invalidateAfterWater, qk } from '@/lib/api/queryKeys';
import { fmt, formatDate, formatTime, label, shiftDate, todayLocal } from '@/lib/utils';
import { toast } from '@/stores/ui';
import { type FoodLog, MEAL_PERIODS, type MealPeriod } from '@/types/api';

function DatePager({ date, onChange }: { date: string; onChange: (d: string) => void }) {
  const today = todayLocal();
  return (
    <div className="flex items-center gap-1">
      <Button variant="outline" size="icon" aria-label="Previous day" onClick={() => onChange(shiftDate(date, -1))}>
        <ChevronLeft />
      </Button>
      <Input type="date" aria-label="Date" className="h-10 w-40" value={date} max={today} onChange={(e) => e.target.value && onChange(e.target.value)} />
      <Button variant="outline" size="icon" aria-label="Next day" disabled={date >= today} onClick={() => onChange(shiftDate(date, 1))}>
        <ChevronRight />
      </Button>
    </div>
  );
}

const logName = (l: FoodLog) => l.name ?? l.custom_name ?? 'Food';

function EditLogDialog({ log, onClose }: { log: FoodLog; onClose: () => void }) {
  const update = useUpdateLog();
  const [quantity, setQuantity] = useState(String(log.quantity));
  const [fraction, setFraction] = useState(log.consumed_fraction);
  const [period, setPeriod] = useState<MealPeriod | ''>(log.meal_period ?? '');
  const qty = Number(quantity);
  const valid = Number.isFinite(qty) && qty > 0;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={`Edit ${logName(log)}`}>
        <div className="space-y-4">
          <Field label={`Quantity (${log.unit})`} error={valid ? undefined : 'Quantity must be more than 0'}>
            {(ids) => <Input {...ids} type="number" min="0" step="0.25" value={quantity} onChange={(e) => setQuantity(e.target.value)} />}
          </Field>
          <Field label="Portion eaten">
            {(ids) => (
              <Select {...ids} value={fraction} onChange={(e) => setFraction(Number(e.target.value))}>
                {FRACTIONS.map((f) => (
                  <option key={f.value} value={f.value}>
                    {f.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label="Meal">
            {(ids) => (
              <Select {...ids} value={period} onChange={(e) => setPeriod(e.target.value as MealPeriod)}>
                {MEAL_PERIODS.map((p) => (
                  <option key={p} value={p}>
                    {label(p)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Button
            className="w-full"
            disabled={!valid}
            loading={update.isPending}
            onClick={() =>
              update.mutate(
                { id: log.id, body: { quantity: qty, consumed_fraction: fraction, meal_period: period || undefined } },
                { onSuccess: onClose },
              )
            }
          >
            Save changes
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function LogList({ logs }: { logs: FoodLog[] }) {
  const del = useDeleteLog();
  const confirm = useConfirmLog();
  const [editing, setEditing] = useState<FoodLog | null>(null);
  const groups: { period: MealPeriod | null; items: FoodLog[] }[] = MEAL_PERIODS.map((p) => ({
    period: p,
    items: logs.filter((l) => l.meal_period === p),
  })).filter((g) => g.items.length);
  const other = logs.filter((l) => !l.meal_period);
  return (
    <div className="space-y-4">
      {[...groups, ...(other.length ? [{ period: null, items: other }] : [])].map((g) => (
        <section key={g.period ?? 'other'} aria-label={g.period ? label(g.period) : 'Other'}>
          <h2 className="mb-2 text-sm font-semibold text-muted-foreground">{g.period ? label(g.period) : 'Other'}</h2>
          <ul className="space-y-2">
            {g.items.map((l) => (
              <li key={l.id} className="flex items-center justify-between gap-3 rounded-xl border border-border bg-card p-3.5">
                <div className="min-w-0">
                  <p className="font-medium">
                    {logName(l)} {l.status === 'draft' && <Badge variant="warning">Draft</Badge>}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {l.quantity} {l.unit}
                    {l.consumed_fraction < 1 ? ` · ate ${Math.round(l.consumed_fraction * 100)}%` : ''} · {fmt(l.kcal)} kcal ·{' '}
                    {fmt(l.protein_g)} g protein · {formatTime(l.consumed_at)}
                  </p>
                  <ConfidenceChip confidence={l.confidence} className="mt-1" />
                </div>
                <div className="flex shrink-0 gap-1">
                  {l.status === 'draft' && (
                    <Button size="sm" variant="secondary" onClick={() => confirm.mutate(l.id)}>
                      Confirm
                    </Button>
                  )}
                  <Button variant="ghost" size="icon" aria-label={`Edit ${logName(l)}`} onClick={() => setEditing(l)}>
                    <Pencil />
                  </Button>
                  <Button variant="ghost" size="icon" aria-label={`Delete ${logName(l)}`} onClick={() => del.mutate(l.id)}>
                    <Trash2 />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {editing && <EditLogDialog log={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

export function HistoryPage() {
  const [date, setDate] = useState(todayLocal());
  const logs = useQuery({ queryKey: qk.logsFor(date), queryFn: () => logsApi.list(date) });
  return (
    <div>
      <PageHeader
        title="Meal history"
        description={formatDate(date, { weekday: 'long', day: 'numeric', month: 'long' })}
        actions={
          <Button asChild variant="outline" size="sm">
            <Link to={`/app/report?date=${date}`}>Daily report</Link>
          </Button>
        }
      />
      <div className="mb-4">
        <DatePager date={date} onChange={setDate} />
      </div>
      <QueryView
        query={logs}
        isEmpty={(d) => d.length === 0}
        empty={
          <EmptyState
            title="Nothing logged for this day"
            action={
              <Button asChild size="sm">
                <Link to="/app/log">Log food</Link>
              </Button>
            }
          />
        }
      >
        {(d) => <LogList logs={d} />}
      </QueryView>
    </div>
  );
}

export function DailyReportPage() {
  const [params] = useSearchParams();
  const [date, setDate] = useState(params.get('date') ?? todayLocal());
  const ledger = useQuery({ queryKey: qk.ledgerFor(date), queryFn: () => ledgerApi.forDate(date) });
  return (
    <div>
      <PageHeader title="Daily report" description="How the day added up. Estimates are labelled." />
      <div className="mb-4">
        <DatePager date={date} onChange={setDate} />
      </div>
      <QueryView query={ledger}>
        {(l) => (
          <div className="space-y-4">
            <Card>
              <CardContent className="grid items-center gap-6 pt-5 sm:grid-cols-[auto_1fr]">
                <EnergyRing consumed={l.consumed.kcal} target={l.target.energy_kcal} className="mx-auto" />
                <div className="space-y-3">
                  {MACROS.map((m) => (
                    <MacroBar key={m.key} label={m.label} consumed={l.consumed[m.key]} target={l.target[m.key]} barClassName={m.bar} />
                  ))}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Summary</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p>
                  {l.logs_count} item(s) logged · water {fmt(l.water_ml / 1000, 2)} L of {fmt(l.target.water_ml / 1000, 1)} L
                </p>
                <p className="text-muted-foreground">
                  {Math.round(l.uncertainty.estimated_share * 100)}% estimated · {l.uncertainty.unknown_items} item(s) with unknown nutrition
                </p>
                {l.guidance.map((g) => (
                  <p key={g} className="text-muted-foreground">
                    {g}
                  </p>
                ))}
              </CardContent>
            </Card>
          </div>
        )}
      </QueryView>
    </div>
  );
}

export function AnalyticsPage() {
  const [range, setRange] = useState<'week' | 'month'>('week');
  const q = useQuery({ queryKey: qk.analyticsFor(range), queryFn: () => analyticsApi.summary(range) });
  return (
    <div>
      <PageHeader
        title="Analytics"
        description="Patterns over time, not judgements."
        actions={
          <Tabs value={range} onValueChange={(v) => setRange(v as 'week' | 'month')}>
            <TabsList aria-label="Range">
              <TabsTrigger value="week">Week</TabsTrigger>
              <TabsTrigger value="month">Month</TabsTrigger>
            </TabsList>
          </Tabs>
        }
      />
      <QueryView
        query={q}
        isEmpty={(d) => d.days.every((x) => x.logs === 0)}
        empty={<EmptyState title="Not enough data yet" description="Log a few days of meals to see trends here." />}
      >
        {(d) => {
          const days = d.days.map((x) => ({
            date: formatDate(x.local_date),
            kcal: x.consumed.kcal ?? 0,
            target: x.target_kcal ?? undefined,
            protein: x.consumed.protein_g ?? 0,
            fibre: x.consumed.fibre_g ?? 0,
            water: Math.round(x.water_ml / 100) / 10,
          }));
          const mix = [
            { name: 'Home', value: d.home_vs_ordered.home },
            { name: 'Shop or restaurant', value: d.home_vs_ordered.bought ?? 0 },
            { name: 'Ordered', value: d.home_vs_ordered.ordered },
            { name: 'Other', value: d.home_vs_ordered.other },
          ];
          return (
            <div className="space-y-4">
              <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  ['Avg energy', `${fmt(d.averages.kcal)} kcal`],
                  ['Avg protein', `${fmt(d.averages.protein_g)} g`],
                  ['Avg fibre', `${fmt(d.averages.fibre_g)} g`],
                  ['Different foods', fmt(d.food_diversity)],
                ].map(([k, v]) => (
                  <Card key={k} className="p-4">
                    <dt className="text-xs text-muted-foreground">{k}</dt>
                    <dd className="text-lg font-semibold">{v}</dd>
                  </Card>
                ))}
              </dl>
              <Card>
                <CardHeader>
                  <CardTitle>Energy vs target</CardTitle>
                </CardHeader>
                <CardContent className="h-64" role="img" aria-label="Bar chart of daily energy against target">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={days}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                      <XAxis dataKey="date" tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} />
                      <YAxis tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} width={40} />
                      <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 12 }} />
                      <Legend />
                      <Bar dataKey="kcal" name="Eaten (kcal)" fill="var(--brand)" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="target" name="Target (kcal)" fill="var(--muted-foreground)" fillOpacity={0.3} radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
              <div className="grid gap-4 md:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle>Protein and fibre (g)</CardTitle>
                  </CardHeader>
                  <CardContent className="h-56" role="img" aria-label="Line chart of protein and fibre">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={days}>
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                        <XAxis dataKey="date" tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} />
                        <YAxis tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} width={32} />
                        <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 12 }} />
                        <Legend />
                        <Line type="monotone" dataKey="protein" name="Protein" stroke="var(--protein)" strokeWidth={2} dot={false} />
                        <Line type="monotone" dataKey="fibre" name="Fibre" stroke="var(--fibre)" strokeWidth={2} dot={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader>
                    <CardTitle>Home, ordered or other</CardTitle>
                  </CardHeader>
                  <CardContent className="h-56" role="img" aria-label="Bar chart of meal sources">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={mix} layout="vertical">
                        <XAxis type="number" hide />
                        <YAxis type="category" dataKey="name" tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} width={64} />
                        <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 12 }} />
                        <Bar dataKey="value" name="Meals" fill="var(--water)" radius={[0, 6, 6, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </CardContent>
                </Card>
              </div>
            </div>
          );
        }}
      </QueryView>
    </div>
  );
}

export function WaterPage() {
  const qc = useQueryClient();
  const date = todayLocal();
  const logs = useQuery({ queryKey: qk.waterFor(date), queryFn: () => waterApi.list(date) });
  const ledger = useQuery({ queryKey: qk.ledgerFor('today'), queryFn: ledgerApi.today });
  const [custom, setCustom] = useState('');
  const onErr = (e: unknown) => toast({ title: 'Something went wrong', description: errorMessage(e), variant: 'error' });
  const add = useMutation({ mutationFn: (ml: number) => waterApi.add(ml), onSuccess: () => void invalidateAfterWater(qc), onError: onErr });
  const remove = useMutation({ mutationFn: (id: string) => waterApi.remove(id), onSuccess: () => void invalidateAfterWater(qc), onError: onErr });
  const total = logs.data?.reduce((s, w) => s + w.amount_ml, 0) ?? 0;
  const target = ledger.data?.target.water_ml ?? 2500;
  const customMl = Number(custom);

  return (
    <div className="space-y-4">
      <PageHeader title="Water" description="Small sips add up." />
      <Card className="p-5">
        <div className="flex items-center gap-3">
          <Droplets className="size-8 text-water" aria-hidden />
          <p className="text-2xl font-semibold tabular-nums">
            {fmt(total / 1000, 2)} L <span className="text-base font-normal text-muted-foreground">of {fmt(target / 1000, 1)} L</span>
          </p>
        </div>
        <Progress className="mt-4" value={total} max={target} barClassName="bg-water" label="Water today" />
        <div className="mt-4 flex flex-wrap gap-2">
          {[150, 250, 500, 750].map((ml) => (
            <Button key={ml} variant="secondary" size="sm" disabled={add.isPending} onClick={() => add.mutate(ml)}>
              + {ml} ml
            </Button>
          ))}
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (customMl > 0 && customMl <= 3000) {
                add.mutate(customMl);
                setCustom('');
              }
            }}
          >
            <Input type="number" min="1" max="3000" aria-label="Custom amount in ml" placeholder="ml" className="h-9 w-24" value={custom} onChange={(e) => setCustom(e.target.value)} />
            <Button type="submit" size="sm" variant="outline" disabled={!(customMl > 0 && customMl <= 3000)}>
              Add
            </Button>
          </form>
        </div>
      </Card>
      <QueryView query={logs} isEmpty={(d) => d.length === 0} empty={<EmptyState icon={Droplets} title="No water logged today" />}>
        {(d) => (
          <ul className="space-y-2" aria-label="Water entries">
            {d.map((w) => (
              <li key={w.id} className="flex items-center justify-between rounded-xl border border-border bg-card px-3.5 py-2.5 text-sm">
                <span>
                  {w.amount_ml} ml · {formatTime(w.logged_at)}
                </span>
                <Button variant="ghost" size="icon" aria-label={`Delete ${w.amount_ml} ml entry`} onClick={() => remove.mutate(w.id)}>
                  <Trash2 />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </div>
  );
}

const bodySchema = z
  .object({
    weight_kg: optionalNumber(25, 300, ' kg'),
    steps: optionalNumber(0, 100000),
    active_minutes: optionalNumber(0, 1440, ' minutes'),
  })
  .refine((v) => v.weight_kg !== undefined || v.steps !== undefined || v.active_minutes !== undefined, {
    path: ['weight_kg'],
    message: 'Enter at least one value',
  });

export function BodyPage() {
  const qc = useQueryClient();
  const metrics = useQuery({ queryKey: qk.metrics, queryFn: metricsApi.list });
  const form = useForm<z.input<typeof bodySchema>, unknown, z.output<typeof bodySchema>>({
    resolver: zodResolver(bodySchema),
    defaultValues: { weight_kg: '', steps: '', active_minutes: '' },
  });
  const add = useMutation({
    mutationFn: metricsApi.add,
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.metrics });
      form.reset();
      toast({ title: 'Saved', variant: 'success' });
    },
    onError: (e) => toast({ title: 'Could not save', description: errorMessage(e), variant: 'error' }),
  });
  const { errors } = form.formState;
  const chart = (metrics.data ?? [])
    .filter((m) => m.weight_kg !== null)
    .sort((a, b) => a.recorded_at.localeCompare(b.recorded_at))
    .map((m) => ({ date: formatDate(m.recorded_at), weight: m.weight_kg }));

  return (
    <div className="space-y-4">
      <PageHeader title="Weight and activity" description="Track trends gently — day-to-day changes are normal." />
      <Card>
        <CardContent className="pt-5">
          <form noValidate className="grid gap-3 sm:grid-cols-4 sm:items-end" onSubmit={form.handleSubmit((v) => add.mutate(v))}>
            <Field label="Weight (kg)" error={errors.weight_kg?.message}>
              {(ids) => <Input {...ids} type="number" step="0.1" {...form.register('weight_kg')} />}
            </Field>
            <Field label="Steps" error={errors.steps?.message}>
              {(ids) => <Input {...ids} type="number" {...form.register('steps')} />}
            </Field>
            <Field label="Active minutes" error={errors.active_minutes?.message}>
              {(ids) => <Input {...ids} type="number" {...form.register('active_minutes')} />}
            </Field>
            <Button type="submit" loading={add.isPending}>
              Save
            </Button>
          </form>
        </CardContent>
      </Card>
      <QueryView query={metrics} isEmpty={(d) => d.length === 0} empty={<EmptyState title="No entries yet" />}>
        {(d) => (
          <>
            {chart.length > 1 && (
              <Card>
                <CardHeader>
                  <CardTitle>Weight trend</CardTitle>
                </CardHeader>
                <CardContent className="h-56" role="img" aria-label="Weight trend line chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chart}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                      <XAxis dataKey="date" tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} />
                      <YAxis domain={['dataMin - 1', 'dataMax + 1']} tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} width={36} />
                      <Tooltip contentStyle={{ background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 12 }} />
                      <Line type="monotone" dataKey="weight" name="Weight (kg)" stroke="var(--brand)" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>
            )}
            <ul className="space-y-2">
              {d.map((m) => (
                <li key={m.id} className="rounded-xl border border-border bg-card px-3.5 py-2.5 text-sm">
                  {formatDate(m.recorded_at)} · {m.weight_kg !== null ? `${m.weight_kg} kg` : '—'} · {fmt(m.steps)} steps · {fmt(m.active_minutes)} active min
                </li>
              ))}
            </ul>
          </>
        )}
      </QueryView>
    </div>
  );
}
