import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchQcyState, postQcyAction, subscribeQcyEvents } from '../api/qcy-client';
import type { LangCode, QcyAppState } from '../types/qcy';

function detectInitialLang(): LangCode {
  try {
    const saved = localStorage.getItem('qcy-lang');
    if (saved === 'en' || saved === 'pt') return saved;
  } catch {
    // ignore storage errors
  }
  return navigator.language.toLowerCase().startsWith('pt') ? 'pt' : 'en';
}

const INITIAL_LANG = detectInitialLang();

const INITIAL_STATE: QcyAppState = {
  language: INITIAL_LANG,
  connected: false,
  busy: true,
  statusText:
    INITIAL_LANG === 'en'
      ? 'Initializing Bluetooth controller...'
      : 'Inicializando controlador Bluetooth...',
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
      { id: 0, label: 'Spatial' },
      { id: 1, label: 'Default' },
      { id: 2, label: 'Pop' },
      { id: 3, label: 'Heavy Bass' },
      { id: 4, label: 'Rock' },
      { id: 5, label: 'Soft' },
      { id: 6, label: 'Classic' },
    ],
    eqFrequencies: [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000],
    autoOffPresets: [
      { minutes: 65535, label: 'Never' },
      { minutes: 30, label: '30 minutes' },
      { minutes: 60, label: '60 minutes' },
      { minutes: 90, label: '90 minutes' },
      { minutes: 120, label: '120 minutes' },
    ],
    keyGestures: [
      { name: 'Single Tap', leftId: 1, rightId: 2 },
      { name: 'Double Tap', leftId: 3, rightId: 4 },
      { name: 'Triple Tap', leftId: 5, rightId: 6 },
      { name: 'Long Press', leftId: 7, rightId: 8 },
    ],
    keyFunctions: [
      { id: 0, label: 'Disabled' },
      { id: 1, label: 'Play / Pause' },
      { id: 2, label: 'Previous Track' },
      { id: 3, label: 'Next Track' },
      { id: 4, label: 'Voice Assistant' },
      { id: 5, label: 'Volume Up' },
      { id: 6, label: 'Volume Down' },
      { id: 7, label: 'Game Mode' },
      { id: 8, label: 'Toggle ANC' },
    ],
  },
};

export function useQcySession() {
  const [state, setState] = useState<QcyAppState>(INITIAL_STATE);
  const [lang, setLang] = useState<LangCode>(INITIAL_LANG);
  const [pendingAction, setPendingAction] = useState<string | null>(null);
  const autoConnectTriggered = useRef(false);

  useEffect(() => {
    document.documentElement.lang = lang === 'en' ? 'en' : 'pt-BR';
  }, [lang]);

  useEffect(() => {
    let cancelled = false;

    fetchQcyState()
      .then((snapshot) => {
        if (cancelled) return;
        setState(snapshot);
        if (snapshot.language === 'en' || snapshot.language === 'pt') {
          const savedLocal = localStorage.getItem('qcy-lang');
          if (!savedLocal) {
            setLang(snapshot.language);
          } else if (savedLocal !== snapshot.language) {
            postQcyAction('set_language', { language: savedLocal }).catch(() => {});
          }
        }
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

  const switchLanguage = useCallback(
    (nextLang: LangCode) => {
      setLang(nextLang);
      try {
        localStorage.setItem('qcy-lang', nextLang);
      } catch {
        // ignore storage errors
      }
      sendAction('set_language', { language: nextLang });
    },
    [sendAction]
  );

  return { state, lang, switchLanguage, pendingAction, sendAction };
}
