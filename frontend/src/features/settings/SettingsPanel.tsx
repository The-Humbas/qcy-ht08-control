import { useEffect, useState } from 'react';
import { TactileSwitch } from '../../components/TactileSwitch';
import type { QcyAppState } from '../../types/qcy';

interface SettingsPanelProps {
  state: QcyAppState;
  onAction: (action: string, params?: Record<string, unknown>) => void;
}

export function SettingsPanel({ state, onAction }: SettingsPanelProps) {
  const {
    connected,
    ldac,
    dualDevice,
    spatialAudio,
    windDetection,
    soundBalance,
    autoOffMinutes,
    startupEnabled,
    catalog,
  } = state;

  const [balance, setBalance] = useState(soundBalance);
  const [newName, setNewName] = useState('');
  const [confirmReset, setConfirmReset] = useState<'default' | 'factory' | null>(null);

  useEffect(() => {
    setBalance(soundBalance);
  }, [soundBalance]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-10 items-start">
      <section className="space-y-2">
        <h2 className="font-editorial text-[22px] text-[#1C1915] mb-2">Áudio & Conectividade</h2>
        <div className="divide-y divide-[#E5DAC6]">
          <TactileSwitch
            id="sw-ldac"
            checked={ldac}
            disabled={!connected}
            label="LDAC (Áudio Hi-Res)"
            description="Codec de alta resolução. O fone reinicia rapidamente ao alternar."
            onChange={(enabled) => onAction('set_ldac', { enabled })}
          />
          <TactileSwitch
            id="sw-dual"
            checked={dualDevice}
            disabled={!connected}
            label="Conexão Multiponto (2 dispositivos)"
            description="Mantém PC e celular conectados simultaneamente. O fone reinicia ao alternar."
            onChange={(enabled) => onAction('set_dual_device', { enabled })}
          />
          <TactileSwitch
            id="sw-spatial"
            checked={spatialAudio}
            disabled={!connected}
            label="Áudio Espacial"
            description="Ativa o processamento espacial quando suportado pelo firmware."
            onChange={(enabled) => onAction('set_spatial_audio', { enabled })}
          />
          <TactileSwitch
            id="sw-wind-auto"
            checked={windDetection}
            disabled={!connected}
            label="Detecção Automática de Vento (0x2A)"
            description="Aciona detecção automática quando suportado pela revisão de hardware."
            onChange={(enabled) => onAction('set_wind_detection', { enabled })}
          />
          <TactileSwitch
            id="sw-startup"
            checked={startupEnabled}
            label="Iniciar com o Windows"
            description="Abre automaticamente na bandeja do sistema ao iniciar a sessão."
            onChange={(enabled) => onAction('set_startup', { enabled })}
          />
        </div>
      </section>

      <section className="space-y-6">
        <div>
          <h2 className="font-editorial text-[22px] text-[#1C1915] mb-3">
            Balanço, Energia & Sistema
          </h2>
          <div className="rounded-xl bg-[#FBF4E6] border border-[#E5DAC6] p-4 space-y-3">
            <div className="flex justify-between text-[13px] font-medium">
              <span>Balanço de Canal (E / D)</span>
              <span className="tabular-nums text-[#755C2E]">
                {balance === 50
                  ? 'Centro (50)'
                  : balance < 50
                    ? `Esquerda (${balance})`
                    : `Direita (${balance})`}
              </span>
            </div>
            <div className="flex items-center gap-3">
              <input
                type="range"
                min={0}
                max={100}
                value={balance}
                disabled={!connected}
                aria-label="Balanço de canal esquerdo e direito"
                onChange={(e) => setBalance(Number(e.target.value))}
                onMouseUp={() => onAction('set_sound_balance', { value: balance })}
                className="qcy-range w-full"
              />
              <button
                type="button"
                disabled={!connected}
                onClick={() => {
                  setBalance(50);
                  onAction('set_sound_balance', { value: 50 });
                }}
                className="rounded-lg px-3 py-1 text-[12px] font-medium border border-[#D3C2A3] bg-[#FFF9EF] text-[#1C1915] cursor-pointer"
              >
                Centro
              </button>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between gap-4 py-2 border-t border-[#E5DAC6]">
          <label htmlFor="sel-auto-off" className="text-[13.5px] font-medium text-[#1C1915]">
            Desligamento Automático
          </label>
          <select
            id="sel-auto-off"
            disabled={!connected}
            value={autoOffMinutes >= 50000 ? 65535 : autoOffMinutes}
            onChange={(e) => onAction('set_auto_off', { minutes: Number(e.target.value) })}
            className="rounded-lg bg-[#FFFDF9] border border-[#D3C2A3] px-3 py-1.5 text-[13px] text-[#1C1915]"
          >
            {catalog.autoOffPresets.map((p) => (
              <option key={p.minutes} value={p.minutes}>
                {p.label}
              </option>
            ))}
          </select>
        </div>

        <div className="pt-2 border-t border-[#E5DAC6] space-y-2">
          <label htmlFor="inp-rename" className="block text-[13.5px] font-medium text-[#1C1915]">
            Renomear Dispositivo Bluetooth
          </label>
          <div className="flex gap-2">
            <input
              id="inp-rename"
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Ex.: QCY MeloBuds Pro"
              className="flex-1 rounded-lg bg-[#FFFDF9] border border-[#D3C2A3] px-3 py-1.5 text-[13px] text-[#1C1915]"
            />
            <button
              type="button"
              disabled={!connected || !newName.trim()}
              onClick={() => {
                onAction('rename_device', { name: newName.trim() });
                setNewName('');
              }}
              className="rounded-lg px-4 py-1.5 text-[13px] font-medium bg-[#1C1915] text-[#FFF9EF] disabled:opacity-45 cursor-pointer"
            >
              Aplicar
            </button>
          </div>
        </div>

        <div className="pt-4 border-t border-[#E5DAC6] space-y-3">
          <span className="block text-[13px] font-medium text-[#7E3826]">Restauração do Fone</span>
          {confirmReset === null ? (
            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                disabled={!connected}
                onClick={() => setConfirmReset('default')}
                className="rounded-lg px-3.5 py-2 text-[12.5px] font-medium border border-[#D3C2A3] bg-[#FBF4E6] text-[#1C1915] disabled:opacity-45 cursor-pointer"
              >
                Restaurar Padrões
              </button>
              <button
                type="button"
                disabled={!connected}
                onClick={() => setConfirmReset('factory')}
                className="rounded-lg px-3.5 py-2 text-[12.5px] font-medium border border-[#DFBFB4] bg-[#F8ECE7] text-[#7E3826] disabled:opacity-45 cursor-pointer"
              >
                Reset de Fábrica
              </button>
            </div>
          ) : (
            <div className="rounded-xl bg-[#F8ECE7] border border-[#DFBFB4] p-3.5 space-y-2.5">
              <p className="text-[12.5px] text-[#7E3826]">
                {confirmReset === 'factory'
                  ? 'Confirmar reset de fábrica? Isso apagará os pareamentos salvos no fone.'
                  : 'Confirmar restauração das configurações padrão do fone?'}
              </p>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    onAction(confirmReset === 'factory' ? 'factory_reset' : 'reset_default');
                    setConfirmReset(null);
                  }}
                  className="rounded-lg px-3 py-1.5 text-[12px] font-semibold bg-[#7E3826] text-[#FFF9EF] cursor-pointer"
                >
                  Confirmar
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmReset(null)}
                  className="rounded-lg px-3 py-1.5 text-[12px] font-medium border border-[#D3C2A3] bg-[#FFF9EF] text-[#1C1915] cursor-pointer"
                >
                  Cancelar
                </button>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
