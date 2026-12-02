import { Camera, MessageSquareText, ScanBarcode, Search } from 'lucide-react';
import { NavLink } from 'react-router';
import { cn } from '@/lib/utils';

export function LogNav() {
  const items = [
    { to: '/app/log', label: 'Search', icon: Search, end: true },
    { to: '/app/log/text', label: 'Type it', icon: MessageSquareText },
    { to: '/app/log/photo', label: 'Photo', icon: Camera },
    { to: '/app/log/barcode', label: 'Barcode', icon: ScanBarcode },
  ];
  return (
    <nav aria-label="Logging method" className="mb-5 inline-flex rounded-full bg-muted p-1">
      {items.map(({ to, label: l, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            cn(
              'inline-flex h-8 items-center gap-1.5 rounded-full px-3.5 text-sm font-medium text-muted-foreground',
              isActive && 'bg-card text-foreground shadow-sm',
            )
          }
        >
          <Icon className="size-4" aria-hidden /> {l}
        </NavLink>
      ))}
    </nav>
  );
}
