import { useMutation, useQueryClient } from '@tanstack/react-query';
import { ScanBarcode } from 'lucide-react';
import { type FormEvent, useEffect, useRef, useState } from 'react';
import { ConfidenceChip } from '@/components/feedback/states';
import { NutrientLine } from '@/components/nutrition';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Field } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { Alert, PageHeader } from '@/components/ui/misc';
import { SafetyAlert } from '@/features/foods/pages';
import { errorMessage } from '@/lib/api/client';
import { foodsApi, logsApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog } from '@/lib/api/queryKeys';
import { askAllergy } from '@/stores/allergyConfirm';
import { toast } from '@/stores/ui';
import type { CreateFoodLogRequest, Nutrients } from '@/types/api';
import { LogNav } from './LogNav';

interface Detector {
  detect(source: HTMLVideoElement): Promise<{ rawValue: string }[]>;
}
type DetectorClass = new (options: { formats: string[] }) => Detector;
const detectorClass = () => (window as unknown as { BarcodeDetector?: DetectorClass }).BarcodeDetector;

/** Unknown values stay unknown; they never become zero. */
export function scalePer100(per100: Nutrients, amount: number): Nutrients {
  const f = (v: number | null) => (v === null ? null : Math.round(v * amount) / 100);
  return {
    kcal: f(per100.kcal),
    protein_g: f(per100.protein_g),
    carbs_g: f(per100.carbs_g),
    fat_g: f(per100.fat_g),
    fibre_g: f(per100.fibre_g),
  };
}

function Scanner({ onCode, onError }: { onCode: (code: string) => void; onError: (message: string) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const handlers = useRef({ onCode, onError });
  useEffect(() => {
    handlers.current = { onCode, onError };
  });

  useEffect(() => {
    let stopped = false;
    let stream: MediaStream | null = null;
    let timer: number | undefined;
    const run = async () => {
      try {
        const Detect = detectorClass();
        if (!Detect) throw new Error('unsupported');
        const detector = new Detect({ formats: ['ean_13', 'ean_8', 'upc_a'] });
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
        if (stopped || !video.current) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        video.current.srcObject = stream;
        await video.current.play();
        const tick = async () => {
          if (stopped || !video.current) return;
          const found = await detector.detect(video.current).catch(() => []);
          if (stopped) return;
          const code = found[0]?.rawValue;
          if (code) handlers.current.onCode(code);
          else timer = window.setTimeout(() => void tick(), 300);
        };
        void tick();
      } catch {
        if (!stopped) handlers.current.onError('We could not use the camera. Type the number instead.');
      }
    };
    void run();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  return <video ref={video} muted playsInline aria-label="Camera view" className="mb-4 max-h-72 w-full rounded-xl bg-muted object-cover" />;
}

export function BarcodeLogPage() {
  const qc = useQueryClient();
  const [code, setCode] = useState('');
  const [amount, setAmount] = useState('100');
  const [unit, setUnit] = useState<'g' | 'ml'>('g');
  const [scanning, setScanning] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const lookup = useMutation({ mutationFn: (c: string) => foodsApi.barcode(c) });
  const product = lookup.data;
  const grams = Number(amount);
  const validAmount = Number.isFinite(grams) && grams > 0 && grams <= 5000;
  const nutrients = product && validAmount ? scalePer100(product.per_100, grams) : null;

  const log = useMutation({
    mutationFn: async () => {
      // The server checks the name again, but only the lookup knows the product's allergens.
      const conflicts = product!.safety.reasons.filter((r) => /allergy|intolerance/i.test(r));
      const acknowledged = conflicts.length > 0;
      if (acknowledged && !(await askAllergy(conflicts))) return null;
      const body: CreateFoodLogRequest = {
        custom_name: product!.brand ? `${product!.name} (${product!.brand})`.slice(0, 200) : product!.name,
        custom_nutrients: nutrients!,
        quantity: grams,
        unit,
        status: 'confirmed',
        source: 'barcode',
      };
      return logsApi.create(body, { acknowledged });
    },
    onSuccess: (saved) => {
      if (!saved) return;
      void invalidateAfterFoodLog(qc);
      toast({ title: 'Logged', variant: 'success' });
      lookup.reset();
      setCode('');
      setAmount('100');
    },
    onError: (e) => toast({ title: 'Could not log this', description: errorMessage(e), variant: 'error' }),
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (code.trim()) lookup.mutate(code.trim());
  };

  return (
    <div>
      <PageHeader title="Log by barcode" description="Find packaged food by the number under its barcode." />
      <LogNav />
      {scanning && (
        <Scanner
          onCode={(c) => {
            setScanning(false);
            setCode(c);
            lookup.mutate(c);
          }}
          onError={(m) => {
            setScanning(false);
            setCameraError(m);
          }}
        />
      )}
      {cameraError && <Alert variant="warning" className="mb-4">{cameraError}</Alert>}
      <form onSubmit={submit} className="mb-4 flex flex-wrap items-end gap-2">
        <div className="min-w-48 flex-1">
          <Field label="Barcode number">
            {(ids) => <Input {...ids} inputMode="numeric" autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} />}
          </Field>
        </div>
        <Button type="submit" loading={lookup.isPending}>
          Find product
        </Button>
        {detectorClass() && (
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              setCameraError(null);
              setScanning((s) => !s);
            }}
          >
            <ScanBarcode /> {scanning ? 'Stop camera' : 'Use camera'}
          </Button>
        )}
      </form>
      {lookup.isError && <Alert variant="danger">{errorMessage(lookup.error)}</Alert>}
      {product && (
        <Card>
          <CardContent className="space-y-4 pt-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-semibold">{product.name}</p>
                {product.brand && <p className="text-sm text-muted-foreground">{product.brand}</p>}
              </div>
              <ConfidenceChip confidence={product.confidence} />
            </div>
            <SafetyAlert result={product.safety} />
            <p className="text-sm text-muted-foreground">Check the packet: this information was entered by the public and may be wrong.</p>
            <div className="flex gap-2">
              <Field label="How much did you have?" error={validAmount ? undefined : 'Enter an amount from 1 to 5000'}>
                {(ids) => <Input {...ids} type="number" min={1} max={5000} value={amount} onChange={(e) => setAmount(e.target.value)} />}
              </Field>
              <Field label="Unit">
                {(ids) => (
                  <select {...ids} className="h-11 rounded-xl border border-border bg-card px-3" value={unit} onChange={(e) => setUnit(e.target.value as 'g' | 'ml')}>
                    <option value="g">g</option>
                    <option value="ml">ml</option>
                  </select>
                )}
              </Field>
            </div>
            {nutrients && <NutrientLine n={nutrients} />}
            <Button onClick={() => log.mutate()} loading={log.isPending} disabled={!nutrients}>
              Log this
            </Button>
            <p className="text-xs text-muted-foreground">{product.attribution}</p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
