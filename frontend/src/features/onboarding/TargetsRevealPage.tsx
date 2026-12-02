import { useQuery } from '@tanstack/react-query';
import { ArrowRight, Droplets, Flame, Info } from 'lucide-react';
import { Link } from 'react-router';
import { ErrorState, ListSkeleton } from '@/components/feedback/states';
import { BrandLogo } from '@/components/layout/BrandLogo';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Alert } from '@/components/ui/misc';
import { targetsApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { fmt } from '@/lib/utils';
import type { NutritionTarget } from '@/types/api';

export function formulaExplanation(formula: string): string {
  if (formula.startsWith('mifflin_st_jeor')) {
    return 'We estimated your resting energy (BMR) with the Mifflin–St Jeor equation from your age, height and weight, then multiplied it by an activity factor to get your daily energy use (TDEE). Your goal adjusts that number gently, and protein, carbs, fat and fibre are split from it.';
  }
  if (formula === 'professional') {
    return 'These targets were entered from your clinician or dietitian and are used exactly as given.';
  }
  return 'These targets were calculated by our nutrition engine from your profile.';
}

export function TargetSummary({ target }: { target: NutritionTarget }) {
  const macros = [
    { label: 'Protein', value: target.protein_g, cls: 'bg-protein' },
    { label: 'Carbs', value: target.carbs_g, cls: 'bg-carbs' },
    { label: 'Fat', value: target.fat_g, cls: 'bg-fat' },
    { label: 'Fibre', value: target.fibre_g, cls: 'bg-fibre' },
  ];
  return (
    <div className="space-y-5">
      <div className="flex flex-col items-center gap-1 rounded-2xl bg-accent/70 p-6 text-center">
        <Flame className="size-6 text-brand" aria-hidden />
        <p className="text-4xl font-semibold tracking-tight tabular-nums">{fmt(target.energy_kcal)}</p>
        <p className="text-sm text-muted-foreground">kcal per day</p>
      </div>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {macros.map((m) => (
          <li key={m.label} className="rounded-xl border border-border p-3">
            <span className={`mb-2 block h-1.5 w-8 rounded-full ${m.cls}`} aria-hidden />
            <p className="text-xs text-muted-foreground">{m.label}</p>
            <p className="text-lg font-semibold tabular-nums">
              {fmt(m.value)} <span className="text-sm font-normal">g</span>
            </p>
          </li>
        ))}
      </ul>
      <div className="flex items-center gap-3 rounded-xl border border-border p-3">
        <Droplets className="size-5 text-water" aria-hidden />
        <p className="text-sm">
          Water: <span className="font-semibold">{fmt(target.water_ml / 1000, 1)} L</span> per day
        </p>
      </div>
    </div>
  );
}

export default function TargetsRevealPage() {
  const q = useQuery({ queryKey: qk.targetCurrent, queryFn: targetsApi.current });

  return (
    <div className="min-h-dvh bg-gradient-to-b from-brand-50 to-background dark:from-brand-900/20">
      <header className="mx-auto max-w-2xl px-4 py-4">
        <BrandLogo to="/app" />
      </header>
      <main id="main" className="mx-auto max-w-2xl px-4 pb-16">
        <Card className="p-5 md:p-8">
          <h1 className="text-2xl font-semibold tracking-tight">Your daily targets are ready</h1>
          <p className="mt-1 mb-6 text-sm text-muted-foreground">
            A starting point, not a rule. They update when your profile changes.
          </p>
          {q.isPending && <ListSkeleton rows={3} />}
          {q.isError && <ErrorState error={q.error} onRetry={() => void q.refetch()} />}
          {q.data && (
            <div className="space-y-6">
              {q.data.restricted && (
                <Alert variant="warning" title="Maintenance targets with professional guidance">
                  {q.data.restriction_reason ??
                    'Based on your answers we have set maintenance targets with no calorie deficit.'}{' '}
                  We recommend speaking with a doctor or registered dietitian for a personalised plan.
                </Alert>
              )}
              <TargetSummary target={q.data} />
              <section aria-labelledby="how-title" className="space-y-3 rounded-xl bg-muted p-4">
                <h2 id="how-title" className="flex items-center gap-2 text-sm font-semibold">
                  <Info className="size-4" aria-hidden /> How we worked this out
                </h2>
                <p className="text-sm text-muted-foreground">{formulaExplanation(q.data.formula)}</p>
                {(q.data.bmr_kcal !== null || q.data.tdee_kcal !== null) && (
                  <dl className="grid grid-cols-2 gap-3 text-sm">
                    <div>
                      <dt className="text-muted-foreground">Resting energy (BMR)</dt>
                      <dd className="font-semibold tabular-nums">{fmt(q.data.bmr_kcal)} kcal</dd>
                    </div>
                    <div>
                      <dt className="text-muted-foreground">Daily energy use (TDEE)</dt>
                      <dd className="font-semibold tabular-nums">{fmt(q.data.tdee_kcal)} kcal</dd>
                    </div>
                  </dl>
                )}
                {q.data.assumptions.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-muted-foreground">Assumptions</p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-muted-foreground">
                      {q.data.assumptions.map((a) => (
                        <li key={a}>{a}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <p className="text-xs text-muted-foreground">
                  Formula: {q.data.formula} · version {q.data.version}. This is general wellness guidance, not medical
                  advice.
                </p>
              </section>
              <Button asChild size="lg" className="w-full">
                <Link to="/app">
                  Go to my dashboard <ArrowRight />
                </Link>
              </Button>
            </div>
          )}
        </Card>
      </main>
    </div>
  );
}
