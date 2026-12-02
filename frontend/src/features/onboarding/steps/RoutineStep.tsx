import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, useForm } from 'react-hook-form';
import { MealWindowEditor, type MealWindowErrors } from '@/components/forms/MealWindowEditor';
import { Field } from '@/components/ui/field';
import { Input, Select } from '@/components/ui/input';
import { Switch } from '@/components/ui/misc';
import { detectTimezone, label } from '@/lib/utils';
import { type MealWindow, WORK_SCHEDULES } from '@/types/api';
import { type RoutineInput, type RoutineValues, routineSchema } from '../schemas';
import { StepFrame, type StepProps } from './StepFrame';

const COMMON_TZ = ['Asia/Kolkata', 'Asia/Dubai', 'Asia/Singapore', 'Europe/London', 'America/New_York', 'UTC'];

export function RoutineStep({
  profile,
  mealWindows,
  onSubmit,
  ...frame
}: StepProps & { mealWindows: MealWindow[]; onSubmit: (v: RoutineValues) => void }) {
  const detected = detectTimezone();
  const tzOptions = Array.from(new Set([profile.timezone ?? detected, detected, ...COMMON_TZ]));
  const form = useForm<RoutineInput, unknown, RoutineValues>({
    resolver: zodResolver(routineSchema),
    defaultValues: {
      wake_time: profile.wake_time?.slice(0, 5) ?? '07:00',
      sleep_time: profile.sleep_time?.slice(0, 5) ?? '23:00',
      work_schedule: (profile.work_schedule ?? '') as RoutineInput['work_schedule'],
      meal_windows: mealWindows,
      can_cook: profile.can_cook ?? true,
      cooking_time_minutes: profile.cooking_time_minutes ?? '',
      budget_per_day_inr: profile.budget_per_day_inr ?? '',
      city: profile.city ?? '',
      timezone: profile.timezone ?? detected,
    },
  });
  const { errors } = form.formState;
  const canCook = form.watch('can_cook');

  const windowErrors: MealWindowErrors = {};
  if (Array.isArray(errors.meal_windows)) {
    errors.meal_windows.forEach((e, i) => {
      if (e) windowErrors[i] = { start_time: e.start_time?.message, end_time: e.end_time?.message };
    });
  }

  return (
    <StepFrame
      title="Your routine"
      description="Your day shapes when we suggest each meal."
      onSubmit={form.handleSubmit(onSubmit)}
      {...frame}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Usual wake-up time" error={errors.wake_time?.message}>
          {(ids) => <Input {...ids} type="time" {...form.register('wake_time')} />}
        </Field>
        <Field label="Usual sleep time" error={errors.sleep_time?.message}>
          {(ids) => <Input {...ids} type="time" {...form.register('sleep_time')} />}
        </Field>
      </div>
      <Field label="Work schedule" error={errors.work_schedule?.message}>
        {(ids) => (
          <Select {...ids} {...form.register('work_schedule')}>
            <option value="">Choose one</option>
            {WORK_SCHEDULES.map((w) => (
              <option key={w} value={w}>
                {label(w)}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Controller
        control={form.control}
        name="meal_windows"
        render={({ field }) => (
          <MealWindowEditor
            value={field.value}
            onChange={field.onChange}
            errors={windowErrors}
            rootError={errors.meal_windows?.message ?? errors.meal_windows?.root?.message}
          />
        )}
      />
      <div className="flex items-center justify-between gap-4 rounded-xl border border-border p-3.5">
        <label htmlFor="can_cook" className="text-sm">
          <span className="block font-medium">I can cook at home</span>
          <span className="block text-xs text-muted-foreground">We will include recipes in suggestions.</span>
        </label>
        <Controller
          control={form.control}
          name="can_cook"
          render={({ field }) => <Switch id="can_cook" checked={field.value} onCheckedChange={field.onChange} />}
        />
      </div>
      {canCook && (
        <Field label="Time you usually have to cook (minutes)" optional error={errors.cooking_time_minutes?.message}>
          {(ids) => <Input {...ids} type="number" inputMode="numeric" min={0} {...form.register('cooking_time_minutes')} />}
        </Field>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Daily food budget (₹)" optional error={errors.budget_per_day_inr?.message}>
          {(ids) => <Input {...ids} type="number" inputMode="numeric" min={0} {...form.register('budget_per_day_inr')} />}
        </Field>
        <Field label="City" optional error={errors.city?.message}>
          {(ids) => <Input {...ids} autoComplete="address-level2" {...form.register('city')} />}
        </Field>
      </div>
      <Field label="Timezone" error={errors.timezone?.message} hint="Used to work out your day and meal periods.">
        {(ids) => (
          <Select {...ids} {...form.register('timezone')}>
            {tzOptions.map((tz) => (
              <option key={tz} value={tz}>
                {tz}
              </option>
            ))}
          </Select>
        )}
      </Field>
    </StepFrame>
  );
}
