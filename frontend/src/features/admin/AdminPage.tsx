import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { ConfidenceChip, EmptyState, QueryView } from '@/components/feedback/states';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Field } from '@/components/ui/field';
import { Input, Select, Textarea } from '@/components/ui/input';
import { Alert, PageHeader, Switch, Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { adminApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { formatDate, label } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';
import { toast } from '@/stores/ui';
import { DIET_TYPES, type DietType, type FeatureFlag, type SafetyRule } from '@/types/api';

const onError = (title: string) => (e: unknown) => toast({ title, description: errorMessage(e), variant: 'error' });

function StatsTab() {
  const q = useQuery({ queryKey: qk.admin('stats'), queryFn: adminApi.stats });
  return (
    <QueryView query={q}>
      {(s) => (
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {Object.entries(s).map(([k, v]) => (
            <Card key={k} className="p-4">
              <dt className="text-xs text-muted-foreground">{label(k)}</dt>
              <dd className="text-xl font-semibold tabular-nums">{v.toLocaleString('en-IN')}</dd>
            </Card>
          ))}
        </dl>
      )}
    </QueryView>
  );
}

function FoodsTab() {
  const qc = useQueryClient();
  const [q, setQ] = useState('');
  const foods = useQuery({ queryKey: qk.admin('foods', { q }), queryFn: () => adminApi.foods(q || undefined) });
  const [name, setName] = useState('');
  const [kcal, setKcal] = useState('');
  const [diet, setDiet] = useState<DietType | ''>('');
  const invalidate = () => qc.invalidateQueries({ queryKey: ['admin', 'foods'] });
  const create = useMutation({
    mutationFn: () => adminApi.createFood({ name: name.trim(), diet_type: diet as DietType, kcal_100g: kcal ? Number(kcal) : null, confidence: 'estimated', is_active: false }),
    onSuccess: () => {
      setName('');
      setKcal('');
      setDiet('');
      void invalidate();
      toast({ title: 'Food created (inactive until reviewed)', variant: 'success' });
    },
    onError: onError('Could not create food'),
  });
  const toggle = useMutation({
    mutationFn: (v: { id: string; is_active: boolean }) => adminApi.updateFood(v.id, { is_active: v.is_active }),
    onSuccess: () => void invalidate(),
    onError: onError('Could not update food'),
  });
  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 pt-5 sm:grid-cols-[2fr_1fr_1fr_auto] sm:items-end">
          <Field label="New food name">{(ids) => <Input {...ids} value={name} onChange={(e) => setName(e.target.value)} />}</Field>
          <Field label="kcal / 100 g" optional>
            {(ids) => <Input {...ids} type="number" min="0" value={kcal} onChange={(e) => setKcal(e.target.value)} />}
          </Field>
          <Field label="Diet type">
            {(ids) => (
              <Select {...ids} value={diet} onChange={(e) => setDiet(e.target.value as DietType | '')}>
                <option value="">Choose</option>
                {DIET_TYPES.map((d) => (
                  <option key={d} value={d}>
                    {label(d)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Button disabled={!name.trim() || !diet} loading={create.isPending} onClick={() => create.mutate()}>
            Add food
          </Button>
        </CardContent>
      </Card>
      <Input aria-label="Filter foods" placeholder="Filter foods" value={q} onChange={(e) => setQ(e.target.value)} />
      <QueryView query={foods} isEmpty={(d) => d.length === 0} empty={<EmptyState title="No foods" />}>
        {(d) => (
          <ul className="space-y-2">
            {d.map((f) => (
              <li key={f.id} className="flex items-center justify-between gap-2 rounded-xl border border-border bg-card px-3.5 py-2.5 text-sm">
                <span>
                  <span className="font-medium">{f.name}</span>{' '}
                  <span className="text-muted-foreground">
                    {f.kcal_100g ?? '—'} kcal · {f.data_source ?? 'no source'}
                  </span>{' '}
                  <ConfidenceChip confidence={f.confidence} />
                </span>
                <label className="flex items-center gap-2 text-xs">
                  Active
                  <Switch checked={f.is_active} onCheckedChange={(v) => toggle.mutate({ id: f.id, is_active: v })} aria-label={`${f.name} active`} />
                </label>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </div>
  );
}

function SafetyRulesTab({ canApprove, canCreate }: { canApprove: boolean; canCreate: boolean }) {
  const qc = useQueryClient();
  const rules = useQuery({ queryKey: qk.admin('safety-rules'), queryFn: adminApi.safetyRules });
  const [draft, setDraft] = useState({ rule_type: 'food_medication' as SafetyRule['rule_type'], effect: 'warn' as SafetyRule['effect'], message: '', source: '', trigger: '{}' });
  const [triggerError, setTriggerError] = useState<string | null>(null);
  const invalidate = () => qc.invalidateQueries({ queryKey: qk.admin('safety-rules') });
  const create = useMutation({
    mutationFn: (trigger: Record<string, unknown>) =>
      adminApi.createSafetyRule({ rule_type: draft.rule_type, effect: draft.effect, message: draft.message.trim(), source: draft.source.trim() || null, trigger }),
    onSuccess: () => {
      setDraft((d) => ({ ...d, message: '', source: '', trigger: '{}' }));
      void invalidate();
      toast({ title: 'Draft rule created. It will not run until a clinical reviewer approves it.', variant: 'success' });
    },
    onError: onError('Could not create rule'),
  });
  const approve = useMutation({
    mutationFn: adminApi.approveSafetyRule,
    onSuccess: () => {
      void invalidate();
      toast({ title: 'Rule approved', variant: 'success' });
    },
    onError: onError('Could not approve rule'),
  });
  const submit = () => {
    try {
      const t = JSON.parse(draft.trigger) as unknown;
      if (!t || typeof t !== 'object' || Array.isArray(t)) throw new Error();
      setTriggerError(null);
      create.mutate(t as Record<string, unknown>);
    } catch {
      setTriggerError('Trigger must be a JSON object');
    }
  };
  return (
    <div className="space-y-4">
      <Alert variant="warning">Rules ship as drafts and only run after approval by a clinical reviewer. Medication interaction checks are limited and not comprehensive.</Alert>
      {canCreate && (
        <Card>
          <CardHeader>
            <CardTitle>New draft rule</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2">
            <Field label="Type">
              {(ids) => (
                <Select {...ids} value={draft.rule_type} onChange={(e) => setDraft({ ...draft, rule_type: e.target.value as SafetyRule['rule_type'] })}>
                  <option value="food_medication">Food–medication</option>
                  <option value="condition">Condition</option>
                  <option value="escalation">Escalation</option>
                </Select>
              )}
            </Field>
            <Field label="Effect">
              {(ids) => (
                <Select {...ids} value={draft.effect} onChange={(e) => setDraft({ ...draft, effect: e.target.value as SafetyRule['effect'] })}>
                  <option value="warn">Warn</option>
                  <option value="exclude">Exclude</option>
                  <option value="escalate">Escalate</option>
                </Select>
              )}
            </Field>
            <Field label="User-facing message" className="sm:col-span-2">
              {(ids) => <Input {...ids} value={draft.message} onChange={(e) => setDraft({ ...draft, message: e.target.value })} />}
            </Field>
            <Field label="Source (citation)">{(ids) => <Input {...ids} value={draft.source} onChange={(e) => setDraft({ ...draft, source: e.target.value })} />}</Field>
            <Field label="Trigger (JSON)" error={triggerError ?? undefined}>
              {(ids) => <Textarea {...ids} className="min-h-11 font-mono text-xs" value={draft.trigger} onChange={(e) => setDraft({ ...draft, trigger: e.target.value })} />}
            </Field>
            <Button className="sm:col-span-2 sm:justify-self-start" disabled={!draft.message.trim() || !draft.source.trim()} loading={create.isPending} onClick={submit}>
              Create draft
            </Button>
          </CardContent>
        </Card>
      )}
      <QueryView query={rules} isEmpty={(d) => d.length === 0} empty={<EmptyState title="No safety rules" />}>
        {(d) => (
          <ul className="space-y-2">
            {d.map((r) => (
              <li key={r.id} className="rounded-xl border border-border bg-card p-3.5 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium">{r.message}</p>
                  <div className="flex gap-1.5">
                    <Badge variant="outline">{label(r.rule_type)}</Badge>
                    <Badge variant={r.effect === 'exclude' ? 'danger' : 'warning'}>{label(r.effect)}</Badge>
                    <Badge variant={r.status === 'approved' ? 'default' : 'muted'}>{label(r.status)}</Badge>
                  </div>
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  v{r.version} · source: {r.source ?? '—'}
                  {r.approved_at ? ` · approved ${formatDate(r.approved_at)}` : ''}
                </p>
                <pre className="mt-1 overflow-x-auto rounded-lg bg-muted p-2 text-xs">{JSON.stringify(r.trigger)}</pre>
                {r.status === 'draft' && canApprove && (
                  <Button size="sm" className="mt-2" loading={approve.isPending && approve.variables === r.id} onClick={() => approve.mutate(r.id)}>
                    Approve rule
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </div>
  );
}

function FlagsTab() {
  const qc = useQueryClient();
  const flags = useQuery({ queryKey: qk.admin('flags'), queryFn: adminApi.featureFlags });
  const save = useMutation({
    mutationFn: (f: FeatureFlag) => adminApi.putFeatureFlags([{ key: f.key, enabled: f.enabled }]),
    onSuccess: () => void qc.invalidateQueries({ queryKey: qk.admin('flags') }),
    onError: onError('Could not update flag'),
  });
  return (
    <QueryView query={flags} isEmpty={(d) => d.length === 0} empty={<EmptyState title="No feature flags" />}>
      {(d) => (
        <ul className="space-y-2">
          {d.map((f) => (
            <li key={f.key} className="flex items-center justify-between gap-3 rounded-xl border border-border bg-card px-3.5 py-2.5 text-sm">
              <span>
                <span className="font-mono font-medium">{f.key}</span>
                {f.description && <span className="block text-xs text-muted-foreground">{f.description}</span>}
              </span>
              <Switch checked={f.enabled} aria-label={`Toggle ${f.key}`} onCheckedChange={(v) => save.mutate({ ...f, enabled: v })} />
            </li>
          ))}
        </ul>
      )}
    </QueryView>
  );
}

function AuditTab() {
  const q = useQuery({ queryKey: qk.admin('audit'), queryFn: () => adminApi.auditLogs(1) });
  return (
    <QueryView query={q} isEmpty={(d) => d.length === 0} empty={<EmptyState title="No audit entries" />}>
      {(d) => (
        <div className="overflow-x-auto rounded-xl border border-border">
          <table className="w-full text-left text-sm">
            <thead className="bg-muted text-xs text-muted-foreground">
              <tr>
                <th className="px-3 py-2 font-medium">When</th>
                <th className="px-3 py-2 font-medium">Action</th>
                <th className="px-3 py-2 font-medium">Entity</th>
                <th className="px-3 py-2 font-medium">Actor</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {d.map((a) => (
                <tr key={a.id}>
                  <td className="px-3 py-2 whitespace-nowrap">{new Date(a.created_at).toLocaleString('en-IN')}</td>
                  <td className="px-3 py-2">{a.action}</td>
                  <td className="px-3 py-2">
                    {a.entity}
                    {a.entity_id ? ` · ${a.entity_id.slice(0, 8)}` : ''}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs">{a.actor_user_id?.slice(0, 8) ?? 'system'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </QueryView>
  );
}

function AiUsageTab() {
  const q = useQuery({ queryKey: qk.admin('ai-usage'), queryFn: adminApi.aiUsage });
  return (
    <QueryView query={q} isEmpty={(d) => d.length === 0} empty={<EmptyState title="No AI usage recorded" />}>
      {(d) => {
        const totals = d.reduce(
          (t, r) => ({ input: t.input + r.input_tokens, output: t.output + r.output_tokens, cost: t.cost + (r.cost_usd ?? 0) }),
          { input: 0, output: 0, cost: 0 },
        );
        return (
          <div className="space-y-3">
            <p className="text-sm text-muted-foreground">
              {d.length} calls · {totals.input.toLocaleString()} input / {totals.output.toLocaleString()} output tokens · ${totals.cost.toFixed(2)}
            </p>
            <ul className="space-y-1.5 text-sm">
              {d.map((r) => (
                <li key={r.id} className="rounded-xl border border-border bg-card px-3.5 py-2">
                  {new Date(r.created_at).toLocaleString('en-IN')} · {r.provider}/{r.model} · {r.input_tokens}+{r.output_tokens} tokens
                  {r.cost_usd !== null ? ` · $${r.cost_usd.toFixed(4)}` : ''}
                </li>
              ))}
            </ul>
          </div>
        );
      }}
    </QueryView>
  );
}

export default function AdminPage() {
  const role = useAuthStore((s) => s.user?.role);
  const isAdmin = role === 'admin';
  const isReviewer = role === 'clinical_reviewer';
  return (
    <div>
      <PageHeader title="Admin portal" description="Aggregate data only. No personal health information is shown here." />
      <Tabs defaultValue={isAdmin ? 'stats' : 'safety'}>
        <div className="overflow-x-auto pb-1">
          <TabsList>
            {isAdmin && <TabsTrigger value="stats">Overview</TabsTrigger>}
            {isAdmin && <TabsTrigger value="foods">Foods</TabsTrigger>}
            <TabsTrigger value="safety">Safety rules</TabsTrigger>
            {isAdmin && <TabsTrigger value="flags">Feature flags</TabsTrigger>}
            {isAdmin && <TabsTrigger value="audit">Audit log</TabsTrigger>}
            {isAdmin && <TabsTrigger value="ai">AI usage</TabsTrigger>}
          </TabsList>
        </div>
        {isAdmin && (
          <TabsContent value="stats">
            <StatsTab />
          </TabsContent>
        )}
        {isAdmin && (
          <TabsContent value="foods">
            <FoodsTab />
          </TabsContent>
        )}
        <TabsContent value="safety">
          <SafetyRulesTab canApprove={isReviewer} canCreate={isAdmin} />
        </TabsContent>
        {isAdmin && (
          <TabsContent value="flags">
            <FlagsTab />
          </TabsContent>
        )}
        {isAdmin && (
          <TabsContent value="audit">
            <AuditTab />
          </TabsContent>
        )}
        {isAdmin && (
          <TabsContent value="ai">
            <AiUsageTab />
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
}
