import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, useForm } from 'react-hook-form';
import { Link, useNavigate } from 'react-router';
import { Button } from '@/components/ui/button';
import { Field } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Alert, Checkbox } from '@/components/ui/misc';
import { ApiError, errorMessage } from '@/lib/api/client';
import { AuthLayout } from './AuthLayout';
import { useRegister } from './hooks';
import { PASSWORD_MIN, type RegisterValues, registerSchema } from './schemas';

export default function RegisterPage() {
  const navigate = useNavigate();
  const register = useRegister();
  const form = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { full_name: '', email: '', password: '', confirm_password: '', accept: false },
  });
  const { errors } = form.formState;

  const onSubmit = form.handleSubmit(async ({ full_name, email, password }) => {
    try {
      await register.mutateAsync({ full_name, email, password });
      navigate('/onboarding', { replace: true });
    } catch (e) {
      if (e instanceof ApiError) {
        for (const [field, msg] of Object.entries(e.fieldErrors())) {
          if (field === 'email' || field === 'password' || field === 'full_name') form.setError(field, { message: msg });
        }
      }
    }
  });

  const err = register.error;
  const message =
    err instanceof ApiError && err.code === 'CONFLICT'
      ? 'An account with this email already exists. Try logging in instead.'
      : err
        ? errorMessage(err)
        : null;

  return (
    <AuthLayout
      title="Create your account"
      description="Takes about 3 minutes, including setting up your targets."
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-primary hover:underline">
            Log in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {message && <Alert variant="danger">{message}</Alert>}
        <Field label="Your name" error={errors.full_name?.message}>
          {(ids) => <Input {...ids} autoComplete="name" {...form.register('full_name')} />}
        </Field>
        <Field label="Email" error={errors.email?.message}>
          {(ids) => <Input {...ids} type="email" autoComplete="email" inputMode="email" {...form.register('email')} />}
        </Field>
        <Field label="Password" error={errors.password?.message} hint={`At least ${PASSWORD_MIN} characters.`}>
          {(ids) => <Input {...ids} type="password" autoComplete="new-password" {...form.register('password')} />}
        </Field>
        <Field label="Confirm password" error={errors.confirm_password?.message}>
          {(ids) => <Input {...ids} type="password" autoComplete="new-password" {...form.register('confirm_password')} />}
        </Field>
        <div className="space-y-1">
          <div className="flex items-start gap-3">
            <Controller
              control={form.control}
              name="accept"
              render={({ field }) => (
                <Checkbox
                  id="accept"
                  checked={field.value}
                  onCheckedChange={(v) => field.onChange(v === true)}
                  aria-invalid={errors.accept ? true : undefined}
                  className="mt-0.5"
                />
              )}
            />
            <label htmlFor="accept" className="text-sm leading-snug text-muted-foreground">
              I understand this is a wellness tool, not medical advice, and I agree to the terms and privacy policy.
            </label>
          </div>
          {errors.accept && (
            <p role="alert" className="text-xs font-medium text-destructive">
              {errors.accept.message}
            </p>
          )}
        </div>
        <Button type="submit" className="w-full" loading={register.isPending}>
          Create account
        </Button>
      </form>
    </AuthLayout>
  );
}
