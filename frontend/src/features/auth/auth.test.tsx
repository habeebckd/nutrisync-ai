import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { useAuthStore } from '@/stores/auth';
import { API, server } from '@/test/server';
import { marker, renderRoute, testUser } from '@/test/utils';
import LoginPage from './LoginPage';
import { ForgotPasswordPage, ResetPasswordPage } from './PasswordResetPages';
import RegisterPage from './RegisterPage';
import { loginSchema, registerSchema, resetSchema, safeNext } from './schemas';

const tokens = { access_token: 'a1', refresh_token: 'r1', token_type: 'bearer', expires_in: 1800 };

describe('auth schemas', () => {
  it('requires a valid email and a password for login', () => {
    const r = loginSchema.safeParse({ email: 'nope', password: '' });
    expect(r.success).toBe(false);
    const msgs = r.error!.issues.map((i) => i.message);
    expect(msgs).toContain('Enter a valid email address');
    expect(msgs).toContain('Enter your password');
  });

  it('enforces the 10-character minimum and matching confirmation on register', () => {
    const base = { full_name: 'Asha', email: 'a@b.co', accept: true };
    expect(registerSchema.safeParse({ ...base, password: 'short', confirm_password: 'short' }).success).toBe(false);
    const mismatch = registerSchema.safeParse({ ...base, password: 'longenough1', confirm_password: 'longenough2' });
    expect(mismatch.success).toBe(false);
    expect(mismatch.error!.issues[0].path).toEqual(['confirm_password']);
    expect(registerSchema.safeParse({ ...base, password: 'longenough1', confirm_password: 'longenough1' }).success).toBe(true);
  });

  it('requires accepting the terms', () => {
    const r = registerSchema.safeParse({
      full_name: 'Asha',
      email: 'a@b.co',
      password: 'longenough1',
      confirm_password: 'longenough1',
      accept: false,
    });
    expect(r.success).toBe(false);
  });

  it('validates the reset form', () => {
    expect(resetSchema.safeParse({ new_password: '123456789', confirm_password: '123456789' }).success).toBe(false);
    expect(resetSchema.safeParse({ new_password: '1234567890', confirm_password: '1234567890' }).success).toBe(true);
  });

  it('only allows internal redirect targets', () => {
    expect(safeNext('/app/log', '/app')).toBe('/app/log');
    expect(safeNext(encodeURIComponent('/app/recipes?q=dal'), '/app')).toBe('/app/recipes?q=dal');
    expect(safeNext('https://evil.example', '/app')).toBe('/app');
    expect(safeNext('//evil.example', '/app')).toBe('/app');
    expect(safeNext(null, '/app')).toBe('/app');
  });
});

describe('LoginPage', () => {
  it('shows validation errors without calling the API', async () => {
    const { user } = renderRoute(<LoginPage />, { path: '/login' });
    await user.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByText('Enter your email')).toBeInTheDocument();
    expect(screen.getByText('Enter your password')).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true');
  });

  it('logs in, stores the session and goes to the dashboard', async () => {
    server.use(http.post(`${API}/auth/login`, () => HttpResponse.json({ ...tokens, user: testUser() })));
    const { user } = renderRoute(<LoginPage />, { path: '/login', extraRoutes: [marker('/app', 'Dashboard')] });
    await user.type(screen.getByLabelText('Email'), 'asha@example.com');
    await user.type(screen.getByLabelText('Password'), 'correct horse');
    await user.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByText('Dashboard')).toBeInTheDocument();
    expect(useAuthStore.getState().accessToken).toBe('a1');
    expect(useAuthStore.getState().user?.email).toBe('asha@example.com');
  });

  it('sends users who have not finished onboarding to the wizard', async () => {
    server.use(
      http.post(`${API}/auth/login`, () => HttpResponse.json({ ...tokens, user: testUser({ onboarding_completed: false }) })),
    );
    const { user } = renderRoute(<LoginPage />, { path: '/login', extraRoutes: [marker('/onboarding', 'Onboarding')] });
    await user.type(screen.getByLabelText('Email'), 'asha@example.com');
    await user.type(screen.getByLabelText('Password'), 'correct horse');
    await user.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByText('Onboarding')).toBeInTheDocument();
  });

  it('shows a neutral message for bad credentials', async () => {
    server.use(
      http.post(`${API}/auth/login`, () =>
        HttpResponse.json({ error: { code: 'UNAUTHORIZED', message: 'Invalid credentials', details: null } }, { status: 401 }),
      ),
    );
    const { user } = renderRoute(<LoginPage />, { path: '/login' });
    await user.type(screen.getByLabelText('Email'), 'asha@example.com');
    await user.type(screen.getByLabelText('Password'), 'wrong');
    await user.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByText(/did not match/i)).toBeInTheDocument();
    expect(useAuthStore.getState().accessToken).toBeNull();
  });
});

describe('RegisterPage', () => {
  it('validates the password length and confirmation', async () => {
    const { user } = renderRoute(<RegisterPage />, { path: '/register' });
    await user.type(screen.getByLabelText('Your name'), 'Asha');
    await user.type(screen.getByLabelText('Email'), 'asha@example.com');
    await user.type(screen.getByLabelText('Password'), 'short');
    await user.type(screen.getByLabelText('Confirm password'), 'different');
    await user.click(screen.getByRole('button', { name: 'Create account' }));
    expect(await screen.findByText('Use at least 10 characters')).toBeInTheDocument();
    expect(screen.getByText('Passwords do not match')).toBeInTheDocument();
    expect(screen.getByText('Please accept to continue')).toBeInTheDocument();
  });

  it('registers with the contract body and moves to onboarding', async () => {
    let body: unknown;
    server.use(
      http.post(`${API}/auth/register`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ ...tokens, user: testUser({ onboarding_completed: false }) }, { status: 201 });
      }),
    );
    const { user } = renderRoute(<RegisterPage />, { path: '/register', extraRoutes: [marker('/onboarding', 'Onboarding')] });
    await user.type(screen.getByLabelText('Your name'), 'Asha Rao');
    await user.type(screen.getByLabelText('Email'), 'asha@example.com');
    await user.type(screen.getByLabelText('Password'), 'a-long-password');
    await user.type(screen.getByLabelText('Confirm password'), 'a-long-password');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: 'Create account' }));
    expect(await screen.findByText('Onboarding')).toBeInTheDocument();
    expect(body).toEqual({ full_name: 'Asha Rao', email: 'asha@example.com', password: 'a-long-password' });
  });

  it('explains a duplicate email', async () => {
    server.use(
      http.post(`${API}/auth/register`, () =>
        HttpResponse.json({ error: { code: 'CONFLICT', message: 'Email exists', details: null } }, { status: 409 }),
      ),
    );
    const { user } = renderRoute(<RegisterPage />, { path: '/register' });
    await user.type(screen.getByLabelText('Your name'), 'Asha Rao');
    await user.type(screen.getByLabelText('Email'), 'asha@example.com');
    await user.type(screen.getByLabelText('Password'), 'a-long-password');
    await user.type(screen.getByLabelText('Confirm password'), 'a-long-password');
    await user.click(screen.getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: 'Create account' }));
    expect(await screen.findByText(/already exists/i)).toBeInTheDocument();
  });
});

describe('Password recovery', () => {
  it('always shows the same confirmation after requesting a reset', async () => {
    let body: unknown;
    server.use(
      http.post(`${API}/auth/password-reset/request`, async ({ request }) => {
        body = await request.json();
        return new HttpResponse(null, { status: 202 });
      }),
    );
    const { user } = renderRoute(<ForgotPasswordPage />, { path: '/forgot-password' });
    await user.type(screen.getByLabelText('Email'), 'asha@example.com');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));
    expect(await screen.findByText(/if an account exists/i)).toBeInTheDocument();
    expect(body).toEqual({ email: 'asha@example.com' });
  });

  it('asks for a new link when the token is missing', () => {
    renderRoute(<ResetPasswordPage />, { path: '/reset-password' });
    expect(screen.getByText(/reset link is incomplete/i)).toBeInTheDocument();
  });

  it('confirms the reset with the token from the URL', async () => {
    let body: unknown;
    server.use(
      http.post(`${API}/auth/password-reset/confirm`, async ({ request }) => {
        body = await request.json();
        return new HttpResponse(null, { status: 204 });
      }),
    );
    const { user } = renderRoute(<ResetPasswordPage />, { path: '/reset-password', initialEntry: '/reset-password?token=tok123' });
    await user.type(screen.getByLabelText('New password'), 'brand-new-pass');
    await user.type(screen.getByLabelText('Confirm new password'), 'brand-new-pass');
    await user.click(screen.getByRole('button', { name: 'Update password' }));
    await waitFor(() => expect(screen.getByText('Password updated')).toBeInTheDocument());
    expect(body).toEqual({ token: 'tok123', new_password: 'brand-new-pass' });
  });
});
