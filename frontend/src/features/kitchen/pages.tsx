import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, CalendarDays, ChefHat, Clock, Minus, Package, Plus, ShoppingBasket, Sparkles, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, useNavigate, useParams } from 'react-router';
import { z } from 'zod';
import { ConfidenceChip, EmptyState, QueryView } from '@/components/feedback/states';
import { FoodImage } from '@/components/FoodImage';
import { NutrientGrid, NutrientLine } from '@/components/nutrition';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Field } from '@/components/ui/field';
import { Input, Select } from '@/components/ui/input';
import { PageHeader, Switch } from '@/components/ui/misc';
import { useDebounced } from '@/features/foods/pages';
import { optionalNumber } from '@/features/onboarding/schemas';
import { errorMessage } from '@/lib/api/client';
import { groceryApi, mealPlansApi, pantryApi, recipesApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog, qk } from '@/lib/api/queryKeys';
import { formatDate, label, shiftDate, todayLocal } from '@/lib/utils';
import { toast } from '@/stores/ui';
import { DIET_TYPES, MEAL_PERIODS } from '@/types/api';

const onError = (title: string) => (e: unknown) => toast({ title, description: errorMessage(e), variant: 'error' });

export function RecipesPage() {
  const [q, setQ] = useState('');
  const [diet, setDiet] = useState('');
  const [maxMinutes, setMaxMinutes] = useState('');
  const [usePantry, setUsePantry] = useState(false);
  const debounced = useDebounced(q.trim());
  const params = { q: debounced, diet_type: diet, max_minutes: maxMinutes ? Number(maxMinutes) : undefined, use_pantry: usePantry || undefined };
  const recipes = useQuery({ queryKey: qk.recipes(params), queryFn: () => recipesApi.list(params) });
  return (
    <div>
      <PageHeader title="Recipes" description="Home cooking that fits your day." />
      <div className="mb-4 grid gap-2 sm:grid-cols-[1fr_auto_auto_auto] sm:items-center">
        <Input aria-label="Search recipes" placeholder="Search recipes" value={q} onChange={(e) => setQ(e.target.value)} />
        <Select aria-label="Diet" value={diet} onChange={(e) => setDiet(e.target.value)} className="sm:w-40">
          <option value="">Any diet</option>
          {DIET_TYPES.map((d) => (
            <option key={d} value={d}>
              {label(d)}
            </option>
          ))}
        </Select>
        <Select aria-label="Maximum time" value={maxMinutes} onChange={(e) => setMaxMinutes(e.target.value)} className="sm:w-36">
          <option value="">Any time</option>
          <option value="15">≤ 15 min</option>
          <option value="30">≤ 30 min</option>
          <option value="60">≤ 60 min</option>
        </Select>
        <label className="flex items-center gap-2 text-sm">
          <Switch checked={usePantry} onCheckedChange={setUsePantry} aria-label="Use my pantry" /> Use my pantry
        </label>
      </div>
      <QueryView query={recipes} isEmpty={(d) => d.length === 0} empty={<EmptyState icon={ChefHat} title="No recipes match" description="Try fewer filters." />}>
        {(d) => (
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {d.map((r) => (
              <li key={r.id}>
                <Card className="h-full overflow-hidden">
                  <FoodImage kind="recipes" id={r.id} name={r.title} className="aspect-[16/10] w-full" />
                  <div className="p-4">
                  <Link to={`/app/recipes/${r.id}`} className="font-semibold hover:underline">
                    {r.title}
                  </Link>
                  <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                    <Clock className="size-3.5" aria-hidden /> {(r.prep_minutes ?? 0) + (r.cook_minutes ?? 0)} min · serves {r.servings}
                    {r.cuisine ? ` · ${label(r.cuisine)}` : ''}
                  </p>
                  {r.nutrients_per_serving && <NutrientLine n={r.nutrients_per_serving} className="mt-2 block text-xs" />}
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {r.confidence && <ConfidenceChip confidence={r.confidence} />}
                    {r.diet_type && <Badge variant="muted">{label(r.diet_type)}</Badge>}
                    {typeof r.pantry_match === 'number' && <Badge>{Math.round(r.pantry_match * 100)}% in pantry</Badge>}
                  </div>
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </div>
  );
}

export function RecipeDetailPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const [servings, setServings] = useState<number | undefined>(undefined);
  const recipe = useQuery({ queryKey: qk.recipe(id, servings), queryFn: () => recipesApi.get(id, servings), placeholderData: (prev) => prev });
  const qc = useQueryClient();
  const log = useMutation({
    mutationFn: () => recipesApi.log(id),
    onSuccess: () => {
      void invalidateAfterFoodLog(qc);
      toast({ title: 'Logged 1 serving', variant: 'success' });
      navigate('/app');
    },
    onError: onError('Could not log this'),
  });
  const toGrocery = useMutation({
    mutationFn: () => groceryApi.fromRecipe(id, servings),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.grocery });
      toast({ title: 'Added missing items to your grocery list', variant: 'success' });
    },
    onError: onError('Could not add to grocery list'),
  });
  return (
    <div className="space-y-4">
      <Button asChild variant="ghost" size="sm">
        <Link to="/app/recipes">
          <ArrowLeft /> Recipes
        </Link>
      </Button>
      <QueryView query={recipe}>
        {(r) => {
          const current = servings ?? r.servings;
          return (
            <>
              <PageHeader title={r.title} description={`${(r.prep_minutes ?? 0) + (r.cook_minutes ?? 0)} min${r.cuisine ? ` · ${label(r.cuisine)}` : ''}`} />
              <FoodImage kind="recipes" id={r.id} name={r.title} credit className="h-56 w-full rounded-card sm:h-72" />
              <Card>
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-2">
                  <CardTitle>Nutrition per serving</CardTitle>
                  <div className="flex items-center gap-2">
                    <ConfidenceChip confidence={r.confidence} />
                    <div className="flex items-center gap-1" role="group" aria-label="Servings">
                      <Button variant="outline" size="icon" aria-label="Fewer servings" disabled={current <= 1} onClick={() => setServings(current - 1)}>
                        <Minus />
                      </Button>
                      <span className="w-20 text-center text-sm" aria-live="polite">
                        {current} serving{current === 1 ? '' : 's'}
                      </span>
                      <Button variant="outline" size="icon" aria-label="More servings" disabled={current >= 20} onClick={() => setServings(current + 1)}>
                        <Plus />
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <NutrientGrid n={r.nutrients_per_serving} />
                  <p className="mt-2 text-xs text-muted-foreground">Calculated from ingredients; may differ from what you cook.</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Ingredients</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-1.5 text-sm">
                    {r.ingredients.map((i, idx) => (
                      <li key={`${i.name}-${idx}`} className="flex items-center justify-between gap-2">
                        <span>
                          {i.name}
                          {i.note ? <span className="text-muted-foreground"> ({i.note})</span> : null}
                        </span>
                        <span className="flex items-center gap-2 text-muted-foreground tabular-nums">
                          {i.grams !== null ? `${Math.round(i.grams)} g` : '—'}
                          {i.in_pantry && <Badge>In pantry</Badge>}
                        </span>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
              {r.steps.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle>Steps</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <ol className="list-decimal space-y-2 pl-5 text-sm">
                      {r.steps.map((s, i) => (
                        <li key={i}>{s}</li>
                      ))}
                    </ol>
                  </CardContent>
                </Card>
              )}
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" onClick={() => toGrocery.mutate()} loading={toGrocery.isPending}>
                  <ShoppingBasket /> Add missing to grocery list
                </Button>
                <Button
                  loading={log.isPending}
                  onClick={() => log.mutate()}
                  disabled={!r.nutrients_per_serving}
                >
                  Log a serving
                </Button>
              </div>
            </>
          );
        }}
      </QueryView>
    </div>
  );
}

const pantrySchema = z.object({
  name: z.string().trim().min(1, 'Enter an item name').max(80),
  quantity: optionalNumber(0, 100000),
  unit: z.string().max(20).optional(),
  expires_on: z.string().optional(),
});

export function PantryPage() {
  const qc = useQueryClient();
  const items = useQuery({ queryKey: qk.pantry, queryFn: pantryApi.list });
  const form = useForm<z.input<typeof pantrySchema>, unknown, z.output<typeof pantrySchema>>({
    resolver: zodResolver(pantrySchema),
    defaultValues: { name: '', quantity: '', unit: '', expires_on: '' },
  });
  const invalidate = () => qc.invalidateQueries({ queryKey: qk.pantry });
  const create = useMutation({
    mutationFn: pantryApi.create,
    onSuccess: () => {
      void invalidate();
      form.reset();
    },
    onError: onError('Could not add item'),
  });
  const remove = useMutation({ mutationFn: pantryApi.remove, onSuccess: () => void invalidate(), onError: onError('Could not remove item') });
  const today = todayLocal();
  return (
    <div className="space-y-4">
      <PageHeader title="Pantry" description="What you have at home helps us suggest recipes." />
      <Card>
        <CardContent className="pt-5">
          <form
            noValidate
            className="grid gap-3 sm:grid-cols-[2fr_1fr_1fr_1fr_auto] sm:items-end"
            onSubmit={form.handleSubmit((v) =>
              create.mutate({ name: v.name, quantity: v.quantity ?? null, unit: v.unit || null, expires_on: v.expires_on || null, food_id: null }),
            )}
          >
            <Field label="Item" error={form.formState.errors.name?.message}>
              {(ids) => <Input {...ids} placeholder="e.g. Toor dal" {...form.register('name')} />}
            </Field>
            <Field label="Qty" error={form.formState.errors.quantity?.message}>
              {(ids) => <Input {...ids} type="number" {...form.register('quantity')} />}
            </Field>
            <Field label="Unit">{(ids) => <Input {...ids} placeholder="kg" {...form.register('unit')} />}</Field>
            <Field label="Expires">{(ids) => <Input {...ids} type="date" {...form.register('expires_on')} />}</Field>
            <Button type="submit" loading={create.isPending}>
              <Plus /> Add
            </Button>
          </form>
        </CardContent>
      </Card>
      <QueryView query={items} isEmpty={(d) => d.length === 0} empty={<EmptyState icon={Package} title="Your pantry is empty" description="Add a few staples to get pantry-based recipe ideas." />}>
        {(d) => (
          <ul className="space-y-2">
            {d.map((p) => (
              <li key={p.id} className="flex items-center justify-between gap-2 rounded-xl border border-border bg-card px-3.5 py-2.5 text-sm">
                <span>
                  <span className="font-medium">{p.name}</span>
                  {p.quantity !== null && ` · ${p.quantity} ${p.unit ?? ''}`}
                  {p.expires_on && (
                    <Badge variant={p.expires_on < today ? 'warning' : 'muted'} className="ml-2">
                      {p.expires_on < today ? 'Past date' : `Use by ${formatDate(p.expires_on)}`}
                    </Badge>
                  )}
                </span>
                <Button variant="ghost" size="icon" aria-label={`Remove ${p.name}`} onClick={() => remove.mutate(p.id)}>
                  <Trash2 />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </div>
  );
}

export function GroceryPage() {
  const qc = useQueryClient();
  const lists = useQuery({ queryKey: qk.grocery, queryFn: groceryApi.list });
  const [title, setTitle] = useState('');
  const invalidate = () => qc.invalidateQueries({ queryKey: qk.grocery });
  const create = useMutation({
    mutationFn: () => groceryApi.create({ title: title.trim(), items: [] }),
    onSuccess: () => {
      setTitle('');
      void invalidate();
    },
    onError: onError('Could not create list'),
  });
  const toggle = useMutation({
    mutationFn: (v: { listId: string; itemId: string; checked: boolean }) => groceryApi.updateItem(v.listId, v.itemId, { checked: v.checked }),
    onSuccess: () => void invalidate(),
    onError: onError('Could not update item'),
  });
  const remove = useMutation({
    mutationFn: (v: { listId: string; itemId: string }) => groceryApi.removeItem(v.listId, v.itemId),
    onSuccess: () => void invalidate(),
    onError: onError('Could not remove item'),
  });
  return (
    <div className="space-y-4">
      <PageHeader title="Grocery list" description="Add missing recipe ingredients from any recipe page." />
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (title.trim()) create.mutate();
        }}
      >
        <Input aria-label="New list name" placeholder="New list name" value={title} onChange={(e) => setTitle(e.target.value)} />
        <Button type="submit" disabled={!title.trim()} loading={create.isPending}>
          Create
        </Button>
      </form>
      <QueryView query={lists} isEmpty={(d) => d.length === 0} empty={<EmptyState icon={ShoppingBasket} title="No grocery lists yet" description="Open a recipe and add its missing ingredients." action={<Button asChild size="sm"><Link to="/app/recipes">Browse recipes</Link></Button>} />}>
        {(d) => (
          <div className="space-y-4">
            {d.map((list) => (
              <Card key={list.id}>
                <CardHeader>
                  <CardTitle>{list.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  {list.items.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No items.</p>
                  ) : (
                    <ul className="space-y-1.5">
                      {list.items.map((i) => (
                        <li key={i.id} className="flex items-center justify-between gap-2 text-sm">
                          <label className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              className="size-4 accent-[var(--primary)]"
                              checked={i.checked}
                              onChange={(e) => toggle.mutate({ listId: list.id, itemId: i.id, checked: e.target.checked })}
                            />
                            <span className={i.checked ? 'text-muted-foreground line-through' : ''}>
                              {i.name}
                              {i.quantity !== null ? ` · ${i.quantity} ${i.unit ?? ''}` : ''}
                            </span>
                          </label>
                          <Button variant="ghost" size="icon" aria-label={`Remove ${i.name}`} onClick={() => remove.mutate({ listId: list.id, itemId: i.id })}>
                            <Trash2 />
                          </Button>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </QueryView>
    </div>
  );
}

/** Monday of the week containing `date`. */
export function weekStart(date = todayLocal()): string {
  const [y, m, d] = date.split('-').map(Number);
  const dow = new Date(y, m - 1, d).getDay();
  return shiftDate(date, dow === 0 ? -6 : 1 - dow);
}

export function PlannerPage() {
  const qc = useQueryClient();
  const [start, setStart] = useState(weekStart());
  const plan = useQuery({ queryKey: qk.mealPlan(start), queryFn: () => mealPlansApi.get(start) });
  const generate = useMutation({
    mutationFn: () => mealPlansApi.generate(start),
    onSuccess: (p) => qc.setQueryData(qk.mealPlan(start), p),
    onError: onError('Could not generate a plan'),
  });
  const days = Array.from({ length: 7 }, (_, i) => shiftDate(start, i));
  return (
    <div className="space-y-4">
      <PageHeader
        title="Meal planner"
        description={`Week of ${formatDate(start, { day: 'numeric', month: 'long' })}`}
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => setStart(shiftDate(start, -7))}>
              Previous
            </Button>
            <Button variant="outline" size="sm" onClick={() => setStart(shiftDate(start, 7))}>
              Next
            </Button>
          </>
        }
      />
      <QueryView
        query={plan}
        isEmpty={(p) => !p || p.items.length === 0}
        empty={
          <EmptyState
            icon={CalendarDays}
            title="No plan for this week"
            description="Generate a draft plan from your targets and preferences. You can change anything."
            action={
              <Button onClick={() => generate.mutate()} loading={generate.isPending}>
                <Sparkles /> Generate draft plan
              </Button>
            }
          />
        }
      >
        {(p) => (
          <div className="space-y-3">
            {days.map((day) => {
              const items = (p?.items ?? []).filter((i) => i.date === day);
              return (
                <Card key={day} className="p-4">
                  <h2 className="mb-2 text-sm font-semibold">{formatDate(day, { weekday: 'long', day: 'numeric', month: 'short' })}</h2>
                  {items.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Nothing planned.</p>
                  ) : (
                    <ul className="space-y-1 text-sm">
                      {MEAL_PERIODS.flatMap((mp) =>
                        items
                          .filter((i) => i.meal_period === mp)
                          .map((i) => (
                            <li key={i.id} className="flex justify-between gap-2">
                              <span className="text-muted-foreground">{label(mp)}</span>
                              <span>
                                {i.recipe_id ? <Link className="hover:underline" to={`/app/recipes/${i.recipe_id}`}>{i.name ?? 'Recipe'}</Link> : (i.name ?? 'Food')}
                                {i.servings !== 1 ? ` × ${i.servings}` : ''}
                              </span>
                            </li>
                          )),
                      )}
                    </ul>
                  )}
                </Card>
              );
            })}
            <Button variant="outline" onClick={() => generate.mutate()} loading={generate.isPending}>
              <Sparkles /> Regenerate draft
            </Button>
          </div>
        )}
      </QueryView>
    </div>
  );
}
