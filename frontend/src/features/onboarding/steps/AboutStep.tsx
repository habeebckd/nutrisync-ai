import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { Field } from '@/components/ui/field';
import { Input, Select } from '@/components/ui/input';
import { useAuthStore } from '@/stores/auth';
import { type AboutInput, type AboutValues, aboutSchema } from '../schemas';
import { StepFrame, type StepProps } from './StepFrame';

export function AboutStep({ profile, onSubmit, ...frame }: StepProps & { onSubmit: (v: AboutValues) => void }) {
  const name = useAuthStore((s) => s.user?.full_name?.split(' ')[0]);
  const form = useForm<AboutInput, unknown, AboutValues>({
    resolver: zodResolver(aboutSchema),
    defaultValues: {
      birth_date: profile.birth_date ?? '',
      sex_for_calculation: profile.sex_for_calculation ?? '',
      height_cm: profile.height_cm ?? '',
      weight_kg: profile.weight_kg ?? '',
      target_weight_kg: profile.target_weight_kg ?? '',
    },
  });
  const { errors } = form.formState;
  const today = new Date().toISOString().slice(0, 10);

  return (
    <StepFrame
      title={name ? `Nice to meet you, ${name}` : 'About you'}
      description="A few basics so we can estimate your energy needs. You can change these any time."
      onSubmit={form.handleSubmit(onSubmit)}
      {...frame}
    >
      <Field label="Date of birth" error={errors.birth_date?.message}>
        {(ids) => <Input {...ids} type="date" max={today} autoComplete="bday" {...form.register('birth_date')} />}
      </Field>
      <Field
        label="Sex used for calculation"
        optional
        hint="Only used to pick the energy formula. Leave blank to use a neutral average."
        error={errors.sex_for_calculation?.message}
      >
        {(ids) => (
          <Select {...ids} {...form.register('sex_for_calculation')}>
            <option value="">Prefer not to say</option>
            <option value="female">Female</option>
            <option value="male">Male</option>
          </Select>
        )}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Height (cm)" error={errors.height_cm?.message}>
          {(ids) => <Input {...ids} type="number" inputMode="decimal" step="0.1" {...form.register('height_cm')} />}
        </Field>
        <Field label="Weight (kg)" error={errors.weight_kg?.message}>
          {(ids) => <Input {...ids} type="number" inputMode="decimal" step="0.1" {...form.register('weight_kg')} />}
        </Field>
      </div>
      <Field label="Target weight (kg)" optional error={errors.target_weight_kg?.message}>
        {(ids) => <Input {...ids} type="number" inputMode="decimal" step="0.1" {...form.register('target_weight_kg')} />}
      </Field>
    </StepFrame>
  );
}
