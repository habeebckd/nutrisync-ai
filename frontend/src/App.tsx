import { QueryClientProvider } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { RouterProvider } from 'react-router';
import { config } from '@/config';
import { createQueryClient } from '@/lib/queryClient';
import { createRouter } from '@/routes/router';
import { applyTheme, useThemeStore } from '@/stores/theme';

function useThemeSync() {
  const theme = useThemeStore((s) => s.theme);
  useEffect(() => {
    applyTheme(theme);
    if (theme !== 'system' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = () => applyTheme('system');
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, [theme]);
}

export default function App() {
  const [queryClient] = useState(createQueryClient);
  const [router] = useState(createRouter);
  useThemeSync();
  useEffect(() => {
    document.title = config.brandName;
  }, []);
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}
