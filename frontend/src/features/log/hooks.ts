import { useMutation, useQueryClient } from '@tanstack/react-query';
import { errorMessage } from '@/lib/api/client';
import { logsApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog } from '@/lib/api/queryKeys';
import { toast } from '@/stores/ui';
import type { CreateFoodLogRequest, UpdateFoodLogRequest } from '@/types/api';

/** All food-log writes invalidate ledger, logs and recommendations. */
export function useCreateLog(opts: { silent?: boolean } = {}) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateFoodLogRequest) => logsApi.create(body),
    onSuccess: () => {
      void invalidateAfterFoodLog(qc);
      if (!opts.silent) toast({ title: 'Logged', description: 'Your day has been updated.', variant: 'success' });
    },
    onError: (e) => toast({ title: 'Could not log this', description: errorMessage(e), variant: 'error' }),
  });
}

export function useUpdateLog() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: UpdateFoodLogRequest }) => logsApi.update(id, body),
    onSuccess: () => void invalidateAfterFoodLog(qc),
    onError: (e) => toast({ title: 'Could not save changes', description: errorMessage(e), variant: 'error' }),
  });
}

export function useDeleteLog() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => logsApi.remove(id),
    onSuccess: () => {
      void invalidateAfterFoodLog(qc);
      toast({ title: 'Entry removed' });
    },
    onError: (e) => toast({ title: 'Could not remove entry', description: errorMessage(e), variant: 'error' }),
  });
}

export function useConfirmLog() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => logsApi.confirm(id),
    onSuccess: () => void invalidateAfterFoodLog(qc),
    onError: (e) => toast({ title: 'Could not confirm entry', description: errorMessage(e), variant: 'error' }),
  });
}

export const FRACTIONS = [
  { value: 1, label: 'All of it' },
  { value: 0.75, label: '¾' },
  { value: 0.5, label: 'Half' },
  { value: 0.25, label: '¼' },
];
