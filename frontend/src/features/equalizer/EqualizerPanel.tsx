import { useEffect, useState } from 'react';
import { UI_COPY } from '../../i18n/translations';
import type { LangCode, QcyAppState } from '../../types/qcy';

interface EqualizerPanelProps {
  lang: LangCode;
  state: QcyAppState;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

function formatFreq(hz: number): string {
  return hz >= 1000 ? `${hz / 1000}k` : `${hz}`;
}

export function EqualizerPanel({ lang, state, onAction }: EqualizerPanelProps) {
  const { connected, eqPresetIndex, eqBands, catalog } = state;
  const t = UI_COPY[lang];
  const [gains, setGains] = useState<number[]>(() =>
    eqBands.length === 10 ? eqBands.map((b) => b.gainDb) : Array(10).fill(0)
  );

  useEffect(() => {
    if (eqBands.length === 10) {
      setGains(eqBands.map((b) => b.gainDb));
    }
  }, [eqBands]);

  return (
    <div className="space-y-7">
      <section>
        <h2 className="font-editorial text-[22px] text-[#1C1915]">{t.eq.presetsTitle}</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          {catalog.eqPresets.map((p) => {
            const active = eqPresetIndex === p.id;
            return (
              <button
                key={p.id}
                type="button"
                disabled={!connected}
                onClick={() => onAction('set_eq_preset', { presetIndex: p.id })}
                className={`rounded-lg px-4 py-2 text-[13px] font-medium border transition-colors duration-150 ${
                  !connected
                    ? 'opacity-45 cursor-not-allowed bg-[#FBF4E6] border-[#E5DAC6]'
                    : active
                      ? 'bg-[#B69A63] border-[#755C2E] text-[#1C1915] cursor-pointer'
                      : 'bg-[#FFFDF9] border-[#E5DAC6] text-[#1C1915] hover:bg-[#F7EFE1] cursor-pointer'
                }`}
              >
                {t.eqPresets[p.id] ?? p.label}
              </button>
            );
          })}
        </div>
      </section>

      <section className="pt-6 border-t border-[#E5DAC6]">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="font-editorial text-[21px] text-[#1C1915]">{t.eq.customTitle}</h2>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setGains(Array(10).fill(0))}
              className="rounded-lg px-3.5 py-1.5 text-[12.5px] font-medium border border-[#D3C2A3] bg-[#FBF4E6] text-[#1C1915] hover:bg-[#EFE3CC] cursor-pointer"
            >
              {t.eq.flatBtn}
            </button>
            <button
              type="button"
              disabled={!connected}
              onClick={() => onAction('set_custom_eq', { gains })}
              className={`rounded-lg px-4 py-1.5 text-[12.5px] font-semibold border ${
                connected
                  ? 'bg-[#1C1915] border-[#1C1915] text-[#FFF9EF] hover:bg-[#332D25] cursor-pointer'
                  : 'opacity-45 cursor-not-allowed bg-[#EFE3CC] border-[#D3C2A3] text-[#5C5449]'
              }`}
            >
              {t.eq.applyBtn}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
          {catalog.eqFrequencies.map((freq, idx) => (
            <div key={freq} className="rounded-xl bg-[#FBF4E6] border border-[#E5DAC6] p-3">
              <div className="flex justify-between text-[12px] font-medium">
                <span className="text-[#5C5449]">{formatFreq(freq)} Hz</span>
                <span className="tabular-nums text-[#755C2E]">
                  {gains[idx] > 0 ? `+${gains[idx].toFixed(1)}` : gains[idx].toFixed(1)} dB
                </span>
              </div>
              <input
                type="range"
                min={-8}
                max={8}
                step={0.5}
                value={gains[idx]}
                aria-label={t.eq.freqAria(formatFreq(freq))}
                onChange={(e) => {
                  const next = [...gains];
                  next[idx] = Number(e.target.value);
                  setGains(next);
                }}
                className="qcy-range mt-2 w-full"
              />
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
