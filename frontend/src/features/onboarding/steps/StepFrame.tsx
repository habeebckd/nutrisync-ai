import { ArrowLeft } from 'lucide-react';
import type * as React from 'react';
import { Button } from '@/components/ui/button';
import { Alert } from '@/components/ui/misc';
import type { Profile } from '@/types/api';

export interface StepProps {
  profile: Profile;
  saving: boolean;
  error: string | null;
  onBack?: () => void;
}

export function StepFrame({
  title,
  description,
  children,
  onSubmit,
  onBack,
  saving,
  error,
  submitLabel = 'Continue',
  secondary,
}: {
  title: string;
  description?: React.ReactNode;
  children: React.ReactNode;
  onSubmit: React.FormEventHandler<HTMLFormElement>;
  onBack?: () => void;
  saving: boolean;
  error: string | null;
  submitLabel?: string;
  secondary?: React.ReactNode;
}) {
  return (
    <form noValidate onSubmit={onSubmit} className="space-y-6">
      <div className="space-y-1.5">
        <h1 tabIndex={-1} className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>
      {error && <Alert variant="danger">{error}</Alert>}
      <div className="space-y-5">{children}</div>
      <div className="flex flex-col-reverse gap-2 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
        {onBack ? (
          <Button variant="ghost" onClick={onBack} disabled={saving}>
            <ArrowLeft /> Back
          </Button>
        ) : (
          <span />
        )}
        <div className="flex flex-col-reverse gap-2 sm:flex-row">
          {secondary}
          <Button type="submit" loading={saving}>
            {submitLabel}
          </Button>
        </div>
      </div>
    </form>
  );
}
