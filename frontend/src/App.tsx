import {
  ArrowsClockwise,
  BluetoothConnected,
  CircleNotch,
  Faders,
  GearSix,
  HandTap,
  Info,
  Power,
  SlidersHorizontal,
} from '@phosphor-icons/react';
import { type ReactNode, Suspense, lazy, useState } from 'react';
import { HomeScreen } from './features/home/HomeScreen';
import { useQcySession } from './hooks/use-qcy-session';
import { UI_COPY } from './i18n/translations';
import type { LangCode } from './types/qcy';

const EqualizerPanel = lazy(() =>
  import('./features/equalizer/EqualizerPanel').then((m) => ({ default: m.EqualizerPanel }))
);
const GesturesPanel = lazy(() =>
  import('./features/gestures/GesturesPanel').then((m) => ({ default: m.GesturesPanel }))
);
const SettingsPanel = lazy(() =>
  import('./features/settings/SettingsPanel').then((m) => ({ default: m.SettingsPanel }))
);

type TabId = 'home' | 'eq' | 'gestures' | 'settings';

export function App() {
  const { state, lang, switchLanguage, pendingAction, sendAction } = useQcySession();
  const [activeTab, setActiveTab] = useState<TabId>('home');
  const [showFullMac, setShowFullMac] = useState(false);

  const t = UI_COPY[lang];
  const deviceTitle = state.device?.name || 'QCY MeloBuds Pro';
  const firmwareText = state.firmware
    ? `${t.header.firmwarePrefix} ${state.firmware}`
    : t.header.firmwareUnread;
  const maskedMac = state.device?.address
    ? showFullMac
      ? `MAC ${state.device.address}`
      : `MAC ••:••:••:••:${state.device.address.slice(-5)}`
    : null;

  const navItems: { id: TabId; label: string; icon: ReactNode }[] = [
    {
      id: 'home',
      label: t.header.tabs.home,
      icon: <SlidersHorizontal size={17} weight="regular" />,
    },
    {
      id: 'eq',
      label: t.header.tabs.eq,
      icon: <Faders size={17} weight="regular" />,
    },
    {
      id: 'gestures',
      label: t.header.tabs.gestures,
      icon: <HandTap size={17} weight="regular" />,
    },
    {
      id: 'settings',
      label: t.header.tabs.settings,
      icon: <GearSix size={17} weight="regular" />,
    },
  ];

  return (
    <div className="min-h-screen bg-[#FFF9EF] text-[#1C1915] flex flex-col">
      <header className="border-b border-[#E5DAC6] bg-[#FFF9EF]/95 sticky top-0 z-20 backdrop-blur-xs">
        <div className="mx-auto max-w-[1160px] px-5 sm:px-8 pt-5 pb-0">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="font-editorial text-[28px] sm:text-[30px] font-normal text-[#1C1915] truncate">
                  {deviceTitle}
                </h1>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-0.5 text-[12px] font-medium border ${
                    state.connected
                      ? 'bg-[#F7EFE1] border-[#B69A63] text-[#755C2E]'
                      : state.busy
                        ? 'bg-[#FBF4E6] border-[#D3C2A3] text-[#5C5449]'
                        : 'bg-[#FBF4E6] border-[#E5DAC6] text-[#6E6558]'
                  }`}
                >
                  <span
                    aria-hidden="true"
                    className={`h-2 w-2 rounded-full ${
                      state.connected
                        ? 'bg-[#755C2E]'
                        : state.busy
                          ? 'bg-[#B69A63] animate-pulse'
                          : 'bg-[#D3C2A3]'
                    }`}
                  />
                  {state.connected
                    ? t.header.connected
                    : state.busy
                      ? t.header.syncing
                      : t.header.awaiting}
                </span>
              </div>

              <p className="mt-1 text-[12.5px] tabular-nums text-[#5C5449] flex flex-wrap items-center gap-x-2.5 gap-y-1">
                <span>{t.header.modelCode}</span>
                <span aria-hidden="true" className="text-[#D3C2A3]">
                  ·
                </span>
                <span>{firmwareText}</span>
                <span aria-hidden="true" className="text-[#D3C2A3]">
                  ·
                </span>
                {maskedMac ? (
                  <button
                    type="button"
                    onClick={() => setShowFullMac((v) => !v)}
                    title={showFullMac ? t.header.hideMac : t.header.showMac}
                    className="hover:text-[#1C1915] transition-colors duration-150 cursor-pointer"
                  >
                    {maskedMac}
                  </button>
                ) : (
                  <span>{t.header.gattChannel}</span>
                )}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 shrink-0">
              <fieldset
                aria-label={t.header.languageToggleAria}
                className="inline-flex items-center rounded-xl bg-[#F7EFE1] border border-[#D3C2A3] p-0.5"
              >
                {(['en', 'pt'] as LangCode[]).map((code) => {
                  const active = lang === code;
                  return (
                    <button
                      key={code}
                      type="button"
                      aria-pressed={active}
                      onClick={() => switchLanguage(code)}
                      className={`rounded-lg px-2.5 py-1 text-[11.5px] font-semibold uppercase tracking-wider transition-colors duration-150 cursor-pointer ${
                        active
                          ? 'bg-[#B69A63] text-[#1C1915]'
                          : 'text-[#5C5449] hover:text-[#1C1915]'
                      }`}
                    >
                      {code.toUpperCase()}
                    </button>
                  );
                })}
              </fieldset>

              {state.discoveredDevices.length > 1 && (
                <select
                  aria-label={t.header.selectDevice}
                  value={state.device?.u64Address ?? state.discoveredDevices[0].u64Address}
                  onChange={(e) => sendAction('connect_device', { u64Address: e.target.value })}
                  className="rounded-xl bg-[#F7EFE1] border border-[#D3C2A3] px-3 py-2 text-[12.5px] font-medium text-[#1C1915]"
                >
                  {state.discoveredDevices.map((d) => (
                    <option key={d.u64Address} value={d.u64Address}>
                      {d.name} ({d.address.slice(-5)})
                    </option>
                  ))}
                </select>
              )}

              <button
                type="button"
                disabled={state.busy || pendingAction !== null}
                onClick={() => sendAction('auto_connect')}
                className="inline-flex items-center gap-2 rounded-xl bg-[#1C1915] px-4 py-2 text-[13px] font-medium text-[#FFF9EF] transition-colors duration-150 ease-out hover:bg-[#332D25] disabled:opacity-50 cursor-pointer"
              >
                {state.busy ? (
                  <CircleNotch size={16} weight="regular" className="animate-spin text-[#B69A63]" />
                ) : (
                  <BluetoothConnected size={16} weight="regular" className="text-[#B69A63]" />
                )}
                {state.connected ? t.header.reconnect : t.header.scanConnect}
              </button>

              <button
                type="button"
                disabled={state.busy}
                onClick={() => sendAction('refresh')}
                title={t.header.refreshTitle}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#F7EFE1] border border-[#D3C2A3] px-3.5 py-2 text-[13px] font-medium text-[#1C1915] transition-colors duration-150 ease-out hover:bg-[#EFE3CC] disabled:opacity-50 cursor-pointer"
              >
                <ArrowsClockwise size={16} weight="regular" className="text-[#755C2E]" />
                {t.header.refresh}
              </button>

              <button
                type="button"
                onClick={() => sendAction('quit_app')}
                title={t.header.quitApp}
                aria-label={t.header.quitApp}
                className="inline-flex items-center justify-center rounded-xl bg-transparent border border-[#E5DAC6] p-2 text-[#5C5449] transition-colors duration-150 ease-out hover:text-[#7E3826] hover:border-[#DFBFB4] hover:bg-[#F8ECE7] cursor-pointer"
              >
                <Power size={17} weight="regular" />
              </button>
            </div>
          </div>

          <nav
            role="tablist"
            aria-label={t.header.sectionsAria}
            className="flex items-center gap-6 overflow-x-auto"
          >
            {navItems.map((tab) => {
              const selected = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  id={`tab-${tab.id}`}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  aria-controls={`panel-${tab.id}`}
                  onClick={() => setActiveTab(tab.id)}
                  className={`relative inline-flex items-center gap-2 py-2.5 text-[13.5px] font-medium whitespace-nowrap transition-colors duration-150 ease-out cursor-pointer ${
                    selected ? 'text-[#1C1915]' : 'text-[#5C5449] hover:text-[#1C1915]'
                  }`}
                >
                  <span className={selected ? 'text-[#755C2E]' : 'text-[#6E6558]'}>{tab.icon}</span>
                  {tab.label}
                  {selected && (
                    <span
                      aria-hidden="true"
                      className="absolute inset-x-0 bottom-0 h-[2px] bg-[#B69A63]"
                    />
                  )}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {state.errorText && (
        <div className="mx-auto w-full max-w-[1160px] px-5 sm:px-8 pt-5">
          <output className="flex items-start gap-3 rounded-xl bg-[#F7EFE1] border border-[#D3C2A3] px-4 py-3 text-[13px] text-[#1C1915]">
            <Info size={18} weight="regular" className="mt-0.5 shrink-0 text-[#755C2E]" />
            <p className="leading-relaxed">{state.errorText}</p>
          </output>
        </div>
      )}

      <main
        id={`panel-${activeTab}`}
        role="tabpanel"
        aria-labelledby={`tab-${activeTab}`}
        className="mx-auto w-full max-w-[1160px] flex-1 px-5 sm:px-8 py-7"
      >
        {activeTab === 'home' ? (
          <HomeScreen
            lang={lang}
            state={state}
            onAction={sendAction}
            onNavigateTab={setActiveTab}
          />
        ) : (
          <Suspense
            fallback={
              <div className="py-10 text-[13.5px] text-[#5C5449]">{t.header.loadingModule}</div>
            }
          >
            {activeTab === 'eq' && (
              <EqualizerPanel lang={lang} state={state} onAction={sendAction} />
            )}
            {activeTab === 'gestures' && (
              <GesturesPanel lang={lang} state={state} onAction={sendAction} />
            )}
            {activeTab === 'settings' && (
              <SettingsPanel lang={lang} state={state} onAction={sendAction} />
            )}
          </Suspense>
        )}
      </main>

      <footer className="border-t border-[#E5DAC6] py-3.5">
        <div className="mx-auto max-w-[1160px] px-5 sm:px-8 flex flex-wrap items-center justify-between gap-2 text-[12px] text-[#6E6558]">
          <span>{state.statusText}</span>
          <span>{t.header.footerRight}</span>
        </div>
      </footer>
    </div>
  );
}
