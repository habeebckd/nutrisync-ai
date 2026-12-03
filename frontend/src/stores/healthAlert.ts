import { create } from 'zustand';
import type { FoodLog } from '@/types/api';

type Item = { name: string; alerts: NonNullable<FoodLog['health_alerts']> };

export const useHealthAlert = create<{ items: Item[] }>()(() => ({ items: [] }));

/** Call with food that was just logged. Several foods logged together share one alert. */
export function noteHealth(log: FoodLog) {
  const alerts = log.health_alerts ?? [];
  if (alerts.length === 0) return;
  useHealthAlert.setState((s) => ({ items: [...s.items, { name: log.name ?? log.custom_name ?? 'This food', alerts }] }));
}

export const clearHealth = () => useHealthAlert.setState({ items: [] });
