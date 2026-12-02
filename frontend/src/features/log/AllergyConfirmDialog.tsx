import { useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { answerAllergy, useAllergyConfirm } from '@/stores/allergyConfirm';

export function AllergyConfirmDialog() {
  const reasons = useAllergyConfirm((s) => s.reasons);
  // Leaving the app shell counts as "no", so no request is left waiting.
  useEffect(() => () => answerAllergy(false), []);
  return (
    <Dialog open={reasons !== null} onOpenChange={(open) => !open && answerAllergy(false)}>
      <DialogContent
        role="alertdialog"
        title="Allergy warning"
        description="This conflicts with an allergy you listed. Log it only if you already ate it or you are sure it is safe for you."
      >
        <ul className="mb-4 list-disc space-y-1 pl-5 text-sm">
          {reasons?.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
        <p className="mb-4 text-sm text-muted-foreground">
          If you have a serious reaction, such as trouble breathing or swelling, get emergency help now.
        </p>
        <div className="flex flex-wrap justify-end gap-2">
          <Button onClick={() => answerAllergy(false)} autoFocus>
            Do not log
          </Button>
          <Button variant="outline" onClick={() => answerAllergy(true)}>
            Log it anyway
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
