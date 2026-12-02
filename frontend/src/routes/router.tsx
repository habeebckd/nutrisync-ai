import { lazy, Suspense, type ReactNode } from 'react';
import { createBrowserRouter, type RouteObject } from 'react-router';
import { FullPageSpinner } from '@/components/feedback/states';
import { AppShell } from '@/components/layout/AppShell';
import LoginPage from '@/features/auth/LoginPage';
import { ForgotPasswordPage, ResetPasswordPage } from '@/features/auth/PasswordResetPages';
import RegisterPage from '@/features/auth/RegisterPage';
import LandingPage from '@/features/landing/LandingPage';
import NotFoundPage, { ComingSoonPage } from '@/features/misc/NotFoundPage';
import { PublicOnly, RequireAuth, RequireOnboarded } from './guards';

const OnboardingPage = lazy(() => import('@/features/onboarding/OnboardingPage'));
const TargetsRevealPage = lazy(() => import('@/features/onboarding/TargetsRevealPage'));
const HomePlaceholder = lazy(() => import('@/features/dashboard/HomePlaceholder'));

const s = (el: ReactNode) => <Suspense fallback={<FullPageSpinner />}>{el}</Suspense>;

export const routes: RouteObject[] = [
  { path: '/', element: <LandingPage /> },
  {
    element: <PublicOnly />,
    children: [
      { path: '/login', element: <LoginPage /> },
      { path: '/register', element: <RegisterPage /> },
    ],
  },
  { path: '/forgot-password', element: <ForgotPasswordPage /> },
  { path: '/reset-password', element: <ResetPasswordPage /> },
  {
    element: <RequireAuth />,
    children: [
      { path: '/onboarding', element: s(<OnboardingPage />) },
      { path: '/onboarding/targets', element: s(<TargetsRevealPage />) },
      {
        element: <RequireOnboarded />,
        children: [
          {
            path: '/app',
            element: <AppShell />,
            children: [
              { index: true, element: s(<HomePlaceholder />) },
              { path: '*', element: <ComingSoonPage title="Coming soon" /> },
            ],
          },
        ],
      },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
];

export const createRouter = () => createBrowserRouter(routes);
