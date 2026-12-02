import { create } from 'zustand';
import { ApiError } from '@/lib/api/client';

interface AllergyConfirmState {
  reasons: string[] | null;
  resolve: ((ok: boolean) => void) | null;
}

export const useAllergyConfirm = create<AllergyConfirmState>()(() => ({ reasons: null, resolve: null }));

/** Ask the person to confirm. A second request while one is open is declined. */
export function askAllergy(reasons: string[]): Promise<boolean> {
  if (useAllergyConfirm.getState().resolve) return Promise.resolve(false);
  return new Promise((resolve) => useAllergyConfirm.setState({ reasons, resolve }));
}

export function answerAllergy(ok: boolean) {
  const { resolve } = useAllergyConfirm.getState();
  useAllergyConfirm.setState({ reasons: null, resolve: null });
  resolve?.(ok);
}

/** Runs a log request; if the server reports an allergy conflict, asks once and retries only on yes. */
export async function withAllergyConfirm<T>(send: (acknowledged: boolean) => Promise<T>): Promise<T> {
  try {
    return await send(false);
  } catch (e) {
    if (!(e instanceof ApiError) || e.code !== 'ALLERGY_CONFIRMATION_REQUIRED') throw e;
    const reasons = Array.isArray(e.details?.reasons) ? e.details.reasons.map(String) : [e.message];
    if (await askAllergy(reasons)) return send(true);
    throw new Error('Not logged, because it conflicts with an allergy you listed.');
  }
}
