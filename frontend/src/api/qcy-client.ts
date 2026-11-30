import type { QcyAppState } from '../types/qcy';

export async function fetchQcyState(): Promise<QcyAppState> {
  const res = await fetch('/api/state', { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

export async function postQcyAction(
  action: string,
  params: Record<string, unknown> = {}
): Promise<QcyAppState | null> {
  const res = await fetch('/api/action', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, params }),
  });
  const payload = await res.json();
  return payload?.state ?? null;
}

export function subscribeQcyEvents(onState: (next: QcyAppState) => void): () => void {
  const source = new EventSource('/api/events');
  source.onmessage = (ev) => {
    try {
      onState(JSON.parse(ev.data) as QcyAppState);
    } catch {
      // Ignora frames parciais caso a conexão local seja reiniciada.
    }
  };
  return () => source.close();
}
