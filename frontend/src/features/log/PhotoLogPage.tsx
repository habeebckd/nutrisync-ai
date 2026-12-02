import { useMutation, useQuery } from '@tanstack/react-query';
import { ImagePlus } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Textarea } from '@/components/ui/input';
import { Alert, PageHeader } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { logsApi } from '@/lib/api/endpoints';
import { shrinkImage } from '@/lib/image';
import { LogNav } from './LogNav';

type Kind = 'meal' | 'receipt';

export function PhotoLogPage() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [kind, setKind] = useState<Kind>('meal');
  const [consent, setConsent] = useState(false);
  const [text, setText] = useState('');
  const navigate = useNavigate();
  const status = useQuery({ queryKey: ['image-status'], queryFn: logsApi.imageStatus });
  const available = status.data?.available === true;

  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const read = useMutation({
    mutationFn: async () => logsApi.parseImage({ ...(await shrinkImage(file!)), kind, consent: true }),
    onSuccess: (parsed) =>
      navigate('/app/log/text', { state: { parsed, source: kind === 'meal' ? 'photo' : 'receipt' } }),
  });

  return (
    <div>
      <PageHeader title="Log food" description="Use a meal photo or a food receipt." />
      <LogNav />
      {status.isSuccess && !available && (
        <Alert variant="info" title="Photo reading is off">
          This server is not set up to read photos. Your photo stays on this device. You can still describe the meal below.
        </Alert>
      )}
      <Card className="mt-4">
        <CardContent className="space-y-4 pt-5">
          <fieldset className="flex gap-4 text-sm">
            <legend className="sr-only">What is in the picture?</legend>
            {(['meal', 'receipt'] as const).map((k) => (
              <label key={k} className="flex items-center gap-2">
                <input type="radio" name="kind" checked={kind === k} onChange={() => setKind(k)} />
                {k === 'meal' ? 'Meal photo' : 'Receipt'}
              </label>
            ))}
          </fieldset>
          <label
            htmlFor="photo"
            className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed border-border p-6 text-center text-sm text-muted-foreground hover:bg-muted has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-ring"
          >
            {preview ? (
              <img src={preview} alt="Selected" className="max-h-64 rounded-lg object-contain" />
            ) : (
              <>
                <ImagePlus className="size-8" aria-hidden />
                Choose or take a photo
              </>
            )}
            <input
              id="photo"
              aria-label="Choose or take a photo"
              type="file"
              accept="image/*"
              capture="environment"
              className="sr-only"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setConsent(false);
                read.reset();
              }}
            />
          </label>
          {available && (
            <>
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" className="mt-0.5 size-4" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
                <span>
                  Send this picture to Anthropic, the AI service that reads it. Our app does not save the picture. Hide names,
                  phone numbers and faces first.
                </span>
              </label>
              <Button disabled={!file || !consent} loading={read.isPending} onClick={() => read.mutate()}>
                Find foods in picture
              </Button>
              {read.isError && <Alert variant="danger">{errorMessage(read.error)}</Alert>}
            </>
          )}
          <div className="space-y-1.5">
            <label htmlFor="photo-desc" className="text-sm font-medium">
              Or describe it
            </label>
            <Textarea
              id="photo-desc"
              placeholder="e.g. 1 plate veg biryani and raita"
              maxLength={500}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </div>
          <Button
            variant={available ? 'outline' : undefined}
            disabled={text.trim().length < 2}
            onClick={() => navigate('/app/log/text', { state: { text: text.trim() } })}
          >
            Create editable drafts
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
