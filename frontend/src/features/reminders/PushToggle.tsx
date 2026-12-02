import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button } from '@/components/ui/button';
import { Alert } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { notificationsApi } from '@/lib/api/endpoints';
import { currentPush, disablePush, enablePush, pushSupported } from '@/lib/push';

export function PushToggle() {
  const qc = useQueryClient();
  const server = useQuery({ queryKey: ['push-status'], queryFn: notificationsApi.push });
  const device = useQuery({ queryKey: ['push-device'], queryFn: async () => Boolean(await currentPush()) });
  const key = server.data?.public_key;
  const toggle = useMutation({
    mutationFn: () => (device.data ? disablePush() : enablePush(key!)),
    onSettled: () => void qc.invalidateQueries({ queryKey: ['push-device'] }),
  });
  if (!server.isSuccess || !device.isSuccess) return null;
  if (!pushSupported()) return <p className="py-2 text-sm text-muted-foreground">This browser cannot get reminders while the app is closed.</p>;
  if (!server.data.available || !key)
    return <p className="py-2 text-sm text-muted-foreground">Reminders while the app is closed are not set up on this server.</p>;
  return (
    <div className="space-y-2 py-2 text-sm">
      <p className="text-muted-foreground">
        {device.data
          ? 'This device gets reminders while the app is closed.'
          : 'Get reminders on this device while the app is closed. They travel through your browser maker’s push service and may show on your lock screen.'}
      </p>
      <Button variant="outline" size="sm" loading={toggle.isPending} onClick={() => toggle.mutate()}>
        {device.data ? 'Turn off on this device' : 'Turn on on this device'}
      </Button>
      {toggle.isError && <Alert variant="danger">{errorMessage(toggle.error)}</Alert>}
    </div>
  );
}
