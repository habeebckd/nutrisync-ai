import { AlertTriangle, ChefHat, PlusCircle, ShoppingBag } from 'lucide-react';
import { useNavigate } from 'react-router';
import { ConfidenceChip, DemoBadge } from '@/components/feedback/states';
import { FoodImage } from '@/components/FoodImage';
import { NutrientLine } from '@/components/nutrition';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { formatInr } from '@/lib/utils';
import type { Recommendation } from '@/types/api';

const modeMeta = {
  order: { icon: ShoppingBag, label: 'Order' },
  cook: { icon: ChefHat, label: 'Cook' },
  log: { icon: PlusCircle, label: 'Log' },
} as const;

/** Where a recommendation's primary action should take the user. */
export function recommendationTarget(r: Recommendation): { to: string; state?: unknown } | null {
  if (r.mode === 'cook' && r.recipe_id) return { to: `/app/recipes/${r.recipe_id}` };
  if (r.mode === 'order' && r.provider) {
    return {
      to: '/app/orders/review',
      state: {
        provider: r.provider,
        items: r.external_item_id ? [{ external_item_id: r.external_item_id, name: r.name, quantity: 1 }] : [],
        query: r.name,
      },
    };
  }
  if (r.food_id) return { to: `/app/foods/${r.food_id}`, state: { log: true } };
  return null;
}

export function RecommendationCard({ r }: { r: Recommendation }) {
  const navigate = useNavigate();
  const meta = modeMeta[r.mode];
  const Icon = meta.icon;
  const target = recommendationTarget(r);
  const photo = r.recipe_id ? { kind: 'recipes' as const, id: r.recipe_id } : { kind: 'foods' as const, id: r.food_id };
  return (
    <Card className="flex flex-col gap-3 overflow-hidden p-4">
      <FoodImage {...photo} name={r.name} className="-mx-4 -mt-4 aspect-[16/10]" />
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-semibold leading-snug">{r.name}</h3>
          <p className="text-xs text-muted-foreground">
            {r.serving.label}
            {r.serving.grams ? ` · ${r.serving.grams} g` : ''}
          </p>
        </div>
        <Badge variant="outline" className="shrink-0">
          <Icon aria-hidden /> {meta.label}
        </Badge>
      </div>
      <NutrientLine n={r.nutrients} />
      <div className="flex flex-wrap gap-1.5">
        <ConfidenceChip confidence={r.confidence} />
        {r.is_mock && <DemoBadge />}
        {r.mode === 'order' && (
          <Badge variant="muted">
            {formatInr(r.price_inr)}
            {r.provider ? ` · ${r.provider}` : ''}
          </Badge>
        )}
        {r.availability === 'unavailable' && <Badge variant="danger">Unavailable</Badge>}
        {r.availability === 'unknown' && r.mode === 'order' && <Badge variant="muted">Availability unknown</Badge>}
      </div>
      {r.reasons.length > 0 && <p className="text-sm text-muted-foreground">{r.reasons[0]}</p>}
      {r.warnings.length > 0 && (
        <ul className="space-y-1">
          {r.warnings.map((w) => (
            <li key={w} className="flex items-start gap-1.5 text-xs text-warning">
              <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden /> {w}
            </li>
          ))}
        </ul>
      )}
      {target && (
        <Button
          size="sm"
          variant={r.mode === 'log' ? 'secondary' : 'default'}
          className="mt-auto self-start"
          disabled={r.availability === 'unavailable'}
          onClick={() => navigate(target.to, { state: target.state })}
        >
          {r.mode === 'order' ? 'Review order' : r.mode === 'cook' ? 'View recipe' : 'Log this'}
        </Button>
      )}
    </Card>
  );
}
