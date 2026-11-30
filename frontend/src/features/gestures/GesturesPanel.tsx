import { useEffect, useState } from 'react';
import { UI_COPY } from '../../i18n/translations';
import type { LangCode, QcyAppState } from '../../types/qcy';

interface GesturesPanelProps {
  lang: LangCode;
  state: QcyAppState;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

export function GesturesPanel({ lang, state, onAction }: GesturesPanelProps) {
  const { connected, keyFunctions, catalog } = state;
  const tg = UI_COPY[lang].gestures;
  const [localMap, setLocalMap] = useState<Record<string, number>>(keyFunctions);

  useEffect(() => {
    setLocalMap(keyFunctions);
  }, [keyFunctions]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-editorial text-[22px] text-[#1C1915]">{tg.title}</h2>
        <button
          type="button"
          disabled={!connected}
          onClick={() => onAction('set_key_functions', { mappings: localMap })}
          className={`rounded-xl px-4 py-2 text-[13px] font-semibold border ${
            connected
              ? 'bg-[#1C1915] border-[#1C1915] text-[#FFF9EF] hover:bg-[#332D25] cursor-pointer'
              : 'opacity-45 cursor-not-allowed bg-[#EFE3CC] border-[#D3C2A3] text-[#5C5449]'
          }`}
        >
          {tg.saveBtn}
        </button>
      </div>

      <div className="divide-y divide-[#E5DAC6] border-t border-b border-[#E5DAC6]">
        {catalog.keyGestures.map((g) => (
          <div key={g.leftId} className="grid grid-cols-1 sm:grid-cols-3 items-center gap-3 py-3.5">
            <span className="text-[14px] font-medium text-[#1C1915]">
              {tg.gestureNames[g.leftId] ?? g.name}
            </span>

            {[
              { side: tg.leftSide, keyId: String(g.leftId) },
              { side: tg.rightSide, keyId: String(g.rightId) },
            ].map((item) => (
              <label
                key={item.keyId}
                className="flex items-center gap-2 text-[12.5px] text-[#5C5449]"
              >
                <span className="w-16 shrink-0">{item.side}:</span>
                <select
                  value={localMap[item.keyId] ?? 0}
                  onChange={(e) =>
                    setLocalMap((prev) => ({ ...prev, [item.keyId]: Number(e.target.value) }))
                  }
                  className="w-full rounded-lg bg-[#FFFDF9] border border-[#D3C2A3] px-3 py-1.5 text-[13px] text-[#1C1915]"
                >
                  {catalog.keyFunctions.map((fn) => (
                    <option key={fn.id} value={fn.id}>
                      {tg.functions[fn.id] ?? fn.label}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
