import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { CheckCircle2, MailCheck } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { Link, useSearchParams } from 'react-router';
import { Button } from '@/components/ui/button';
import { Field } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Alert } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { authApi } from '@/lib/api/endpoints';
import { AuthLayout } from './AuthLayout';
import { type ForgotValues, forgotSchema, PASSWORD_MIN, type ResetValues, resetSchema } from './schemas';

export function ForgotPasswordPage() {
  const mutation = useMutation({ mutationFn: (email: string) => authApi.requestPasswordReset(email) });
  const form = useForm<ForgotValues>({ resolver: zodResolver(forgotSchema), defaultValues: { email: '' } });

  if (mutation.isSuccess) {
    return (
      <AuthLayout title="Check your email" footer={<Link to="/login" className="font-medium text-primary hover:underline">Back to log in</Link>}>
        <div className="flex flex-col items-center gap-3 text-center">
          <MailCheck className="size-10 text-brand" aria-hidden />
          <p className="text-sm text-muted-foreground" role="status">
            If an account exists for that email, we have sent a link to reset your password. The link expires soon, so use it
            shortly.
          </p>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Reset your password"
      description="Enter your email and we will send you a reset link."
      footer={<Link to="/login" className="font-medium text-primary hover:underline">Back to log in</Link>}
    >
      <form noValidate className="space-y-4" onSubmit={form.handleSubmit((v) => mutation.mutate(v.email))}>
        {mutation.isError && <Alert variant="danger">{errorMessage(mutation.error)}</Alert>}
        <Field label="Email" error={form.formState.errors.email?.message}>
          {(ids) => <Input {...ids} type="email" autoComplete="email" {...form.register('email')} />}
        </Field>
        <Button type="submit" className="w-full" loading={mutation.isPending}>
          Send reset link
        </Button>
      </form>
    </AuthLayout>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get('token') ?? '';
  const mutation = useMutation({
    mutationFn: (new_password: string) => authApi.confirmPasswordReset({ token, new_password }),
  });
  const form = useForm<ResetValues>({
    resolver: zodResolver(resetSchema),
    defaultValues: { new_password: '', confirm_password: '' },
  });
  const { errors } = form.formState;

  if (!token) {
    return (
      <AuthLayout title="Reset link missing">
        <Alert variant="warning">This reset link is incomplete. Please request a new one.</Alert>
        <Button asChild className="mt-4 w-full">
          <Link to="/forgot-password">Request a new link</Link>
        </Button>
      </AuthLayout>
    );
  }

  if (mutation.isSuccess) {
    return (
      <AuthLayout title="Password updated">
        <div className="flex flex-col items-center gap-3 text-center" role="status">
          <CheckCircle2 className="size-10 text-brand" aria-hidden />
          <p className="text-sm text-muted-foreground">You can now log in with your new password.</p>
          <Button asChild className="w-full">
            <Link to="/login">Log in</Link>
          </Button>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Choose a new password">
      <form noValidate className="space-y-4" onSubmit={form.handleSubmit((v) => mutation.mutate(v.new_password))}>
        {mutation.isError && (
          <Alert variant="danger">
            {errorMessage(mutation.error)}{' '}
            <Link to="/forgot-password" className="underline">
              Request a new link
            </Link>
          </Alert>
        )}
        <Field label="New password" error={errors.new_password?.message} hint={`At least ${PASSWORD_MIN} characters.`}>
          {(ids) => <Input {...ids} type="password" autoComplete="new-password" {...form.register('new_password')} />}
        </Field>
        <Field label="Confirm new password" error={errors.confirm_password?.message}>
          {(ids) => <Input {...ids} type="password" autoComplete="new-password" {...form.register('confirm_password')} />}
        </Field>
        <Button type="submit" className="w-full" loading={mutation.isPending}>
          Update password
        </Button>
      </form>
    </AuthLayout>
  );
}
