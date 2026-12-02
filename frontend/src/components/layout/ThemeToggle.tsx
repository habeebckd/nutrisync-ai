import { Monitor, Moon, Sun } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { type ThemePreference, useThemeStore } from '@/stores/theme';

const order: ThemePreference[] = ['light', 'dark', 'system'];
const meta = {
  light: { Icon: Sun, label: 'Light' },
  dark: { Icon: Moon, label: 'Dark' },
  system: { Icon: Monitor, label: 'System' },
} as const;

/** Cycles light → dark → system. Preference is persisted. */
export function ThemeToggle({ className, showLabel = false }: { className?: string; showLabel?: boolean }) {
  const theme = useThemeStore((s) => s.theme);
  const setTheme = useThemeStore((s) => s.setTheme);
  const next = order[(order.indexOf(theme) + 1) % order.length];
  const { Icon, label } = meta[theme];
  return (
    <Button
      variant="ghost"
      size={showLabel ? 'sm' : 'icon'}
      className={cn(className)}
      onClick={() => setTheme(next)}
      aria-label={`Theme: ${label}. Switch to ${meta[next].label}`}
      title={`Theme: ${label}`}
    >
      <Icon aria-hidden />
      {showLabel && <span>{label} theme</span>}
    </Button>
  );
}
