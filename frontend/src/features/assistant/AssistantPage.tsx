import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Bot, Check, Send, Wrench, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Textarea } from '@/components/ui/input';
import { Alert, PageHeader } from '@/components/ui/misc';
import { errorMessage } from '@/lib/api/client';
import { assistantApi, logsApi, ordersApi, profileApi } from '@/lib/api/endpoints';
import { invalidateAfterFoodLog, invalidateAfterProfile } from '@/lib/api/queryKeys';
import { cn } from '@/lib/utils';
import { toast } from '@/stores/ui';
import type { CreateFoodLogRequest, OrderDraftRequest, ProfilePatch, ProposedAction } from '@/types/api';

interface Message {
  id: number;
  role: 'user' | 'assistant';
  text: string;
  toolCalls?: { name: string; summary: string }[];
  actions?: ProposedAction[];
}

const actionTitle: Record<ProposedAction['type'], string> = {
  create_food_log: 'Log this food',
  update_profile: 'Update my profile',
  place_order: 'Review this order',
};

/** Plain words for what the assistant looked up; unknown tools keep the server's text. */
const toolTitle: Record<string, string> = {
  get_recommendations: 'Checked meals that suit you',
  get_daily_ledger: "Checked today's totals",
  draft_food_log: 'Looked up your food',
  check_food_safety: 'Checked your allergies and diet',
  search_foods: 'Searched foods',
  get_profile_summary: 'Checked your profile',
};

function describeAction(a: ProposedAction): string {
  const p = a.payload as Record<string, unknown>;
  if (a.type === 'create_food_log') {
    const name = (a.label ?? p.custom_name ?? p.name ?? p.food_name ?? 'food') as string;
    return `${p.quantity ?? 1} ${p.unit ?? ''} ${name}`.replace(/\s+/g, ' ').trim();
  }
  if (a.type === 'update_profile') return Object.keys(p).join(', ');
  if (a.type === 'place_order') return `${(p.items as unknown[] | undefined)?.length ?? 0} item(s) from ${p.provider ?? 'provider'}`;
  return '';
}

function ActionCard({ action }: { action: ProposedAction }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [state, setState] = useState<'idle' | 'done' | 'dismissed'>('idle');
  const run = useMutation({
    mutationFn: async () => {
      if (action.type === 'create_food_log') {
        await logsApi.create({ status: 'confirmed', ...(action.payload as unknown as CreateFoodLogRequest) });
        await invalidateAfterFoodLog(qc);
      } else if (action.type === 'update_profile') {
        await profileApi.patch(action.payload as ProfilePatch);
        await invalidateAfterProfile(qc);
      } else if (action.type === 'place_order') {
        // Orders always go through the explicit review screen; we only create the draft.
        const order = await ordersApi.draft(action.payload as unknown as OrderDraftRequest);
        navigate(`/app/orders/review?order=${order.id}`);
      }
    },
    onSuccess: () => {
      setState('done');
      if (action.type !== 'place_order') toast({ title: 'Done', variant: 'success' });
    },
  });
  if (state === 'dismissed') return null;
  return (
    <div className="mt-2 rounded-xl border border-border bg-background p-3">
      <p className="text-sm font-medium">{actionTitle[action.type]}</p>
      <p className="text-xs text-muted-foreground">{describeAction(action)}</p>
      {run.isError && <p className="mt-1 text-xs text-destructive">{errorMessage(run.error)}</p>}
      {state === 'done' ? (
        <p className="mt-2 flex items-center gap-1 text-xs text-primary">
          <Check className="size-3.5" aria-hidden /> Confirmed
        </p>
      ) : (
        <div className="mt-2 flex gap-2">
          <Button size="sm" loading={run.isPending} onClick={() => run.mutate()}>
            Confirm
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setState('dismissed')}>
            <X /> Not now
          </Button>
        </div>
      )}
    </div>
  );
}

const suggestions = ['What should I eat for dinner?', 'How much protein do I still need today?', 'Log 2 rotis and dal for lunch'];

export default function AssistantPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [conversationId, setConversationId] = useState<string | undefined>();
  const endRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(1);

  const chat = useMutation({
    mutationFn: (message: string) => assistantApi.chat({ message, conversation_id: conversationId }),
    onSuccess: (res) => {
      setConversationId(res.conversation_id);
      setMessages((m) => [
        ...m,
        { id: nextId.current++, role: 'assistant', text: res.reply, toolCalls: res.tool_calls, actions: res.proposed_actions },
      ]);
    },
  });

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, chat.isPending]);

  const send = (text: string) => {
    const t = text.trim();
    if (!t || chat.isPending) return;
    setMessages((m) => [...m, { id: nextId.current++, role: 'user', text: t }]);
    setInput('');
    chat.mutate(t);
  };

  return (
    <div className="flex min-h-[calc(100dvh-12rem)] flex-col">
      <PageHeader title="Assistant" description="Explains your numbers and drafts actions. You confirm everything." />
      <Alert variant="info" className="mb-4">
        General wellness guidance only — not medical advice. The assistant never changes anything without your confirmation.
      </Alert>
      <div className="flex-1 space-y-3" aria-live="polite" aria-label="Conversation">
        {messages.length === 0 && (
          <Card className="p-5 text-center">
            <Bot className="mx-auto size-8 text-brand" aria-hidden />
            <p className="mt-2 font-medium">Ask anything about your food today</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {suggestions.map((s) => (
                <Button key={s} size="sm" variant="outline" onClick={() => send(s)}>
                  {s}
                </Button>
              ))}
            </div>
          </Card>
        )}
        {messages.map((m) => (
          <div key={m.id} className={cn('flex', m.role === 'user' ? 'justify-end' : 'justify-start')}>
            <div
              className={cn(
                'max-w-[85%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap',
                m.role === 'user' ? 'bg-primary text-primary-foreground' : 'border border-border bg-card',
              )}
            >
              <span className="sr-only">{m.role === 'user' ? 'You said: ' : 'Assistant: '}</span>
              {m.text}
              {m.toolCalls && m.toolCalls.length > 0 && (
                <ul className="mt-2 space-y-0.5 text-xs text-muted-foreground">
                  {m.toolCalls.map((t, i) => (
                    <li key={i} className="flex items-center gap-1">
                      <Wrench className="size-3" aria-hidden /> {t.summary.endsWith(' failed') ? 'That check did not work' : (toolTitle[t.name] ?? t.summary)}
                    </li>
                  ))}
                </ul>
              )}
              {m.actions?.map((a, i) => <ActionCard key={i} action={a} />)}
            </div>
          </div>
        ))}
        {chat.isPending && (
          <div className="flex justify-start" role="status">
            <div className="rounded-2xl border border-border bg-card px-4 py-2.5 text-sm text-muted-foreground">Thinking…</div>
          </div>
        )}
        {chat.isError && (
          <Alert variant="danger">
            {errorMessage(chat.error)}{' '}
            <button className="underline" onClick={() => chat.reset()}>
              Dismiss
            </button>
          </Alert>
        )}
        <div ref={endRef} />
      </div>
      <form
        className="sticky bottom-20 mt-4 flex items-end gap-2 rounded-2xl border border-border bg-card p-2 shadow-sm md:bottom-4"
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
      >
        <Textarea
          aria-label="Message"
          className="min-h-11 resize-none border-0 shadow-none"
          rows={1}
          maxLength={2000}
          placeholder="Ask about meals, targets or logging…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              send(input);
            }
          }}
        />
        <Button type="submit" size="icon" aria-label="Send" disabled={!input.trim() || chat.isPending}>
          <Send />
        </Button>
      </form>
    </div>
  );
}
