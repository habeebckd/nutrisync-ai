import { useQuery } from '@tanstack/react-query';
import { ErrorState, ListSkeleton } from '@/components/feedback/states';
import { PageHeader } from '@/components/ui/misc';
import { Card } from '@/components/ui/card';
import { TargetSummary } from '@/features/onboarding/TargetsRevealPage';
import { targetsApi } from '@/lib/api/endpoints';
import { qk } from '@/lib/api/queryKeys';
import { greeting } from '@/lib/utils';
import { useAuthStore } from '@/stores/auth';

export default function HomePlaceholder() {
  const user = useAuthStore((s) => s.user);
  const q = useQuery({ queryKey: qk.targetCurrent, queryFn: targetsApi.current });
  return (
    <div>
      <PageHeader title={`${greeting()}, ${user?.full_name?.split(' ')[0] ?? 'there'}`} description="Your daily targets" />
      <Card className="p-5">
        {q.isPending && <ListSkeleton rows={2} />}
        {q.isError && <ErrorState error={q.error} onRetry={() => void q.refetch()} />}
        {q.data && <TargetSummary target={q.data} />}
      </Card>
    </div>
  );
}
