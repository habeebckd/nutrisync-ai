import { cn, fmt } from '@/lib/utils';
import type { Nutrients } from '@/types/api';

export const MACROS = [
  { key: 'protein_g', label: 'Protein', color: 'var(--protein)', bar: 'bg-protein', unit: 'g' },
  { key: 'carbs_g', label: 'Carbs', color: 'var(--carbs)', bar: 'bg-carbs', unit: 'g' },
  { key: 'fat_g', label: 'Fat', color: 'var(--fat)', bar: 'bg-fat', unit: 'g' },
  { key: 'fibre_g', label: 'Fibre', color: 'var(--fibre)', bar: 'bg-fibre', unit: 'g' },
] as const;

/** Circular energy progress. Over-target simply fills the ring (no alarming colours). */
export function EnergyRing({
  consumed,
  target,
  size = 168,
  stroke = 14,
  className,
}: {
  consumed: number | null;
  target: number | null;
  size?: number;
  stroke?: number;
  className?: string;
}) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = target && consumed !== null ? Math.min(1, Math.max(0, consumed / target)) : 0;
  const remaining = target !== null && consumed !== null ? Math.max(0, target - consumed) : null;
  return (
    <div
      className={cn('relative inline-grid place-items-center', className)}
      style={{ width: size, height: size }}
      role="img"
      aria-label={`Energy: ${fmt(consumed)} of ${fmt(target)} kcal eaten, ${fmt(remaining)} kcal remaining`}
    >
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--muted)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--brand)"
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - pct)}
          className="transition-[stroke-dashoffset] duration-700"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center" aria-hidden>
        <span className="text-3xl font-semibold tracking-tight">{fmt(remaining)}</span>
        <span className="text-xs text-muted-foreground">kcal left</span>
        <span className="mt-1 text-[11px] text-muted-foreground">
          {fmt(consumed)} / {fmt(target)}
        </span>
      </div>
    </div>
  );
}

export function MacroBar({
  label,
  consumed,
  target,
  barClassName,
  unit = 'g',
}: {
  label: string;
  consumed: number | null;
  target: number | null;
  barClassName: string;
  unit?: string;
}) {
  const pct = target && consumed !== null ? Math.min(100, (consumed / target) * 100) : 0;
  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between text-sm">
        <span className="font-medium">{label}</span>
        <span className="text-xs text-muted-foreground tabular-nums">
          {fmt(consumed)} / {fmt(target)} {unit}
        </span>
      </div>
      <div
        className="h-2 overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={target ?? 0}
        aria-valuenow={consumed ?? 0}
        aria-valuetext={`${fmt(consumed)} of ${fmt(target)} ${unit}`}
      >
        <div className={cn('h-full rounded-full transition-[width] duration-700', barClassName)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

/** Compact "520 kcal · 19 g protein" line. Unknown values show an em dash. */
export function NutrientLine({ n, className }: { n: Nutrients | null | undefined; className?: string }) {
  return (
    <span className={cn('text-sm text-muted-foreground tabular-nums', className)}>
      {fmt(n?.kcal)} kcal · {fmt(n?.protein_g)} g protein
    </span>
  );
}

export function NutrientGrid({ n, className }: { n: Nutrients | null | undefined; className?: string }) {
  const items = [
    { label: 'Energy', value: n?.kcal, unit: 'kcal' },
    { label: 'Protein', value: n?.protein_g, unit: 'g' },
    { label: 'Carbs', value: n?.carbs_g, unit: 'g' },
    { label: 'Fat', value: n?.fat_g, unit: 'g' },
    { label: 'Fibre', value: n?.fibre_g, unit: 'g' },
  ];
  return (
    <dl className={cn('grid grid-cols-3 gap-2 sm:grid-cols-5', className)}>
      {items.map((i) => (
        <div key={i.label} className="rounded-xl bg-muted px-3 py-2">
          <dt className="text-xs text-muted-foreground">{i.label}</dt>
          <dd className="font-semibold tabular-nums">
            {fmt(i.value, 1)}
            {i.value !== null && i.value !== undefined && <span className="ml-0.5 text-xs font-normal">{i.unit}</span>}
          </dd>
        </div>
      ))}
    </dl>
  );
}
