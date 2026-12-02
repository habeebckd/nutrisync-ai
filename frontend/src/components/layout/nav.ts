import {
  BarChart3,
  Bot,
  CalendarDays,
  ChefHat,
  Compass,
  Home,
  type LucideIcon,
  Package,
  PlusCircle,
  Settings,
  ShieldCheck,
  ShoppingBasket,
  ShoppingCart,
  User,
} from 'lucide-react';
import type { Role } from '@/types/api';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  roles?: Role[];
}

/** Mobile bottom nav: Home · Discover · Log · AI · Profile */
export const primaryNav: NavItem[] = [
  { to: '/app', label: 'Home', icon: Home, end: true },
  { to: '/app/discover', label: 'Discover', icon: Compass },
  { to: '/app/log', label: 'Log', icon: PlusCircle },
  { to: '/app/ai', label: 'AI', icon: Bot },
  { to: '/app/profile', label: 'Profile', icon: User },
];

/** Extra desktop sidebar entries. */
export const secondaryNav: NavItem[] = [
  { to: '/app/recipes', label: 'Recipes', icon: ChefHat },
  { to: '/app/pantry', label: 'Pantry', icon: Package },
  { to: '/app/grocery', label: 'Grocery', icon: ShoppingBasket },
  { to: '/app/planner', label: 'Planner', icon: CalendarDays },
  { to: '/app/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/app/orders', label: 'Orders', icon: ShoppingCart },
  { to: '/app/settings', label: 'Settings', icon: Settings },
  { to: '/app/admin', label: 'Admin', icon: ShieldCheck, roles: ['admin', 'clinical_reviewer'] },
];
