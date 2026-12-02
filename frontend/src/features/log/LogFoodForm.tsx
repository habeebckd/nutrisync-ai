import { zodResolver } from '@hookform/resolvers/zod';
import { useQuery } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { ConfidenceChip, ErrorState, ListSkeleton } from '@/components/feedback/states';
import { NutrientGrid } from '@/components/nutrition';
import { Button } from '@/components/ui/button';
import { Field } from '@/components/ui/field';
import { Input, Select } from '@/components/ui/input';
import { Alert } from '@/components/ui/misc';
import { foodsApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { cn, label } from '@/lib/utils';
import { type FoodDetail, MEAL_PERIODS, type MealPeriod, type Nutrients } from '@/types/api';
import { FRACTIONS, useCreateLog } from './hooks';

export const logFormSchema = z.object({
  unit: z.string().min(1, 'Choose a serving'),
  quantity: z.preprocess(
    (v) => (v === '' || v === undefined ? undefined : Number(v)),
    z.number({ error: 'Enter a quantity' }).gt(0, 'Quantity must be more than 0').max(50, 'That seems like a lot — check the quantity'),
  ),
  consumed_fraction: z.preprocess((v) => Number(v), z.number().min(0.05).max(1)),
  meal_period: z.union([z.enum(MEAL_PERIODS), z.literal('')]),
});
type LogFormInput = z.input<typeof logFormSchema>;
type LogFormValues = z.output<typeof logFormSchema>;

/** Estimate shown before saving; the backend computes the authoritative snapshot. */
export function estimateNutrients(food: FoodDetail, unit: string, quantity: number, fraction: number): Nutrients | null {
  const serving = food.servings.find((s) => s.unit === unit || s.label === unit) ?? (food.default_serving?.unit === unit ? food.default_serving : null);
  const grams = unit === 'g' || unit === 'ml' ? quantity : serving ? serving.grams * quantity : null;
  if (grams === null || !Number.isFinite(grams)) return null;
  const f = (grams * fraction) / 100;
  const scale = (v: number | null) => (v === null ? null : Math.round(v * f * 10) / 10);
  return {
    kcal: scale(food.per_100g.kcal),
    protein_g: scale(food.per_100g.protein_g),
    carbs_g: scale(food.per_100g.carbs_g),
    fat_g: scale(food.per_100g.fat_g),
    fibre_g: scale(food.per_100g.fibre_g),
  };
}

export function LogFoodForm({
  foodId,
  defaultPeriod,
  onDone,
}: {
  foodId: string;
  defaultPeriod?: MealPeriod | null;
  onDone?: () => void;
}) {
  const food = useQuery({ queryKey: qk.food(foodId), queryFn: () => foodsApi.get(foodId) });
  if (food.isPending) return <ListSkeleton rows={2} />;
  if (food.isError) return <ErrorState error={food.error} onRetry={() => void food.refetch()} />;
  return <LogFoodFormInner food={food.data} defaultPeriod={defaultPeriod} onDone={onDone} />;
}

function LogFoodFormInner({ food, defaultPeriod, onDone }: { food: FoodDetail; defaultPeriod?: MealPeriod | null; onDone?: () => void }) {
  const create = useCreateLog();
  const servings = food.servings.length ? food.servings : food.default_serving ? [food.default_serving] : [];
  const form = useForm<LogFormInput, unknown, LogFormValues>({
    resolver: zodResolver(logFormSchema),
    defaultValues: {
      unit: servings[0]?.unit ?? 'g',
      quantity: servings.length ? 1 : 100,
      consumed_fraction: 1,
      meal_period: defaultPeriod ?? '',
    },
  });
  const { errors } = form.formState;
  const [unit, qty, fraction] = form.watch(['unit', 'quantity', 'consumed_fraction']);
  const estimate = estimateNutrients(food, String(unit), Number(qty) || 0, Number(fraction) || 1);

  const onSubmit = form.handleSubmit(async (v) => {
    await create.mutateAsync({
      food_id: food.id,
      quantity: v.quantity,
      unit: v.unit,
      consumed_fraction: v.consumed_fraction,
      meal_period: v.meal_period || undefined,
      status: 'confirmed',
    });
    onDone?.();
  });

  return (
    <form noValidate onSubmit={onSubmit} className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <p className="font-medium">{food.name}</p>
        <ConfidenceChip confidence={food.confidence} />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Serving" error={errors.unit?.message}>
          {(ids) => (
            <Select {...ids} {...form.register('unit')}>
              {servings.map((s) => (
                <option key={`${s.unit}-${s.label}`} value={s.unit}>
                  {s.label} ({s.grams} g)
                </option>
              ))}
              <option value="g">grams</option>
            </Select>
          )}
        </Field>
        <Field label="Quantity" error={errors.quantity?.message}>
          {(ids) => <Input {...ids} type="number" inputMode="decimal" step="0.25" min="0" {...form.register('quantity')} />}
        </Field>
      </div>
      <fieldset>
        <legend className="mb-2 text-sm font-medium">How much did you eat?</legend>
        <div className="flex flex-wrap gap-2">
          {FRACTIONS.map((f) => (
            <label
              key={f.value}
              className={cn(
                'cursor-pointer rounded-full border border-border px-3 py-1.5 text-sm has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-ring',
                Number(fraction) === f.value && 'border-brand-600 bg-accent text-accent-foreground',
              )}
            >
              <input type="radio" className="sr-only" value={f.value} {...form.register('consumed_fraction')} checked={Number(fraction) === f.value} />
              {f.label}
            </label>
          ))}
        </div>
      </fieldset>
      <Field label="Meal" optional hint="Leave on auto to use your meal schedule.">
        {(ids) => (
          <Select {...ids} {...form.register('meal_period')}>
            <option value="">Auto-detect</option>
            {MEAL_PERIODS.map((p) => (
              <option key={p} value={p}>
                {label(p)}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <div>
        <p className="mb-2 text-xs font-medium text-muted-foreground">Estimated for this entry</p>
        <NutrientGrid n={estimate} />
        {food.confidence !== 'verified' && (
          <p className="mt-2 text-xs text-muted-foreground">Values are {food.confidence === 'unknown' ? 'unknown' : 'estimated'} for this food.</p>
        )}
      </div>
      {create.isError && <Alert variant="danger">Could not save. Please try again.</Alert>}
      <Button type="submit" className="w-full" loading={create.isPending}>
        Log food
      </Button>
    </form>
  );
}
