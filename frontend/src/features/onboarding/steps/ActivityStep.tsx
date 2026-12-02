import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, useForm } from 'react-hook-form';
import { ChoiceCards } from '@/components/forms/choices';
import { Field } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Alert } from '@/components/ui/misc';
import { label } from '@/lib/utils';
import { ACTIVITY_LEVELS, GOALS } from '@/types/api';
import { type ActivityInput, type ActivityValues, activitySchema } from '../schemas';
import { StepFrame, type StepProps } from './StepFrame';

const activityHints: Record<string, string> = {
  sedentary: 'Desk job, little walking',
  light: 'Some walking, light exercise 1–3 days',
  moderate: 'On your feet often or exercise 3–5 days',
  active: 'Physical job or exercise most days',
  very_active: 'Hard training or heavy physical work daily',
};

const goalHints: Record<string, string> = {
  maintain: 'Keep things steady',
  healthy_eating: 'Better balance, no weight focus',
  lose_weight: 'A gentle, sustainable deficit',
  gain_muscle: 'More protein and enough energy',
};

export function ActivityStep({ profile, onSubmit, ...frame }: StepProps & { onSubmit: (v: ActivityValues) => void }) {
  const form = useForm<ActivityInput, unknown, ActivityValues>({
    resolver: zodResolver(activitySchema),
    defaultValues: {
      activity_level: profile.activity_level ?? undefined,
      exercise_days_per_week: profile.exercise_days_per_week ?? '',
      goal: profile.goal ?? undefined,
    },
  });
  const { errors } = form.formState;
  const goal = form.watch('goal');

  return (
    <StepFrame
      title="Activity and goal"
      description="This shapes your daily energy and protein targets."
      onSubmit={form.handleSubmit(onSubmit)}
      {...frame}
    >
      <Controller
        control={form.control}
        name="activity_level"
        render={({ field }) => (
          <ChoiceCards
            name="activity_level"
            legend="How active is a typical day?"
            value={field.value as string | undefined}
            onChange={field.onChange}
            error={errors.activity_level?.message}
            options={ACTIVITY_LEVELS.map((v) => ({ value: v, label: label(v), description: activityHints[v] }))}
          />
        )}
      />
      <Field label="Exercise days per week" optional error={errors.exercise_days_per_week?.message}>
        {(ids) => <Input {...ids} type="number" inputMode="numeric" min={0} max={7} {...form.register('exercise_days_per_week')} />}
      </Field>
      <Controller
        control={form.control}
        name="goal"
        render={({ field }) => (
          <ChoiceCards
            name="goal"
            legend="What would you like to focus on?"
            value={field.value as string | undefined}
            onChange={field.onChange}
            error={errors.goal?.message}
            options={GOALS.map((v) => ({ value: v, label: label(v), description: goalHints[v] }))}
          />
        )}
      />
      {goal === 'lose_weight' && (
        <Alert variant="info">
          We keep any deficit moderate. If you are under 18, pregnant, have a history of disordered eating or a complex health
          condition, we will set maintenance targets and suggest guidance from a professional instead.
        </Alert>
      )}
    </StepFrame>
  );
}
