import { Navigate, Outlet, useLocation } from 'react-router';
import { EmptyState, ErrorState, FullPageSpinner } from '@/components/feedback/states';
import { useMe } from '@/features/auth/hooks';
import { ApiError } from '@/lib/api/client';
import { useAuthStore } from '@/stores/auth';
import type { Role } from '@/types/api';
import { ShieldAlert } from 'lucide-react';

/** Requires a session; verifies it with /auth/me (refreshing the token if needed). */
export function RequireAuth() {
  const location = useLocation();
  const hasTokens = useAuthStore((s) => Boolean(s.accessToken || s.refreshToken));
  const cachedUser = useAuthStore((s) => s.user);
  const me = useMe(hasTokens);

  if (!hasTokens) {
    const next = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  if (me.isPending && !cachedUser) return <FullPageSpinner label="Checking your session" />;
  if (me.isError && !cachedUser) {
    if (me.error instanceof ApiError && me.error.status === 401) return <Navigate to="/login" replace />;
    return (
      <div className="mx-auto max-w-md p-6">
        <ErrorState error={me.error} onRetry={() => void me.refetch()} />
      </div>
    );
  }
  return <Outlet />;
}

/** Sends users who have not finished onboarding to the wizard. */
export function RequireOnboarded() {
  const user = useAuthStore((s) => s.user);
  if (user && !user.onboarding_completed) return <Navigate to="/onboarding" replace />;
  return <Outlet />;
}

export function RequireRole({ roles }: { roles: Role[] }) {
  const user = useAuthStore((s) => s.user);
  if (!user || !roles.includes(user.role)) {
    return (
      <EmptyState
        icon={ShieldAlert}
        title="You do not have access to this area"
        description="This section is limited to administrators and clinical reviewers."
      />
    );
  }
  return <Outlet />;
}

/** Login/register pages: signed-in users go straight to the app. */
export function PublicOnly() {
  const hasTokens = useAuthStore((s) => Boolean(s.accessToken || s.refreshToken));
  const user = useAuthStore((s) => s.user);
  if (hasTokens && user) return <Navigate to={user.onboarding_completed ? '/app' : '/onboarding'} replace />;
  return <Outlet />;
}
