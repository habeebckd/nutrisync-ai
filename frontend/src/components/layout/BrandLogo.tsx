import { Leaf } from 'lucide-react';
import { Link } from 'react-router';
import { config } from '@/config';
import { cn } from '@/lib/utils';

export function BrandLogo({ to = '/', className }: { to?: string; className?: string }) {
  return (
    <Link to={to} className={cn('inline-flex items-center gap-2 rounded-lg font-semibold tracking-tight', className)}>
      <span className="grid size-8 place-items-center rounded-xl bg-primary text-primary-foreground shadow-sm">
        <Leaf className="size-4" aria-hidden />
      </span>
      <span>{config.brandName}</span>
    </Link>
  );
}
