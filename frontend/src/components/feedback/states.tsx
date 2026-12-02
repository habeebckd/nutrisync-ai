import type { UseQueryResult } from '@tanstack/react-query';
import { AlertCircle, FlaskConical, HelpCircle, Inbox, RotateCw, X } from 'lucide-react';
import type * as React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { cn } from '@/lib/utils';
import { useUiStore } from '@/stores/ui';
import type { Confidence } from '@/types/api';

export function EmptyState({
  icon: Icon = Inbox,
  title,
  description,
  action,
  className,
}: {
  icon?: React.ComponentType<{ className?: string }>;
  title: string;
  description?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('flex flex-col items-center gap-3 rounded-card border border-dashed border-border px-6 py-10 text-center', className)}>
      <div className="rounded-full bg-accent p-3 text-accent-foreground">
        <Icon className="size-6" />
      </div>
      <div className="space-y-1">
        <p className="font-semibold">{title}</p>
        {description && <p className="mx-auto max-w-sm text-sm text-muted-foreground">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function ErrorState({
  error,
  onRetry,
  title = 'We could not load this',
  className,
}: {
  error: unknown;
  onRetry?: () => void;
  title?: string;
  className?: string;
}) {
  return (
    <div role="alert" className={cn('flex flex-col items-center gap-3 rounded-card border border-border bg-card px-6 py-8 text-center', className)}>
      <AlertCircle className="size-6 text-destructive" aria-hidden />
      <div className="space-y-1">
        <p className="font-semibold">{title}</p>
        <p className="text-sm text-muted-foreground">{errorMessage(error)}</p>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RotateCw /> Retry
        </Button>
      )}
    </div>
  );
}

export function ListSkeleton({ rows = 3, className }: { rows?: number; className?: string }) {
  return (
    <div className={cn('space-y-3', className)} role="status" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-20 w-full" />
      ))}
      <span className="sr-only">Loading…</span>
    </div>
  );
}

/**
 * Renders loading / error / empty / data states for a query consistently.
 */
export function QueryView<T>({
  query,
  skeleton,
  empty,
  isEmpty,
  children,
  errorTitle,
}: {
  query: UseQueryResult<T>;
  skeleton?: React.ReactNode;
  empty?: React.ReactNode;
  isEmpty?: (data: T) => boolean;
  children: (data: T) => React.ReactNode;
  errorTitle?: string;
}) {
  if (query.isPending) return <>{skeleton ?? <ListSkeleton />}</>;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} title={errorTitle} />;
  if (empty && isEmpty?.(query.data)) return <>{empty}</>;
  return <>{children(query.data)}</>;
}

export function DemoBadge({ className }: { className?: string }) {
  return (
    <Badge variant="info" className={className} title="Result from a demo provider, not live data">
      <FlaskConical aria-hidden /> Demo data
    </Badge>
  );
}

export function ConfidenceChip({ confidence, className }: { confidence: Confidence | null | undefined; className?: string }) {
  if (!confidence || confidence === 'unknown') {
    return (
      <Badge variant="muted" className={className} title="Nutrition data unknown">
        <HelpCircle aria-hidden /> Unknown
      </Badge>
    );
  }
  if (confidence === 'estimated') {
    return (
      <Badge variant="warning" className={className} title="Values are estimated">
        Estimated
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className={className} title={confidence === 'verified' ? 'Verified source' : 'Calculated from ingredients'}>
      {confidence === 'verified' ? 'Verified' : 'Calculated'}
    </Badge>
  );
}

export function Toaster() {
  const toasts = useUiStore((s) => s.toasts);
  const dismiss = useUiStore((s) => s.dismiss);
  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed inset-x-0 bottom-20 z-[60] flex flex-col items-center gap-2 px-4 md:bottom-6 md:items-end md:pr-6"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          role={t.variant === 'error' ? 'alert' : 'status'}
          className={cn(
            'pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border bg-card p-3.5 text-sm shadow-lg',
            t.variant === 'error' && 'border-destructive/40',
            t.variant === 'success' && 'border-brand-600/40',
          )}
        >
          <div className="flex-1">
            <p className="font-medium">{t.title}</p>
            {t.description && <p className="text-muted-foreground">{t.description}</p>}
          </div>
          <button aria-label="Dismiss" onClick={() => dismiss(t.id)} className="rounded p-0.5 text-muted-foreground hover:text-foreground">
            <X className="size-4" />
          </button>
        </div>
      ))}
    </div>
  );
}

export function FullPageSpinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex min-h-[60dvh] items-center justify-center">
      <div className="size-8 animate-spin rounded-full border-2 border-brand border-t-transparent" />
      <span className="sr-only">{label}</span>
    </div>
  );
}
