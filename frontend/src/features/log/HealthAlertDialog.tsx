import { useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { clearHealth, useHealthAlert } from '@/stores/healthAlert';
import type { HealthAlert } from '@/types/api';

export function HealthAlertList({ alerts }: { alerts: HealthAlert[] }) {
  return (
    <ul className="space-y-3 text-sm">
      {alerts.map((a) => (
        <li key={a.issue} className="space-y-1">
          <p className="font-semibold text-warning">{a.issue}</p>
          <p>
            <span className="font-medium">Risk:</span> {a.risk}
          </p>
          <p>
            <span className="font-medium">What to do:</span> {a.tip}
          </p>
        </li>
      ))}
    </ul>
  );
}

export const HEALTH_NOTE =
  'One meal does not make you unhealthy; the risk is from eating this often. Amounts are estimates. This is general information, not medical advice.';

/** Shown after food is logged, when it is high in salt, sugar or fat. */
export function HealthAlertDialog() {
  const items = useHealthAlert((s) => s.items);
  useEffect(() => clearHealth, []);
  return (
    <Dialog open={items.length > 0} onOpenChange={(open) => !open && clearHealth()}>
      <DialogContent role="alertdialog" title="Health alert" description="Your food is logged. Here is something to know about it.">
        <div className="mb-4 max-h-[50vh] space-y-4 overflow-y-auto">
          {items.map((i, n) => (
            <section key={n} className="space-y-2">
              <h3 className="font-semibold">{i.name}</h3>
              <HealthAlertList alerts={i.alerts} />
            </section>
          ))}
        </div>
        <p className="mb-4 text-xs text-muted-foreground">{HEALTH_NOTE}</p>
        <div className="flex justify-end">
          <Button onClick={clearHealth} autoFocus>
            OK, got it
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
