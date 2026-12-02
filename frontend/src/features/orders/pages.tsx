import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Minus, Plus, Search, ShoppingCart, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router';
import { ConfidenceChip, DemoBadge, EmptyState, ErrorState, ListSkeleton, QueryView } from '@/components/feedback/states';
import { NutrientLine } from '@/components/nutrition';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { Field } from '@/components/ui/field';
import { Input, Select } from '@/components/ui/input';
import { Alert, Checkbox, PageHeader } from '@/components/ui/misc';
import { useDebounced } from '@/features/foods/pages';
import { FRACTIONS } from '@/features/log/hooks';
import { ApiError, errorMessage } from '@/lib/api/client';
import { ordersApi, providersApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog, qk } from '@/lib/api/queryKeys';
import { formatDate, formatInr, label, newIdempotencyKey } from '@/lib/utils';
import { toast } from '@/stores/ui';
import type { Order } from '@/types/api';

export interface OrderReviewState {
  provider?: string;
  items?: { external_item_id: string; name: string; quantity: number }[];
  query?: string;
}

const paymentLabel = (m: string | null) => (!m || m === 'cash_on_delivery' ? 'Cash on delivery' : label(m));

function DraftBuilder({ initial, onCreated }: { initial: OrderReviewState; onCreated: (o: Order) => void }) {
  const providers = useQuery({ queryKey: qk.providers, queryFn: providersApi.list });
  const [provider, setProvider] = useState(initial.provider ?? '');
  const [q, setQ] = useState(initial.query ?? '');
  const [items, setItems] = useState(initial.items ?? []);
  const [address, setAddress] = useState('Home');
  const debounced = useDebounced(q.trim());
  const active = provider || providers.data?.find((p) => p.enabled)?.provider || '';
  const menu = useQuery({
    queryKey: qk.providerSearch(active, debounced),
    queryFn: () => providersApi.search(active, debounced),
    enabled: Boolean(active) && debounced.length >= 2,
  });
  const draft = useMutation({
    mutationFn: () =>
      ordersApi.draft({
        provider: active,
        items: items.map((i) => ({ external_item_id: i.external_item_id, quantity: i.quantity })),
        delivery_address_label: address.trim(),
      }),
    onSuccess: onCreated,
  });
  const setQty = (id: string, qty: number) =>
    setItems((xs) => (qty <= 0 ? xs.filter((x) => x.external_item_id !== id) : xs.map((x) => (x.external_item_id === id ? { ...x, quantity: qty } : x))));

  if (providers.isPending) return <ListSkeleton rows={2} />;
  if (providers.isError) return <ErrorState error={providers.error} onRetry={() => void providers.refetch()} />;
  const selected = providers.data.find((p) => p.provider === active);

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="space-y-3 pt-5">
          <Field label="Provider">
            {(ids) => (
              <Select {...ids} value={active} onChange={(e) => setProvider(e.target.value)}>
                {providers.data.map((p) => (
                  <option key={p.provider} value={p.provider} disabled={!p.enabled}>
                    {p.display_name}
                    {p.is_mock ? ' (demo)' : ''}
                    {!p.enabled ? ' — unavailable' : ''}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {selected?.is_mock && <DemoBadge />}
          {selected && selected.capabilities.order_placement === false && (
            <Alert variant="warning">This provider does not support placing orders.</Alert>
          )}
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input aria-label="Search menu" placeholder="Search the menu" className="pl-10" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          {menu.isFetching && <ListSkeleton rows={1} />}
          {menu.isError && <ErrorState error={menu.error} onRetry={() => void menu.refetch()} />}
          {menu.data && (
            <ul className="space-y-2" aria-label="Menu results">
              {menu.data.length === 0 && <li className="text-sm text-muted-foreground">No menu items found.</li>}
              {menu.data.map((m) => (
                <li key={m.external_item_id} className="flex items-center justify-between gap-2 rounded-xl border border-border p-3">
                  <div className="min-w-0">
                    <p className="font-medium">{m.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {m.restaurant ? `${m.restaurant} · ` : ''}
                      {formatInr(m.price_inr)}
                    </p>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5">
                      <NutrientLine n={m.nutrients} className="text-xs" />
                      <ConfidenceChip confidence={m.confidence} />
                      {m.is_mock && <DemoBadge />}
                    </div>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    aria-label={`Add ${m.name}`}
                    disabled={m.availability === 'unavailable'}
                    onClick={() =>
                      setItems((xs) =>
                        xs.some((x) => x.external_item_id === m.external_item_id)
                          ? xs
                          : [...xs, { external_item_id: m.external_item_id, name: m.name, quantity: 1 }],
                      )
                    }
                  >
                    <Plus /> Add
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Your items</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {items.length === 0 ? (
            <p className="text-sm text-muted-foreground">Search the menu and add items.</p>
          ) : (
            <ul className="space-y-2">
              {items.map((i) => (
                <li key={i.external_item_id} className="flex items-center justify-between gap-2 text-sm">
                  <span className="font-medium">{i.name}</span>
                  <span className="flex items-center gap-1">
                    <Button variant="outline" size="icon" aria-label={`Decrease ${i.name}`} onClick={() => setQty(i.external_item_id, i.quantity - 1)}>
                      {i.quantity === 1 ? <Trash2 /> : <Minus />}
                    </Button>
                    <span className="w-8 text-center tabular-nums">{i.quantity}</span>
                    <Button variant="outline" size="icon" aria-label={`Increase ${i.name}`} disabled={i.quantity >= 10} onClick={() => setQty(i.external_item_id, i.quantity + 1)}>
                      <Plus />
                    </Button>
                  </span>
                </li>
              ))}
            </ul>
          )}
          <Field label="Delivery address label" hint="A saved address name with the provider, e.g. Home or Office.">
            {(ids) => <Input {...ids} value={address} maxLength={60} onChange={(e) => setAddress(e.target.value)} />}
          </Field>
          {draft.isError && <Alert variant="danger">{errorMessage(draft.error)}</Alert>}
          <Button className="w-full" disabled={!items.length || !address.trim() || !active} loading={draft.isPending} onClick={() => draft.mutate()}>
            Get order total
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}

/** Explicit confirmation of items, address, total and payment, then confirm with an idempotency key. */
export function ConfirmOrder({ order, onPlaced }: { order: Order; onPlaced: (o: Order) => void }) {
  const qc = useQueryClient();
  // One key per draft so retries of the same confirmation are safe.
  const [idempotencyKey] = useState(newIdempotencyKey);
  const [checks, setChecks] = useState({ items: false, address: false, total: false, payment: false });
  const payment = order.payment_method ?? order.payment_methods_available?.[0] ?? 'cash_on_delivery';
  const confirm = useMutation({
    mutationFn: () =>
      ordersApi.confirm(
        order.id,
        { confirm_items: true, confirm_address: true, confirm_total_inr: order.total_inr as number, confirm_payment_method: payment },
        idempotencyKey,
      ),
    onSuccess: (o) => {
      void qc.invalidateQueries({ queryKey: qk.orders });
      onPlaced(o);
    },
    onError: (e) => {
      if (e instanceof ApiError && e.status === 409) {
        setChecks({ items: false, address: false, total: false, payment: false });
        void qc.invalidateQueries({ queryKey: qk.order(order.id) });
      }
    },
  });
  const allChecked = Object.values(checks).every(Boolean);
  const canConfirm = allChecked && order.status === 'awaiting_confirmation' && order.total_inr !== null;
  const row = (key: keyof typeof checks, text: string) => (
    <div className="flex items-start gap-3">
      <Checkbox id={`confirm-${key}`} checked={checks[key]} onCheckedChange={(v) => setChecks((c) => ({ ...c, [key]: v === true }))} className="mt-0.5" />
      <label htmlFor={`confirm-${key}`} className="text-sm leading-snug">
        {text}
      </label>
    </div>
  );

  return (
    <div className="space-y-4">
      {order.is_mock && (
        <Alert variant="info" title="Demo order">
          This uses a demo provider. No real order will be placed and nothing will be delivered. <DemoBadge className="ml-1" />
        </Alert>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Review your order</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <ul className="divide-y divide-border">
            {order.items.map((i) => (
              <li key={i.external_item_id} className="flex justify-between gap-2 py-2">
                <span>
                  {i.quantity} × {i.name}
                </span>
                <span className="tabular-nums">{formatInr(i.price_inr)}</span>
              </li>
            ))}
          </ul>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5">
            <dt className="text-muted-foreground">Provider</dt>
            <dd>{order.provider}</dd>
            <dt className="text-muted-foreground">Deliver to</dt>
            <dd>{order.delivery_address_label}</dd>
            <dt className="text-muted-foreground">Total</dt>
            <dd className="font-semibold">{formatInr(order.total_inr)}</dd>
            <dt className="text-muted-foreground">Payment</dt>
            <dd>{paymentLabel(payment)}</dd>
          </dl>
          <Alert variant="warning">Orders cannot be cancelled once placed. Please check everything carefully.</Alert>
          <fieldset className="space-y-2.5">
            <legend className="mb-1 font-medium">Please confirm each of these</legend>
            {row('items', 'The items and quantities are correct')}
            {row('address', `Deliver to "${order.delivery_address_label}"`)}
            {row('total', `I agree to pay the total of ${formatInr(order.total_inr)}`)}
            {row('payment', `Payment method: ${paymentLabel(payment)}`)}
          </fieldset>
          {order.total_inr === null && <Alert variant="danger">The provider did not return a total, so this order cannot be confirmed.</Alert>}
          {confirm.isError && (
            <Alert variant="danger">
              {confirm.error instanceof ApiError && confirm.error.status === 409
                ? 'The total or details changed. Please review the updated order and confirm again.'
                : errorMessage(confirm.error)}
            </Alert>
          )}
          <Button className="w-full" disabled={!canConfirm} loading={confirm.isPending} onClick={() => confirm.mutate()}>
            <ShoppingCart /> Place order
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}

export function OrderReviewPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const orderId = params.get('order');
  const order = useQuery({ queryKey: qk.order(orderId ?? ''), queryFn: () => ordersApi.get(orderId!), enabled: Boolean(orderId) });
  const initial = (location.state as OrderReviewState | null) ?? {};
  const placed = (o: Order) => {
    toast({ title: o.is_mock ? 'Demo order placed' : 'Order placed', variant: 'success' });
    navigate('/app/orders', { replace: true });
  };
  return (
    <div>
      <PageHeader title="Order review" description="Nothing is ordered until you confirm every detail." />
      {!orderId ? (
        <DraftBuilder
          initial={initial}
          onCreated={(o) => {
            setParams({ order: o.id }, { replace: true });
            order.refetch().catch(() => undefined);
          }}
        />
      ) : (
        <QueryView query={order}>{(o) => <ConfirmOrder key={o.id} order={o} onPlaced={placed} />}</QueryView>
      )}
    </div>
  );
}

function LogConsumptionDialog({ order, onClose }: { order: Order; onClose: () => void }) {
  const qc = useQueryClient();
  const [fractions, setFractions] = useState<Record<string, number>>(Object.fromEntries(order.items.map((i) => [i.external_item_id, 1])));
  const log = useMutation({
    mutationFn: () =>
      ordersApi.logConsumption(order.id, {
        items: Object.entries(fractions)
          .filter(([, f]) => f > 0)
          .map(([external_item_id, consumed_fraction]) => ({ external_item_id, consumed_fraction })),
      }),
    onSuccess: () => {
      void invalidateAfterFoodLog(qc);
      toast({ title: 'Logged from your order', variant: 'success' });
      onClose();
    },
  });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title="Did you eat this?" description="Nutrition for restaurant food is estimated.">
        <div className="space-y-3">
          {order.items.map((i) => (
            <Field key={i.external_item_id} label={`${i.quantity} × ${i.name}`}>
              {(ids) => (
                <Select {...ids} value={fractions[i.external_item_id]} onChange={(e) => setFractions((f) => ({ ...f, [i.external_item_id]: Number(e.target.value) }))}>
                  {FRACTIONS.map((f) => (
                    <option key={f.value} value={f.value}>
                      {f.label}
                    </option>
                  ))}
                  <option value={0}>Didn&apos;t eat it</option>
                </Select>
              )}
            </Field>
          ))}
          {log.isError && <Alert variant="danger">{errorMessage(log.error)}</Alert>}
          <Button className="w-full" loading={log.isPending} disabled={Object.values(fractions).every((f) => f === 0)} onClick={() => log.mutate()}>
            Log consumption
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

const statusVariant = { draft: 'muted', awaiting_confirmation: 'warning', placed: 'info', failed: 'danger', delivered: 'default' } as const;

export function OrdersPage() {
  const orders = useQuery({ queryKey: qk.orders, queryFn: ordersApi.list });
  const [logging, setLogging] = useState<Order | null>(null);
  return (
    <div>
      <PageHeader
        title="Orders"
        actions={
          <Button asChild size="sm">
            <Link to="/app/orders/review">New order</Link>
          </Button>
        }
      />
      <QueryView query={orders} isEmpty={(d) => d.length === 0} empty={<EmptyState icon={ShoppingCart} title="No orders yet" description="Order suggestions appear on your dashboard." />}>
        {(d) => (
          <ul className="space-y-3">
            {d.map((o) => (
              <li key={o.id}>
                <Card className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-medium">{o.items.map((i) => `${i.quantity} × ${i.name}`).join(', ')}</p>
                      <p className="text-xs text-muted-foreground">
                        {o.provider} · {formatDate(o.created_at)} · {formatInr(o.total_inr)}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant={statusVariant[o.status]}>{label(o.status)}</Badge>
                      {o.is_mock && <DemoBadge />}
                    </div>
                  </div>
                  <div className="mt-3 flex gap-2">
                    {o.status === 'awaiting_confirmation' && (
                      <Button asChild size="sm">
                        <Link to={`/app/orders/review?order=${o.id}`}>Review and confirm</Link>
                      </Button>
                    )}
                    {(o.status === 'placed' || o.status === 'delivered') && (
                      <Button size="sm" variant="secondary" onClick={() => setLogging(o)}>
                        Did you eat this? Log it
                      </Button>
                    )}
                    {o.status === 'failed' && (
                      <span className="flex items-center gap-1 text-xs text-destructive">
                        <AlertTriangle className="size-3.5" aria-hidden /> This order was not placed.
                      </span>
                    )}
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
      {logging && <LogConsumptionDialog order={logging} onClose={() => setLogging(null)} />}
    </div>
  );
}
