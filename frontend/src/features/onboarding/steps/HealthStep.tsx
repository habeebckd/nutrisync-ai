import { zodResolver } from '@hookform/resolvers/zod';
import { Lock } from 'lucide-react';
import type * as React from 'react';
import { Controller, useForm } from 'react-hook-form';
import { Button } from '@/components/ui/button';
import { Field } from '@/components/ui/field';
import { Textarea } from '@/components/ui/input';
import { Alert, Checkbox } from '@/components/ui/misc';
import { type HealthValues, healthSchema } from '../schemas';
import { StepFrame, type StepProps } from './StepFrame';

export const HEALTH_DEFAULTS: HealthValues = {
  consent: false,
  is_pregnant: false,
  eating_disorder_history: false,
  conditions: '',
  medications: '',
  clinician_instructions: '',
};

function CheckRow({ id, label, hint, children }: { id: string; label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start gap-3">
      {children}
      <label htmlFor={id} className="text-sm leading-snug">
        <span className="font-medium">{label}</span>
        {hint && <span className="block text-xs text-muted-foreground">{hint}</span>}
      </label>
    </div>
  );
}

export function HealthStep({
  profile: _profile,
  onSubmit,
  onSkip,
  ...frame
}: StepProps & { onSubmit: (v: HealthValues) => void; onSkip: () => void }) {
  const form = useForm<HealthValues>({ resolver: zodResolver(healthSchema), defaultValues: HEALTH_DEFAULTS });
  const { errors } = form.formState;

  return (
    <StepFrame
      title="Health details (optional)"
      description="Sharing this helps us keep suggestions safe. You can skip it and add it later in settings."
      onSubmit={form.handleSubmit(onSubmit)}
      submitLabel="Save and finish"
      secondary={
        <Button variant="outline" onClick={onSkip} disabled={frame.saving}>
          Skip for now
        </Button>
      }
      {...frame}
    >
      <Alert variant="info" title="How we treat this information">
        <span className="flex items-start gap-1.5">
          <Lock className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          Health details are encrypted, only visible to you, and never shared with the AI assistant as text. You can delete
          them at any time.
        </span>
      </Alert>

      <div className="space-y-3">
        <Controller
          control={form.control}
          name="is_pregnant"
          render={({ field }) => (
            <CheckRow id="is_pregnant" label="I am pregnant or breastfeeding">
              <Checkbox id="is_pregnant" checked={field.value} onCheckedChange={(v) => field.onChange(v === true)} className="mt-0.5" />
            </CheckRow>
          )}
        />
        <Controller
          control={form.control}
          name="eating_disorder_history"
          render={({ field }) => (
            <CheckRow
              id="eating_disorder_history"
              label="I have a history of disordered eating"
              hint="We will not set calorie-deficit targets and will focus on balanced eating."
            >
              <Checkbox
                id="eating_disorder_history"
                checked={field.value}
                onCheckedChange={(v) => field.onChange(v === true)}
                className="mt-0.5"
              />
            </CheckRow>
          )}
        />
      </div>

      <Field label="Medical conditions" optional error={errors.conditions?.message}>
        {(ids) => <Textarea {...ids} placeholder="e.g. type 2 diabetes, hypertension" {...form.register('conditions')} />}
      </Field>
      <Field
        label="Medications"
        optional
        hint="Medication interaction checks are limited and not comprehensive."
        error={errors.medications?.message}
      >
        {(ids) => <Textarea {...ids} {...form.register('medications')} />}
      </Field>
      <Field label="Instructions from your doctor or dietitian" optional error={errors.clinician_instructions?.message}>
        {(ids) => <Textarea {...ids} {...form.register('clinician_instructions')} />}
      </Field>

      <div className="space-y-1 rounded-xl border border-border p-3.5">
        <Controller
          control={form.control}
          name="consent"
          render={({ field }) => (
            <CheckRow
              id="consent"
              label="I consent to NutriSync storing and using this health information to personalise my targets and safety checks."
            >
              <Checkbox
                id="consent"
                checked={field.value}
                onCheckedChange={(v) => field.onChange(v === true)}
                aria-invalid={errors.consent ? true : undefined}
                className="mt-0.5"
              />
            </CheckRow>
          )}
        />
        {errors.consent && (
          <p role="alert" className="text-xs font-medium text-destructive">
            {errors.consent.message}
          </p>
        )}
      </div>
    </StepFrame>
  );
}
