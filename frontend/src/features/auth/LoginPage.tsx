import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { Button } from '@/components/ui/button';
import { Field } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Alert } from '@/components/ui/misc';
import { ApiError, errorMessage } from '@/lib/api/client';
import { AuthLayout } from './AuthLayout';
import { useLogin } from './hooks';
import { type LoginValues, loginSchema, safeNext } from './schemas';

export default function LoginPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const login = useLogin();
  const form = useForm<LoginValues>({ resolver: zodResolver(loginSchema), defaultValues: { email: '', password: '' } });
  const { errors } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      const res = await login.mutateAsync(values);
      navigate(res.user.onboarding_completed ? safeNext(params.get('next'), '/app') : '/onboarding', { replace: true });
    } catch {
      /* rendered below */
    }
  });

  const err = login.error;
  const message =
    err instanceof ApiError && err.status === 401 ? 'That email and password combination did not match.' : err ? errorMessage(err) : null;

  return (
    <AuthLayout
      title="Welcome back"
      description="Log in to see what to eat next."
      footer={
        <>
          New here?{' '}
          <Link to="/register" className="font-medium text-primary hover:underline">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {message && <Alert variant="danger">{message}</Alert>}
        <Field label="Email" error={errors.email?.message}>
          {(ids) => <Input {...ids} type="email" autoComplete="email" inputMode="email" {...form.register('email')} />}
        </Field>
        <Field label="Password" error={errors.password?.message}>
          {(ids) => <Input {...ids} type="password" autoComplete="current-password" {...form.register('password')} />}
        </Field>
        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-sm font-medium text-primary hover:underline">
            Forgot password?
          </Link>
        </div>
        <Button type="submit" className="w-full" loading={login.isPending}>
          Log in
        </Button>
      </form>
    </AuthLayout>
  );
}
