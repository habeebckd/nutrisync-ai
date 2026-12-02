import type * as React from 'react';
import { lazy, Suspense, type ReactNode } from 'react';
import { createBrowserRouter, type RouteObject } from 'react-router';
import { FullPageSpinner } from '@/components/feedback/states';
import { AppShell } from '@/components/layout/AppShell';
import LoginPage from '@/features/auth/LoginPage';
import { ForgotPasswordPage, ResetPasswordPage } from '@/features/auth/PasswordResetPages';
import RegisterPage from '@/features/auth/RegisterPage';
import LandingPage from '@/features/landing/LandingPage';
import NotFoundPage, { ComingSoonPage } from '@/features/misc/NotFoundPage';
import { PublicOnly, RequireAuth, RequireOnboarded, RequireRole } from './guards';

const OnboardingPage = lazy(() => import('@/features/onboarding/OnboardingPage'));
const TargetsRevealPage = lazy(() => import('@/features/onboarding/TargetsRevealPage'));
const DashboardPage = lazy(() => import('@/features/dashboard/DashboardPage'));
const AssistantPage = lazy(() => import('@/features/assistant/AssistantPage'));
const AdminPage = lazy(() => import('@/features/admin/AdminPage'));

/** Lazy-load a named export from a feature module. */
function named<M extends Record<string, unknown>>(loader: () => Promise<M>, key: keyof M) {
  return lazy(async () => ({ default: (await loader())[key] as React.ComponentType }));
}
const foods = () => import('@/features/foods/pages');
const logs = () => import('@/features/log/pages');
const barcode = () => import('@/features/log/BarcodeLogPage');
const tracking = () => import('@/features/tracking/pages');
const kitchen = () => import('@/features/kitchen/pages');
const orders = () => import('@/features/orders/pages');
const settings = () => import('@/features/settings/pages');

const DiscoverPage = named(foods, 'DiscoverPage');
const FoodDetailPage = named(foods, 'FoodDetailPage');
const RecommendationsPage = named(foods, 'RecommendationsPage');
const ManualLogPage = named(logs, 'ManualLogPage');
const TextLogPage = named(logs, 'TextLogPage');
const PhotoLogPage = named(() => import('@/features/log/PhotoLogPage'), 'PhotoLogPage');
const HistoryPage = named(tracking, 'HistoryPage');
const DailyReportPage = named(tracking, 'DailyReportPage');
const AnalyticsPage = named(tracking, 'AnalyticsPage');
const WaterPage = named(tracking, 'WaterPage');
const BodyPage = named(tracking, 'BodyPage');
const RecipesPage = named(kitchen, 'RecipesPage');
const RecipeDetailPage = named(kitchen, 'RecipeDetailPage');
const PantryPage = named(kitchen, 'PantryPage');
const GroceryPage = named(kitchen, 'GroceryPage');
const PlannerPage = named(kitchen, 'PlannerPage');
const OrdersPage = named(orders, 'OrdersPage');
const OrderReviewPage = named(orders, 'OrderReviewPage');
const ProfilePage = named(settings, 'ProfilePage');
const BarcodeLogPage = named(barcode, 'BarcodeLogPage');
const NotificationsPage = named(settings, 'NotificationsPage');
const IntegrationsPage = named(settings, 'IntegrationsPage');
const PrivacyPage = named(settings, 'PrivacyPage');
const HealthSettingsPage = named(settings, 'HealthSettingsPage');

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
              { index: true, element: s(<DashboardPage />) },
              { path: 'discover', element: s(<DiscoverPage />) },
              { path: 'foods/:id', element: s(<FoodDetailPage />) },
              { path: 'recommendations', element: s(<RecommendationsPage />) },
              { path: 'log', element: s(<ManualLogPage />) },
              { path: 'log/text', element: s(<TextLogPage />) },
              { path: 'log/barcode', element: s(<BarcodeLogPage />) },
              { path: 'log/photo', element: s(<PhotoLogPage />) },
              { path: 'history', element: s(<HistoryPage />) },
              { path: 'report', element: s(<DailyReportPage />) },
              { path: 'analytics', element: s(<AnalyticsPage />) },
              { path: 'water', element: s(<WaterPage />) },
              { path: 'body', element: s(<BodyPage />) },
              { path: 'recipes', element: s(<RecipesPage />) },
              { path: 'recipes/:id', element: s(<RecipeDetailPage />) },
              { path: 'pantry', element: s(<PantryPage />) },
              { path: 'grocery', element: s(<GroceryPage />) },
              { path: 'planner', element: s(<PlannerPage />) },
              { path: 'orders', element: s(<OrdersPage />) },
              { path: 'orders/review', element: s(<OrderReviewPage />) },
              { path: 'ai', element: s(<AssistantPage />) },
              { path: 'profile', element: s(<ProfilePage />) },
              { path: 'settings', element: s(<ProfilePage />) },
              { path: 'settings/health', element: s(<HealthSettingsPage />) },
              { path: 'settings/notifications', element: s(<NotificationsPage />) },
              { path: 'settings/integrations', element: s(<IntegrationsPage />) },
              { path: 'settings/privacy', element: s(<PrivacyPage />) },
              {
                element: <RequireRole roles={['admin', 'clinical_reviewer']} />,
                children: [{ path: 'admin', element: s(<AdminPage />) }],
              },
              { path: '*', element: <ComingSoonPage title="Page not found" /> },
            ],
          },
        ],
      },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
];

export const createRouter = () => createBrowserRouter(routes);
