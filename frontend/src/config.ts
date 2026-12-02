const rawBase = import.meta.env.VITE_API_BASE_URL;

export const config = {
  apiBaseUrl: (rawBase && rawBase.trim() ? rawBase.trim() : 'http://localhost:8000/api/v1').replace(/\/+$/, ''),
  brandName: (import.meta.env.VITE_BRAND_NAME ?? '').trim() || 'NutriSync AI',
} as const;
