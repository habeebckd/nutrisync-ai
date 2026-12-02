import { Mic, Square } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';

interface Recognition {
  lang: string;
  interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type RecognitionClass = new () => Recognition;
const recognitionClass = () => {
  const w = window as unknown as { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
};

/** Turns speech into text to check. It never logs anything itself. */
export function VoiceButton({ onText }: { onText: (text: string) => void }) {
  const active = useRef<Recognition | null>(null);
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => () => active.current?.abort(), []);

  const Speech = recognitionClass();
  if (!Speech) return <p className="text-xs text-muted-foreground">Voice does not work in this browser. Please type instead.</p>;

  const start = () => {
    setError(null);
    const r = new Speech();
    r.lang = 'en-IN';
    r.interimResults = false;
    r.onresult = (e) => {
      const text = Array.from(e.results, (x) => x[0]?.transcript ?? '').join(' ').trim();
      if (text) onText(text);
    };
    r.onerror = (e) =>
      setError(e.error === 'not-allowed' ? 'The microphone is blocked in your browser.' : 'We did not catch that. Try again or type it.');
    r.onend = () => {
      active.current = null;
      setListening(false);
    };
    active.current = r;
    try {
      r.start();
      setListening(true);
    } catch {
      active.current = null;
      setError('We could not start the microphone.');
    }
  };

  return (
    <div className="space-y-1">
      <Button type="button" variant="outline" size="sm" onClick={() => (listening ? active.current?.stop() : start())}>
        {listening ? <Square /> : <Mic />} {listening ? 'Stop' : 'Speak'}
      </Button>
      <p className="text-xs text-muted-foreground" aria-live="polite">
        {error ?? (listening ? 'Listening…' : 'Your browser may send your voice to its own speech service. We do not store it.')}
      </p>
    </div>
  );
}
