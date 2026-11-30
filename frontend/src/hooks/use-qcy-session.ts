import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchQcyState, postQcyAction, subscribeQcyEvents } from '../api/qcy-client';
import type { QcyAppState } from '../types/qcy';

const INITIAL_STATE: QcyAppState = {
  connected: false,
  busy: true,
  statusText: 'Inicializando controlador Bluetooth...',
  errorText: '',
  startupEnabled: false,
  device: null,
  discoveredDevices: [],
  battery: null,
  firmware: null,
  ancMode: null,
  ancLevel: 0,
  ancMaxLevels: 1,
  gameMode: false,
  sleepMode: false,
  inEarDetection: false,
  ldac: false,
  dualDevice: false,
  spatialAudio: false,
  windDetection: false,
  findEarbuds: false,
  soundBalance: 50,
  autoOffMinutes: 65535,
  eqPresetIndex: 1,
  eqBands: [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000].map((freqHz) => ({
    freqHz,
    gainDb: 0,
  })),
  keyFunctions: {},
  catalog: {
    eqPresets: [
      { id: 0, label: 'Espacial' },
      { id: 1, label: 'Padrão' },
      { id: 2, label: 'Pop' },
      { id: 3, label: 'Graves Pesados' },
      { id: 4, label: 'Rock' },
      { id: 5, label: 'Suave' },
      { id: 6, label: 'Clássico' },
    ],
    eqFrequencies: [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000],
    autoOffPresets: [
      { minutes: 65535, label: 'Nunca' },
      { minutes: 30, label: '30 minutos' },
      { minutes: 60, label: '60 minutos' },
      { minutes: 90, label: '90 minutos' },
      { minutes: 120, label: '120 minutos' },
    ],
    keyGestures: [
      { name: '1 Toque', leftId: 1, rightId: 2 },
      { name: '2 Toques', leftId: 3, rightId: 4 },
      { name: '3 Toques', leftId: 5, rightId: 6 },
      { name: 'Toque Longo', leftId: 7, rightId: 8 },
    ],
    keyFunctions: [
      { id: 0, label: 'Desativado' },
      { id: 1, label: 'Reproduzir / Pausar' },
      { id: 2, label: 'Faixa Anterior' },
      { id: 3, label: 'Próxima Faixa' },
      { id: 4, label: 'Assistente de Voz' },
      { id: 5, label: 'Aumentar Volume' },
      { id: 6, label: 'Diminuir Volume' },
      { id: 7, label: 'Modo Jogo' },
      { id: 8, label: 'Alternar ANC' },
    ],
  },
};

export function useQcySession() {
  const [state, setState] = useState<QcyAppState>(INITIAL_STATE);
  const [pendingAction, setPendingAction] = useState<string | null>(null);
  const autoConnectTriggered = useRef(false);

  useEffect(() => {
    let cancelled = false;

    fetchQcyState()
      .then((snapshot) => {
        if (cancelled) return;
        setState(snapshot);
        if (!autoConnectTriggered.current && !snapshot.connected && !snapshot.busy) {
          autoConnectTriggered.current = true;
          postQcyAction('auto_connect').catch(() => {});
        }
      })
      .catch(() => {});

    const unsubscribe = subscribeQcyEvents((next) => {
      if (!cancelled) {
        setState(next);
      }
    });

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, []);

  const sendAction = useCallback(async (action: string, params: Record<string, unknown> = {}) => {
    setPendingAction(action);
    try {
      const updated = await postQcyAction(action, params);
      if (updated) {
        setState(updated);
      }
    } finally {
      setPendingAction(null);
    }
  }, []);

  return { state, pendingAction, sendAction };
}
