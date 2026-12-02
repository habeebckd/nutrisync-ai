import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  BarChart3,
  Bell,
  ChevronRight,
  Download,
  Droplets,
  FileText,
  History,
  HeartPulse,
  LogOut,
  Plug,
  RefreshCw,
  Shield,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { Link } from 'react-router';
import { AllergyPicker } from '@/components/forms/AllergyPicker';
import { DemoBadge, ErrorState, ListSkeleton, QueryView } from '@/components/feedback/states';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { Field } from '@/components/ui/field';
import { Input, Textarea } from '@/components/ui/input';
import { Alert, Checkbox, PageHeader, Switch } from '@/components/ui/misc';
import { useLogout } from '@/features/auth/hooks';
import { type HealthValues, hasHealthData, healthSchema } from '@/features/onboarding/schemas';
import { HEALTH_DEFAULTS } from '@/features/onboarding/steps/HealthStep';
import { TargetSummary } from '@/features/onboarding/TargetsRevealPage';
import { PushToggle } from '@/features/reminders/PushToggle';
import { BrowserPermission } from '@/features/reminders/Reminders';
import { ApiError, errorMessage } from '@/lib/api/client';
import { notificationsApi, privacyApi, profileApi, providersApi, targetsApi } from '@/lib/api/endpoints';
import { invalidateAfterProfile, qk } from '@/lib/api/queryKeys';
import { downloadJson, label, todayLocal } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';
import { toast } from '@/stores/ui';
import type { Allergy, NotificationPreferences } from '@/types/api';

const links = [
  { to: '/app/history', label: 'Meal history', icon: History },
  { to: '/app/report', label: 'Daily report', icon: FileText },
  { to: '/app/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/app/water', label: 'Water', icon: Droplets },
  { to: '/app/body', label: 'Weight and activity', icon: Activity },
  { to: '/app/settings/health', label: 'Health and allergies', icon: HeartPulse },
  { to: '/app/settings/notifications', label: 'Notifications', icon: Bell },
  { to: '/app/settings/integrations', label: 'Connected services', icon: Plug },
  { to: '/app/settings/privacy', label: 'Account and privacy', icon: Shield },
];

export function ProfilePage() {
  const user = useAuthStore((s) => s.user);
  const logout = useLogout();
  const qc = useQueryClient();
  const target = useQuery({ queryKey: qk.targetCurrent, queryFn: targetsApi.current });
  const recalc = useMutation({
    mutationFn: targetsApi.recalculate,
    onSuccess: (t) => {
      qc.setQueryData(qk.targetCurrent, t);
      void invalidateAfterProfile(qc);
      toast({ title: 'Targets updated', description: `Version ${t.version}`, variant: 'success' });
    },
    onError: (e) => toast({ title: 'Could not recalculate', description: errorMessage(e), variant: 'error' }),
  });
  const isStaff = user && (user.role === 'admin' || user.role === 'clinical_reviewer');

  return (
    <div className="space-y-4">
      <PageHeader title={user?.full_name ?? 'Profile'} description={user?.email} />
      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-2">
          <CardTitle>Daily targets</CardTitle>
          <Button size="sm" variant="outline" onClick={() => recalc.mutate()} loading={recalc.isPending}>
            <RefreshCw /> Recalculate
          </Button>
        </CardHeader>
        <CardContent>
          {target.isPending && <ListSkeleton rows={2} />}
          {target.isError && <ErrorState error={target.error} onRetry={() => void target.refetch()} />}
          {target.data && (
            <>
              {target.data.restricted && <Alert variant="warning" className="mb-3">{target.data.restriction_reason}</Alert>}
              <TargetSummary target={target.data} />
            </>
          )}
        </CardContent>
      </Card>
      <Card>
        <nav aria-label="Profile sections">
          <ul className="divide-y divide-border">
            {[...links, ...(isStaff ? [{ to: '/app/admin', label: 'Admin portal', icon: ShieldCheck }] : [])].map(({ to, label: l, icon: Icon }) => (
              <li key={to}>
                <Link to={to} className="flex items-center gap-3 px-5 py-3.5 text-sm hover:bg-muted focus-visible:bg-muted">
                  <Icon className="size-4 text-muted-foreground" aria-hidden />
                  <span className="flex-1">{l}</span>
                  <ChevronRight className="size-4 text-muted-foreground" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </Card>
      <div className="flex flex-wrap gap-2">
        <ThemeToggle showLabel />
        <Button variant="ghost" size="sm" onClick={logout}>
          <LogOut /> Log out
        </Button>
      </div>
    </div>
  );
}

export function NotificationsPage() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: qk.notifications, queryFn: notificationsApi.get });
  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null);
  useEffect(() => {
    if (q.data) setPrefs(q.data);
  }, [q.data]);
  const save = useMutation({
    mutationFn: notificationsApi.put,
    onSuccess: (d) => {
      qc.setQueryData(qk.notifications, d ?? prefs);
      void qc.invalidateQueries({ queryKey: qk.remindersDue });
      toast({ title: 'Preferences saved', variant: 'success' });
    },
    onError: (e) => toast({ title: 'Could not save', description: errorMessage(e), variant: 'error' }),
  });
  const toggle = (key: 'meal_reminders' | 'water_reminders' | 'daily_summary', text: string, hint: string) =>
    prefs && (
      <div className="flex items-center justify-between gap-4 py-3">
        <label htmlFor={key} className="text-sm">
          <span className="block font-medium">{text}</span>
          <span className="block text-xs text-muted-foreground">{hint}</span>
        </label>
        <Switch id={key} checked={prefs[key]} onCheckedChange={(v) => setPrefs({ ...prefs, [key]: v })} />
      </div>
    );
  return (
    <div>
      <PageHeader title="Notifications" description="Gentle reminders only, never more than you choose." />
      <QueryView query={q}>
        {() =>
          prefs && (
            <Card>
              <CardContent className="divide-y divide-border pt-2">
                {toggle('meal_reminders', 'Meal reminders', 'A nudge at the start of each meal window')}
                {toggle('water_reminders', 'Water reminders', 'Occasional reminders to drink water')}
                {toggle('daily_summary', 'Daily summary', 'A short recap in the evening')}
                <div className="grid gap-3 py-3 sm:grid-cols-3">
                  <Field label="Quiet from">
                    {(ids) => <Input {...ids} type="time" value={prefs.quiet_start ?? ''} onChange={(e) => setPrefs({ ...prefs, quiet_start: e.target.value || null })} />}
                  </Field>
                  <Field label="Quiet until">
                    {(ids) => <Input {...ids} type="time" value={prefs.quiet_end ?? ''} onChange={(e) => setPrefs({ ...prefs, quiet_end: e.target.value || null })} />}
                  </Field>
                  <Field label="Max per day">
                    {(ids) => (
                      <Input
                        {...ids}
                        type="number"
                        min={0}
                        max={20}
                        value={prefs.max_per_day}
                        onChange={(e) => setPrefs({ ...prefs, max_per_day: Math.max(0, Math.min(20, Number(e.target.value) || 0)) })}
                      />
                    )}
                  </Field>
                </div>
                <BrowserPermission />
                <PushToggle />
                <div className="pt-3">
                  <Button onClick={() => save.mutate(prefs)} loading={save.isPending}>
                    Save preferences
                  </Button>
                </div>
              </CardContent>
            </Card>
          )
        }
      </QueryView>
    </div>
  );
}

export function IntegrationsPage() {
  const q = useQuery({ queryKey: qk.providers, queryFn: providersApi.list });
  return (
    <div>
      <PageHeader title="Connected services" description="Food delivery and grocery providers." />
      <Alert variant="info" className="mb-4">
        Live ordering is not available yet. Providers marked Demo use sample data so you can try the flow safely.
      </Alert>
      <QueryView query={q} isEmpty={(d) => d.length === 0} empty={<p className="text-sm text-muted-foreground">No providers configured.</p>}>
        {(d) => (
          <ul className="space-y-3">
            {d.map((p) => (
              <li key={p.provider}>
                <Card className="p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold">{p.display_name}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {p.is_mock && <DemoBadge />}
                      <Badge variant={p.enabled ? 'default' : 'muted'}>{p.enabled ? 'Enabled' : 'Disabled'}</Badge>
                      <Badge variant="outline">{p.connected ? 'Connected' : 'Not connected'}</Badge>
                    </div>
                  </div>
                  <p className="mt-3 mb-1.5 text-xs font-medium text-muted-foreground">Capabilities</p>
                  <ul className="flex flex-wrap gap-1.5">
                    {Object.entries(p.capabilities).map(([k, v]) => (
                      <li key={k}>
                        <Badge variant={v ? 'default' : 'muted'}>
                          {v ? '✓' : '✗'} {label(k)}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </div>
  );
}

export function PrivacyPage() {
  const logout = useLogout();
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState('');
  const exp = useMutation({
    mutationFn: privacyApi.export,
    onSuccess: (data) => downloadJson(data, `nutrisync-export-${todayLocal()}.json`),
    onError: (e) => toast({ title: 'Export failed', description: errorMessage(e), variant: 'error' }),
  });
  const del = useMutation({
    mutationFn: privacyApi.deleteAccount,
    onSuccess: () => {
      toast({ title: 'Your account has been deleted' });
      logout();
    },
  });
  return (
    <div className="space-y-4">
      <PageHeader title="Account and privacy" />
      <Card>
        <CardHeader>
          <CardTitle>Export your data</CardTitle>
          <CardDescription>Download everything we store about you as a JSON file.</CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="outline" onClick={() => exp.mutate()} loading={exp.isPending}>
            <Download /> Download my data
          </Button>
        </CardContent>
      </Card>
      <Card className="border-destructive/40">
        <CardHeader>
          <CardTitle>Delete account</CardTitle>
          <CardDescription>
            Your account is deactivated immediately and your data is permanently purged within the retention period. This cannot be undone.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="destructive" onClick={() => setOpen(true)}>
            <Trash2 /> Delete my account
          </Button>
        </CardContent>
      </Card>
      <Dialog
        open={open}
        onOpenChange={(o) => {
          setOpen(o);
          if (!o) setTyped('');
        }}
      >
        <DialogContent title="Delete your account?" description="This permanently deletes your logs, profile and health data.">
          <div className="space-y-4">
            <Field label='Type "DELETE" to confirm'>
              {(ids) => <Input {...ids} value={typed} autoComplete="off" onChange={(e) => setTyped(e.target.value)} />}
            </Field>
            {del.isError && <Alert variant="danger">{errorMessage(del.error)}</Alert>}
            <Button variant="destructive" className="w-full" disabled={typed !== 'DELETE'} loading={del.isPending} onClick={() => del.mutate()}>
              Permanently delete account
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function AllergiesCard() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: qk.allergies, queryFn: profileApi.getAllergies });
  const [value, setValue] = useState<Allergy[] | null>(null);
  useEffect(() => {
    if (q.data) setValue(q.data);
  }, [q.data]);
  const save = useMutation({
    mutationFn: profileApi.putAllergies,
    onSuccess: (d) => {
      qc.setQueryData(qk.allergies, d ?? value);
      void invalidateAfterProfile(qc);
      toast({ title: 'Allergies saved', variant: 'success' });
    },
    onError: (e) => toast({ title: 'Could not save', description: errorMessage(e), variant: 'error' }),
  });
  return (
    <Card>
      <CardContent className="space-y-4 pt-5">
        {q.isPending && <ListSkeleton rows={1} />}
        {q.isError && <ErrorState error={q.error} onRetry={() => void q.refetch()} />}
        {value && (
          <>
            <AllergyPicker value={value} onChange={setValue} />
            <Button onClick={() => save.mutate(value)} loading={save.isPending}>
              Save allergies
            </Button>
          </>
        )}
      </CardContent>
    </Card>
  );
}

export function HealthSettingsPage() {
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: qk.health,
    queryFn: () =>
      profileApi.getHealth().catch((e: unknown) => {
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      }),
  });
  const form = useForm<HealthValues>({ resolver: zodResolver(healthSchema), defaultValues: HEALTH_DEFAULTS });
  useEffect(() => {
    if (q.data) {
      form.reset({
        consent: Boolean(q.data.consent_given_at),
        is_pregnant: Boolean(q.data.is_pregnant),
        eating_disorder_history: Boolean(q.data.eating_disorder_history),
        conditions: q.data.conditions ?? '',
        medications: q.data.medications ?? '',
        clinician_instructions: q.data.clinician_instructions ?? '',
      });
    }
  }, [q.data, form]);
  const save = useMutation({
    mutationFn: (v: HealthValues) =>
      profileApi.putHealth({
        consent: v.consent,
        is_pregnant: v.is_pregnant,
        eating_disorder_history: v.eating_disorder_history,
        conditions: v.conditions.trim() || null,
        medications: v.medications.trim() || null,
        clinician_instructions: v.clinician_instructions.trim() || null,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.health });
      void invalidateAfterProfile(qc);
      toast({ title: 'Health details saved', description: 'Your targets may have been updated.', variant: 'success' });
    },
  });
  const wipe = useMutation({
    mutationFn: profileApi.deleteHealth,
    onSuccess: () => {
      form.reset(HEALTH_DEFAULTS);
      qc.setQueryData(qk.health, null);
      void invalidateAfterProfile(qc);
      toast({ title: 'Health details deleted and consent withdrawn' });
    },
    onError: (e) => toast({ title: 'Could not delete', description: errorMessage(e), variant: 'error' }),
  });
  const { errors } = form.formState;

  return (
    <div className="space-y-4">
      <PageHeader title="Health and allergies" description="Used only to keep your targets and suggestions safe." />
      <AllergiesCard />
      <Card>
        <CardHeader>
          <CardTitle>Health details</CardTitle>
          <CardDescription>Encrypted, visible only to you, never sent to the assistant as text.</CardDescription>
        </CardHeader>
        <CardContent>
          {q.isPending && <ListSkeleton rows={2} />}
          {q.isError && <ErrorState error={q.error} onRetry={() => void q.refetch()} />}
          {!q.isPending && !q.isError && (
            <form noValidate className="space-y-4" onSubmit={form.handleSubmit((v) => save.mutate(v))}>
              {q.data?.requires_supervision && (
                <Alert variant="warning">Based on your details, your targets are set to maintenance. Please seek professional guidance.</Alert>
              )}
              {(['is_pregnant', 'eating_disorder_history'] as const).map((k) => (
                <Controller
                  key={k}
                  control={form.control}
                  name={k}
                  render={({ field }) => (
                    <div className="flex items-center gap-3">
                      <Checkbox id={`h-${k}`} checked={field.value} onCheckedChange={(v) => field.onChange(v === true)} />
                      <label htmlFor={`h-${k}`} className="text-sm">
                        {k === 'is_pregnant' ? 'I am pregnant or breastfeeding' : 'I have a history of disordered eating'}
                      </label>
                    </div>
                  )}
                />
              ))}
              <Field label="Medical conditions" optional>
                {(ids) => <Textarea {...ids} {...form.register('conditions')} />}
              </Field>
              <Field label="Medications" optional hint="Medication interaction checks are limited and not comprehensive.">
                {(ids) => <Textarea {...ids} {...form.register('medications')} />}
              </Field>
              <Field label="Clinician instructions" optional>
                {(ids) => <Textarea {...ids} {...form.register('clinician_instructions')} />}
              </Field>
              <Controller
                control={form.control}
                name="consent"
                render={({ field }) => (
                  <div className="flex items-start gap-3">
                    <Checkbox id="h-consent" checked={field.value} onCheckedChange={(v) => field.onChange(v === true)} className="mt-0.5" />
                    <label htmlFor="h-consent" className="text-sm">
                      I consent to storing and using this health information for my targets and safety checks.
                    </label>
                  </div>
                )}
              />
              {errors.consent && (
                <p role="alert" className="text-xs font-medium text-destructive">
                  {errors.consent.message}
                </p>
              )}
              {save.isError && <Alert variant="danger">{errorMessage(save.error)}</Alert>}
              <div className="flex flex-wrap gap-2">
                <Button type="submit" loading={save.isPending} disabled={!hasHealthData(form.watch())}>
                  Save health details
                </Button>
                <Button type="button" variant="outline" onClick={() => wipe.mutate()} loading={wipe.isPending} disabled={!q.data}>
                  <Trash2 /> Delete health data
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
