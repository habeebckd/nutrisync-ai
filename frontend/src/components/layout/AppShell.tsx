import { LogOut } from 'lucide-react';
import { NavLink, Outlet } from 'react-router';
import { Toaster } from '@/components/feedback/states';
import { Button } from '@/components/ui/button';
import { useLogout } from '@/features/auth/hooks';
import { AllergyConfirmDialog } from '@/features/log/AllergyConfirmDialog';
import { HealthAlertDialog } from '@/features/log/HealthAlertDialog';
import { Reminders } from '@/features/reminders/Reminders';
import { cn } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';
import { BrandLogo } from './BrandLogo';
import { type NavItem, primaryNav, secondaryNav } from './nav';
import { ThemeToggle } from './ThemeToggle';

function SidebarLink({ item }: { item: NavItem }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      end={item.end}
      className={({ isActive }) =>
        cn(
          'flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground',
          isActive && 'bg-accent text-accent-foreground hover:bg-accent',
        )
      }
    >
      <Icon className="size-4.5" aria-hidden />
      {item.label}
    </NavLink>
  );
}

export function AppShell() {
  const user = useAuthStore((s) => s.user);
  const logout = useLogout();
  const visibleSecondary = secondaryNav.filter((i) => !i.roles || (user && i.roles.includes(user.role)));

  return (
    <div className="min-h-dvh md:flex">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[70] focus:rounded-lg focus:bg-card focus:px-3 focus:py-2 focus:shadow"
      >
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col border-r border-border bg-card/60 px-3 py-4 backdrop-blur md:flex">
        <BrandLogo to="/app" className="px-2" />
        <nav aria-label="Main" className="mt-6 flex flex-1 flex-col gap-1 overflow-y-auto">
          {primaryNav.map((item) => (
            <SidebarLink key={item.to} item={item} />
          ))}
          <div className="my-3 border-t border-border" />
          {visibleSecondary.map((item) => (
            <SidebarLink key={item.to} item={item} />
          ))}
        </nav>
        <div className="mt-3 flex items-center justify-between gap-2 border-t border-border pt-3">
          <div className="min-w-0 px-2">
            <p className="truncate text-sm font-medium">{user?.full_name}</p>
            <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
          </div>
          <div className="flex">
            <ThemeToggle />
            <Button variant="ghost" size="icon" onClick={logout} aria-label="Log out" title="Log out">
              <LogOut />
            </Button>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile top bar */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-background/85 px-4 backdrop-blur md:hidden">
          <BrandLogo to="/app" />
          <ThemeToggle />
        </header>

        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-5xl flex-1 px-4 pt-5 pb-28 focus:outline-none md:px-8 md:pt-8 md:pb-12">
          <Reminders />
          <Outlet />
        </main>
      </div>

      {/* Mobile bottom nav */}
      <nav
        aria-label="Primary"
        className="pb-safe fixed inset-x-0 bottom-0 z-40 border-t border-border bg-card/95 backdrop-blur md:hidden"
      >
        <ul className="mx-auto grid max-w-md grid-cols-5">
          {primaryNav.map((item) => {
            const Icon = item.icon;
            return (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    cn(
                      'flex h-16 flex-col items-center justify-center gap-1 text-[11px] font-medium text-muted-foreground',
                      isActive && 'text-primary',
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      <span className={cn('grid h-7 w-12 place-items-center rounded-full transition-colors', isActive && 'bg-accent')}>
                        <Icon className="size-5" aria-hidden />
                      </span>
                      {item.label}
                    </>
                  )}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>
      <Toaster />
      <AllergyConfirmDialog />
      <HealthAlertDialog />
    </div>
  );
}
