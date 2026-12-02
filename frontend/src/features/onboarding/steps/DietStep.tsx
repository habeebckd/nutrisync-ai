import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, useForm } from 'react-hook-form';
import { AllergyPicker } from '@/components/forms/AllergyPicker';
import { ChipMultiSelect, ChoiceCards, TagInput } from '@/components/forms/choices';
import { label } from '@/lib/utils';
import { type Allergy, DIET_TYPES } from '@/types/api';
import { CUISINES, type DietInput, type DietValues, dietSchema } from '../schemas';
import { StepFrame, type StepProps } from './StepFrame';

const dietHints: Record<string, string> = {
  veg: 'No meat, fish or egg',
  vegan: 'No animal products, including dairy',
  egg: 'Vegetarian plus eggs',
  non_veg: 'Includes meat and fish',
  jain: 'Vegetarian, no root vegetables',
};

export function DietStep({
  profile,
  allergies,
  onSubmit,
  ...frame
}: StepProps & { allergies: Allergy[]; onSubmit: (v: DietValues) => void }) {
  const form = useForm<DietInput, unknown, DietValues>({
    resolver: zodResolver(dietSchema),
    defaultValues: {
      diet_type: profile.diet_type ?? undefined,
      cuisines: profile.cuisines ?? [],
      liked_foods: profile.liked_foods ?? [],
      disliked_foods: profile.disliked_foods ?? [],
      allergies,
    },
  });
  const { errors } = form.formState;

  return (
    <StepFrame
      title="Diet and foods"
      description="Tell us how you eat so suggestions feel like your kind of food."
      onSubmit={form.handleSubmit(onSubmit)}
      {...frame}
    >
      <Controller
        control={form.control}
        name="diet_type"
        render={({ field }) => (
          <ChoiceCards
            name="diet_type"
            legend="Diet type"
            value={field.value}
            onChange={field.onChange}
            error={errors.diet_type?.message}
            columns={3}
            options={DIET_TYPES.map((v) => ({ value: v, label: label(v), description: dietHints[v] }))}
          />
        )}
      />
      <Controller
        control={form.control}
        name="cuisines"
        render={({ field }) => (
          <ChipMultiSelect
            legend="Cuisines you enjoy"
            hint="Pick any that apply."
            options={CUISINES.map((c) => ({ value: c, label: c }))}
            value={field.value ?? []}
            onChange={field.onChange}
          />
        )}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Controller
          control={form.control}
          name="liked_foods"
          render={({ field }) => (
            <TagInput label="Foods you like" placeholder="e.g. paneer, poha" value={field.value ?? []} onChange={field.onChange} />
          )}
        />
        <Controller
          control={form.control}
          name="disliked_foods"
          render={({ field }) => (
            <TagInput label="Foods you avoid" placeholder="e.g. karela" value={field.value ?? []} onChange={field.onChange} />
          )}
        />
      </div>
      <Controller
        control={form.control}
        name="allergies"
        render={({ field }) => (
          <AllergyPicker
            value={(field.value ?? []) as Allergy[]}
            onChange={field.onChange}
            error={errors.allergies?.message ?? errors.allergies?.root?.message}
          />
        )}
      />
    </StepFrame>
  );
}
