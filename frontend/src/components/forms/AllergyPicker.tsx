import { Check, ShieldAlert } from 'lucide-react';
import { Select } from '@/components/ui/input';
import { allergenLabel, cn, label } from '@/lib/utils';
import { ALLERGEN_CODES, ALLERGY_SEVERITIES, type Allergy, type AllergySeverity } from '@/types/api';

/** Pick allergens from the contract code list, each with a severity. */
export function AllergyPicker({
  value,
  onChange,
  error,
}: {
  value: Allergy[];
  onChange: (v: Allergy[]) => void;
  error?: string;
}) {
  const selected = new Map(value.map((a) => [a.allergen_code, a]));
  const toggle = (code: Allergy['allergen_code']) => {
    if (selected.has(code)) onChange(value.filter((a) => a.allergen_code !== code));
    else onChange([...value, { allergen_code: code, severity: 'allergy', notes: null }]);
  };
  const setSeverity = (code: string, severity: AllergySeverity) =>
    onChange(value.map((a) => (a.allergen_code === code ? { ...a, severity } : a)));

  return (
    <fieldset>
      <legend className="mb-1 flex items-center gap-2 text-sm font-medium">
        <ShieldAlert className="size-4 text-brand" aria-hidden /> Allergies and intolerances
      </legend>
      <p className="mb-3 text-xs text-muted-foreground">
        Foods containing these are removed from suggestions. Foods with unknown allergen data are flagged, never shown as safe.
      </p>
      <div className="flex flex-wrap gap-2">
        {ALLERGEN_CODES.map((code) => {
          const on = selected.has(code);
          return (
            <button
              key={code}
              type="button"
              aria-pressed={on}
              onClick={() => toggle(code)}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-3 py-1.5 text-sm transition-colors hover:border-brand-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
                on && 'border-brand-600 bg-accent text-accent-foreground',
              )}
            >
              {on && <Check className="size-3.5" aria-hidden />}
              {allergenLabel(code)}
            </button>
          );
        })}
      </div>
      {value.length > 0 && (
        <ul className="mt-4 space-y-2" aria-label="Selected allergens">
          {value.map((a) => {
            const id = `sev-${a.allergen_code}`;
            return (
              <li key={a.allergen_code} className="flex items-center justify-between gap-3 rounded-xl border border-border p-2.5 pl-3.5">
                <label htmlFor={id} className="text-sm font-medium">
                  {allergenLabel(a.allergen_code)}
                </label>
                <Select
                  id={id}
                  value={a.severity}
                  onChange={(e) => setSeverity(a.allergen_code, e.target.value as AllergySeverity)}
                  className="h-9 w-auto text-sm"
                >
                  {ALLERGY_SEVERITIES.map((s) => (
                    <option key={s} value={s}>
                      {label(s)}
                    </option>
                  ))}
                </Select>
              </li>
            );
          })}
        </ul>
      )}
      {error && (
        <p role="alert" className="mt-1.5 text-xs font-medium text-destructive">
          {error}
        </p>
      )}
    </fieldset>
  );
}
