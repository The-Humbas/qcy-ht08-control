import {
  BatteryCharging,
  Bluetooth,
  Buildings,
  Check,
  Ear,
  EarSlash,
  GameController,
  Headphones,
  MagicWand,
  Megaphone,
  Moon,
  SpeakerHigh,
  Train,
  Tray,
  WaveSine,
  Wind,
} from '@phosphor-icons/react';
import { type ReactNode, memo, useCallback, useEffect, useState } from 'react';
import { TactileSwitch } from '../../components/TactileSwitch';
import { UI_COPY } from '../../i18n/translations';
import type { AncModeId, BatteryDto, LangCode, QcyAppState } from '../../types/qcy';

interface HomeScreenProps {
  lang: LangCode;
  state: QcyAppState;
  onAction: (action: string, params?: Record<string, unknown>) => void;
  onNavigateTab: (tab: 'home' | 'eq' | 'gestures' | 'settings') => void;
}

const ANC_SUBMODE_ICONS: { id: AncModeId; icon: ReactNode }[] = [
  { id: 'anti_wind', icon: <Wind size={18} weight="regular" /> },
  { id: 'adaptive', icon: <MagicWand size={18} weight="regular" /> },
  { id: 'indoor', icon: <Buildings size={18} weight="regular" /> },
  { id: 'commuting', icon: <Train size={18} weight="regular" /> },
  { id: 'noisy', icon: <Megaphone size={18} weight="regular" /> },
];

interface BatteryRowProps {
  title: string;
  code: string;
  level: number | null;
  charging: boolean;
  chargingBadge: string;
  noReadingText: string;
  unavailableWord: string;
  unsupportedText?: string;
}

const BatteryRow = memo(function BatteryRow({
  title,
  code,
  level,
  charging,
  chargingBadge,
  noReadingText,
  unavailableWord,
  unsupportedText,
}: BatteryRowProps) {
  const hasLevel = level !== null && level >= 0;

  return (
    <div className="py-3.5 first:pt-0 last:pb-0">
      <div className="flex items-baseline justify-between gap-3">
        <div className="flex items-baseline gap-2">
          <span className="inline-flex h-5 w-5 items-center justify-center rounded text-[11px] font-semibold tracking-wide bg-[#F7EFE1] text-[#755C2E] border border-[#E5DAC6]">
            {code}
          </span>
          <span className="text-[14px] font-medium text-[#1C1915]">{title}</span>
          {charging && (
            <span
              className="inline-flex items-center gap-1 text-[11.5px] font-medium text-[#755C2E]"
              title={chargingBadge}
            >
              <BatteryCharging size={14} weight="regular" />
              {chargingBadge}
            </span>
          )}
        </div>

        {hasLevel ? (
          <span className="font-editorial text-[24px] font-normal tabular-nums text-[#1C1915]">
            {level}
            <span className="ml-0.5 font-sans text-[13px] text-[#5C5449]">%</span>
          </span>
        ) : (
          <span className="text-[12px] text-[#6E6558]">{unsupportedText ?? noReadingText}</span>
        )}
      </div>

      <div
        className="mt-2 h-[5px] w-full overflow-hidden rounded-full bg-[#EFE3CC]"
        role={hasLevel ? 'progressbar' : undefined}
        aria-valuenow={hasLevel ? level : undefined}
        aria-valuemin={hasLevel ? 0 : undefined}
        aria-valuemax={hasLevel ? 100 : undefined}
        aria-label={`${title}: ${hasLevel ? `${level}%` : (unsupportedText ?? unavailableWord)}`}
      >
        <div
          className="h-full rounded-full bg-[#B69A63] transition-[width] duration-200 ease-out"
          style={{ width: hasLevel ? `${Math.max(4, Math.min(100, level))}%` : '0%' }}
        />
      </div>
    </div>
  );
});

interface EnergyPanelProps {
  lang: LangCode;
  connected: boolean;
  busy: boolean;
  battery: BatteryDto | null;
  onConnect: () => void;
}

const EnergyPanel = memo(function EnergyPanel({
  lang,
  connected,
  busy,
  battery,
  onConnect,
}: EnergyPanelProps) {
  const th = UI_COPY[lang].home;

  if (busy && !battery) {
    return (
      <div className="space-y-4 py-1" aria-busy="true" aria-label={th.loadingBatteryAria}>
        {['left', 'right', 'case'].map((slot) => (
          <div key={slot} className="space-y-2">
            <div className="flex justify-between">
              <div className="h-4 w-28 rounded bg-[#EFE3CC] animate-pulse" />
              <div className="h-5 w-12 rounded bg-[#EFE3CC] animate-pulse" />
            </div>
            <div className="h-[5px] w-full rounded-full bg-[#EFE3CC] animate-pulse" />
          </div>
        ))}
      </div>
    );
  }

  if (!battery) {
    return (
      <div className="rounded-xl bg-[#F7EFE1] border border-[#E5DAC6] p-4">
        <div className="flex items-start gap-3">
          <Bluetooth size={20} weight="regular" className="mt-0.5 shrink-0 text-[#755C2E]" />
          <div>
            <p className="text-[13.5px] font-medium text-[#1C1915]">{th.emptyBatteryTitle}</p>
            <p className="mt-1 text-[12.5px] leading-relaxed text-[#5C5449]">
              {th.emptyBatteryBody}
            </p>
            {!connected && (
              <button
                type="button"
                onClick={onConnect}
                className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-[#1C1915] px-3.5 py-1.5 text-[12.5px] font-medium text-[#FFF9EF] transition-colors duration-150 ease-out hover:bg-[#332D25] cursor-pointer"
              >
                {th.scanNow}
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="divide-y divide-[#E5DAC6]">
      <BatteryRow
        title={th.leftBud}
        code={th.leftCode}
        level={battery.left}
        charging={battery.leftCharging}
        chargingBadge={th.chargingBadge}
        noReadingText={th.noReading}
        unavailableWord={th.unavailable}
      />
      <BatteryRow
        title={th.rightBud}
        code={th.rightCode}
        level={battery.right}
        charging={battery.rightCharging}
        chargingBadge={th.chargingBadge}
        noReadingText={th.noReading}
        unavailableWord={th.unavailable}
      />
      <BatteryRow
        title={th.chargingCase}
        code={th.caseCode}
        level={battery.caseLevel}
        charging={battery.caseCharging}
        chargingBadge={th.chargingBadge}
        noReadingText={th.noReading}
        unavailableWord={th.unavailable}
        unsupportedText={connected ? th.caseUnsupported : th.noReading}
      />
    </div>
  );
});

export function HomeScreen({ lang, state, onAction, onNavigateTab }: HomeScreenProps) {
  const {
    connected,
    busy,
    battery,
    ancMode,
    ancLevel,
    ancMaxLevels,
    gameMode,
    sleepMode,
    inEarDetection,
    ldac,
    dualDevice,
    findEarbuds,
    eqPresetIndex,
  } = state;

  const t = UI_COPY[lang];
  const th = t.home;

  const [localLevel, setLocalLevel] = useState<number>(ancLevel);
  useEffect(() => {
    setLocalLevel(ancLevel);
  }, [ancLevel]);

  const isAncFamily =
    ancMode === 'anti_wind' ||
    ancMode === 'adaptive' ||
    ancMode === 'indoor' ||
    ancMode === 'commuting' ||
    ancMode === 'noisy';

  const isAntiWind = ancMode === 'anti_wind';
  const hasVariableLevels = connected && ancMode !== null && ancMaxLevels > 1;

  const activePresetLabel =
    eqPresetIndex === 8 ? th.customEqName : (t.eqPresets[eqPresetIndex] ?? t.eqPresets[1]);

  const handleSetAnc = useCallback(
    (mode: AncModeId, level?: number) => {
      onAction('set_anc', level !== undefined ? { mode, level } : { mode });
    },
    [onAction]
  );

  const handleConnect = useCallback(() => {
    onAction('auto_connect');
  }, [onAction]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-x-10 gap-y-8 items-start">
      <aside aria-label={th.asideAria} className="lg:col-span-4 space-y-7">
        <section aria-labelledby="heading-energy">
          <div className="mb-4 flex items-baseline justify-between">
            <h2
              id="heading-energy"
              className="font-editorial text-[21px] font-normal text-[#1C1915]"
            >
              {th.energyTitle}
            </h2>
            <span className="text-[12px] text-[#6E6558]">{th.liveLabel}</span>
          </div>

          <EnergyPanel
            lang={lang}
            connected={connected}
            busy={busy}
            battery={battery}
            onConnect={handleConnect}
          />
        </section>

        <section aria-labelledby="heading-summary" className="pt-6 border-t border-[#E5DAC6]">
          <div className="mb-3.5 flex items-baseline justify-between">
            <h2
              id="heading-summary"
              className="font-editorial text-[19px] font-normal text-[#1C1915]"
            >
              {th.profileTitle}
            </h2>
            <button
              type="button"
              onClick={() => onNavigateTab('eq')}
              className="text-[12px] font-medium text-[#755C2E] hover:text-[#1C1915] transition-colors duration-150 cursor-pointer"
            >
              {th.openEq}
            </button>
          </div>

          <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-[13px]">
            <div className="rounded-lg bg-[#FBF4E6] px-3 py-2.5 border border-[#E5DAC6]/80">
              <dt className="text-[11.5px] text-[#6E6558]">{th.eqLabel}</dt>
              <dd className="mt-0.5 font-medium text-[#1C1915] truncate">{activePresetLabel}</dd>
            </div>
            <div className="rounded-lg bg-[#FBF4E6] px-3 py-2.5 border border-[#E5DAC6]/80">
              <dt className="text-[11.5px] text-[#6E6558]">{th.codecLabel}</dt>
              <dd className="mt-0.5 font-medium text-[#1C1915]">
                {ldac ? th.ldacActive : th.codecStandard}
              </dd>
            </div>
            <div className="rounded-lg bg-[#FBF4E6] px-3 py-2.5 border border-[#E5DAC6]/80">
              <dt className="text-[11.5px] text-[#6E6558]">{th.multipointLabel}</dt>
              <dd className="mt-0.5 font-medium text-[#1C1915]">
                {dualDevice ? th.twoDevices : th.disabled}
              </dd>
            </div>
            <div className="rounded-lg bg-[#FBF4E6] px-3 py-2.5 border border-[#E5DAC6]/80">
              <dt className="text-[11.5px] text-[#6E6558]">{th.acousticLabel}</dt>
              <dd className="mt-0.5 font-medium text-[#1C1915] truncate">
                {ancMode ? t.ancModes[ancMode].full : th.notSynced}
              </dd>
            </div>
          </dl>
        </section>

        <section
          aria-labelledby="heading-quick-tools"
          className="pt-6 border-t border-[#E5DAC6] space-y-2.5"
        >
          <h2
            id="heading-quick-tools"
            className="font-editorial text-[19px] font-normal text-[#1C1915] mb-3"
          >
            {th.utilitiesTitle}
          </h2>

          <button
            type="button"
            disabled={!connected}
            onClick={() => onAction('set_find_earbuds', { enabled: !findEarbuds })}
            className={`w-full flex items-center justify-between rounded-xl px-4 py-3 text-[13.5px] font-medium border transition-colors duration-150 ease-out ${
              !connected
                ? 'opacity-45 cursor-not-allowed bg-[#FBF4E6] border-[#E5DAC6] text-[#5C5449]'
                : findEarbuds
                  ? 'bg-[#F8ECE7] border-[#DFBFB4] text-[#7E3826] cursor-pointer'
                  : 'bg-[#F7EFE1] border-[#D3C2A3] text-[#1C1915] hover:bg-[#EFE3CC] cursor-pointer'
            }`}
          >
            <span className="inline-flex items-center gap-2.5">
              <SpeakerHigh size={18} weight="regular" className="text-[#755C2E]" />
              {findEarbuds ? th.findStop : th.findStart}
            </span>
            <span className="text-[12px] text-[#755C2E]">
              {findEarbuds ? th.findPlaying : th.findTrigger}
            </span>
          </button>

          <button
            type="button"
            onClick={() => onAction('minimize_to_tray')}
            className="w-full flex items-center justify-between rounded-xl px-4 py-2.5 text-[13px] font-medium bg-transparent border border-[#E5DAC6] text-[#5C5449] hover:text-[#1C1915] hover:border-[#D3C2A3] hover:bg-[#FBF4E6] transition-colors duration-150 ease-out cursor-pointer"
          >
            <span className="inline-flex items-center gap-2.5">
              <Tray size={18} weight="regular" className="text-[#755C2E]" />
              {th.minimizeTray}
            </span>
            <span className="text-[11.5px] text-[#6E6558]">{th.runsBackground}</span>
          </button>
        </section>
      </aside>

      <div className="lg:col-span-8 space-y-8">
        <section
          aria-labelledby="heading-antiwind"
          className={`rounded-2xl p-5 sm:p-6 border transition-colors duration-200 ease-out ${
            isAntiWind ? 'bg-[#F7EFE1] border-[#B69A63]' : 'bg-[#FBF4E6] border-[#E5DAC6]'
          }`}
          style={{
            boxShadow: '0 8px 24px -12px rgba(182, 154, 99, 0.18)',
          }}
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-5">
            <div className="flex items-start gap-4">
              <div
                className={`mt-0.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border transition-colors duration-150 ${
                  isAntiWind
                    ? 'bg-[#B69A63] border-[#755C2E] text-[#1C1915]'
                    : 'bg-[#FFF9EF] border-[#D3C2A3] text-[#755C2E]'
                }`}
                aria-hidden="true"
              >
                <Wind size={22} weight="regular" />
              </div>
              <div>
                <div className="flex items-center gap-2.5">
                  <h2
                    id="heading-antiwind"
                    className="font-editorial text-[23px] font-normal text-[#1C1915]"
                  >
                    {th.antiWindTitle}
                  </h2>
                  {isAntiWind && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#EFE3CC] border border-[#B69A63] px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-[#755C2E]">
                      <Check size={12} weight="bold" />
                      {th.activeBadge}
                    </span>
                  )}
                </div>
                <p className="mt-1 text-[13.5px] leading-relaxed text-[#5C5449] max-w-xl">
                  {th.antiWindBody}
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled={!connected}
              onClick={() => handleSetAnc(isAntiWind ? 'adaptive' : 'anti_wind')}
              className={`shrink-0 inline-flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-[13.5px] font-semibold border transition-colors duration-150 ease-out ${
                !connected
                  ? 'opacity-45 cursor-not-allowed bg-[#EFE3CC] border-[#D3C2A3] text-[#5C5449]'
                  : isAntiWind
                    ? 'bg-[#B69A63] border-[#755C2E] text-[#1C1915] hover:bg-[#A88B52] cursor-pointer'
                    : 'bg-[#1C1915] border-[#1C1915] text-[#FFF9EF] hover:bg-[#332D25] cursor-pointer'
              }`}
            >
              {isAntiWind ? (
                <>
                  <Check size={16} weight="bold" />
                  {th.antiWindActiveBtn}
                </>
              ) : (
                <>
                  <Wind size={16} weight="regular" />
                  {th.antiWindEnableBtn}
                </>
              )}
            </button>
          </div>
        </section>

        <section aria-labelledby="heading-acoustic">
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <h2
                id="heading-acoustic"
                className="font-editorial text-[22px] font-normal text-[#1C1915]"
              >
                {th.acousticTitle}
              </h2>
              <p className="mt-0.5 text-[12.5px] text-[#5C5449]">{th.acousticSub}</p>
            </div>
            {ancMode && (
              <span className="text-[12.5px] font-medium text-[#755C2E]">
                {th.currentPrefix}: {t.ancModes[ancMode].full}
              </span>
            )}
          </div>

          <fieldset
            aria-label={th.primaryGroupAria}
            className="grid grid-cols-3 gap-2.5 rounded-xl bg-[#F7EFE1] p-1.5 border border-[#E5DAC6]"
          >
            {[
              {
                id: 'anc_group',
                active: isAncFamily,
                label: th.pillarAnc,
                icon: <WaveSine size={18} weight="regular" />,
                onClick: () => handleSetAnc(isAncFamily && ancMode ? ancMode : 'adaptive'),
              },
              {
                id: 'transparency',
                active: ancMode === 'transparency',
                label: th.pillarTransparency,
                icon: <Ear size={18} weight="regular" />,
                onClick: () => handleSetAnc('transparency'),
              },
              {
                id: 'off',
                active: ancMode === 'off',
                label: th.pillarOff,
                icon: <EarSlash size={18} weight="regular" />,
                onClick: () => handleSetAnc('off'),
              },
            ].map((pillar) => (
              <button
                key={pillar.id}
                type="button"
                aria-pressed={pillar.active}
                disabled={!connected}
                onClick={pillar.onClick}
                className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors duration-150 ease-out ${
                  !connected
                    ? 'opacity-45 cursor-not-allowed text-[#5C5449]'
                    : pillar.active
                      ? 'bg-[#FFFDF9] text-[#1C1915] border border-[#B69A63] cursor-pointer'
                      : 'text-[#5C5449] hover:text-[#1C1915] hover:bg-[#EFE3CC]/50 border border-transparent cursor-pointer'
                }`}
              >
                <span className={pillar.active ? 'text-[#755C2E]' : 'text-[#6E6558]'}>
                  {pillar.icon}
                </span>
                <span className="truncate">{pillar.label}</span>
              </button>
            ))}
          </fieldset>

          <div className="mt-5">
            <div className="mb-2.5 flex items-center justify-between">
              <span className="text-[12px] font-semibold uppercase tracking-[0.06em] text-[#6E6558]">
                {th.scenariosHeader}
              </span>
              <span className="text-[12px] text-[#6E6558]">{th.scenariosCount}</span>
            </div>

            <fieldset
              aria-label={th.scenariosGroupAria}
              className="grid grid-cols-2 sm:grid-cols-5 gap-2.5"
            >
              {ANC_SUBMODE_ICONS.map((sub) => {
                const selected = ancMode === sub.id;
                const meta = t.ancModes[sub.id];
                return (
                  <button
                    key={sub.id}
                    type="button"
                    aria-pressed={selected}
                    disabled={!connected}
                    onClick={() => handleSetAnc(sub.id)}
                    className={`group flex flex-col items-start justify-between rounded-xl p-3.5 text-left border transition-colors duration-150 ease-out ${
                      !connected
                        ? 'opacity-45 cursor-not-allowed bg-[#FBF4E6] border-[#E5DAC6]'
                        : selected
                          ? 'bg-[#F7EFE1] border-[#B69A63] cursor-pointer'
                          : 'bg-[#FFFDF9] border-[#E5DAC6] hover:border-[#D3C2A3] hover:bg-[#FBF4E6] cursor-pointer'
                    }`}
                  >
                    <span
                      className={`mb-2.5 inline-flex h-8 w-8 items-center justify-center rounded-lg transition-colors duration-150 ${
                        selected
                          ? 'bg-[#B69A63] text-[#1C1915]'
                          : 'bg-[#F7EFE1] text-[#755C2E] group-hover:bg-[#EFE3CC]'
                      }`}
                      aria-hidden="true"
                    >
                      {sub.icon}
                    </span>
                    <div>
                      <span className="block text-[13.5px] font-semibold text-[#1C1915]">
                        {meta.label}
                      </span>
                      <span className="mt-0.5 block text-[11.5px] text-[#5C5449]">{meta.hint}</span>
                    </div>
                  </button>
                );
              })}
            </fieldset>
          </div>

          <div className="mt-5 rounded-xl bg-[#FBF4E6] border border-[#E5DAC6] px-4 py-3.5">
            <div className="flex items-center justify-between gap-4">
              <label
                htmlFor="anc-intensity-range"
                className="text-[13px] font-medium text-[#1C1915]"
              >
                {th.intensityLabel}
              </label>
              <span className="text-[12.5px] font-medium tabular-nums text-[#755C2E]">
                {hasVariableLevels
                  ? th.levelOf(localLevel + 1, ancMaxLevels)
                  : ancMode
                    ? th.autoCalibration
                    : th.connectToAdjust}
              </span>
            </div>

            <div className="mt-2.5 flex items-center gap-4">
              <input
                id="anc-intensity-range"
                type="range"
                min={0}
                max={Math.max(1, ancMaxLevels - 1)}
                step={1}
                disabled={!hasVariableLevels}
                value={hasVariableLevels ? localLevel : 0}
                onChange={(e) => setLocalLevel(Number(e.target.value))}
                onMouseUp={() => {
                  if (hasVariableLevels && ancMode) {
                    handleSetAnc(ancMode, localLevel);
                  }
                }}
                onTouchEnd={() => {
                  if (hasVariableLevels && ancMode) {
                    handleSetAnc(ancMode, localLevel);
                  }
                }}
                onKeyUp={(e) => {
                  if (
                    hasVariableLevels &&
                    ancMode &&
                    (e.key === 'ArrowLeft' ||
                      e.key === 'ArrowRight' ||
                      e.key === 'ArrowUp' ||
                      e.key === 'ArrowDown')
                  ) {
                    handleSetAnc(ancMode, localLevel);
                  }
                }}
                className="qcy-range w-full"
              />

              {hasVariableLevels && (
                <div className="hidden sm:flex items-center gap-1 shrink-0">
                  {Array.from({ length: ancMaxLevels }, (_, idx) => (
                    <button
                      key={`lvl-${idx + 1}`}
                      type="button"
                      onClick={() => {
                        setLocalLevel(idx);
                        if (ancMode) handleSetAnc(ancMode, idx);
                      }}
                      className={`h-7 w-7 rounded-md text-[12px] font-semibold tabular-nums transition-colors duration-150 cursor-pointer ${
                        localLevel === idx
                          ? 'bg-[#B69A63] text-[#1C1915] border border-[#755C2E]'
                          : 'bg-[#FFF9EF] text-[#5C5449] border border-[#E5DAC6] hover:border-[#B69A63]'
                      }`}
                      aria-label={th.selectLevelAria(idx + 1)}
                    >
                      {idx + 1}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>

        <section
          aria-labelledby="heading-daily-controls"
          className="pt-6 border-t border-[#E5DAC6]"
        >
          <div className="mb-2 flex items-baseline justify-between">
            <h2
              id="heading-daily-controls"
              className="font-editorial text-[21px] font-normal text-[#1C1915]"
            >
              {th.behaviorTitle}
            </h2>
            <button
              type="button"
              onClick={() => onNavigateTab('settings')}
              className="text-[12px] font-medium text-[#755C2E] hover:text-[#1C1915] transition-colors duration-150 cursor-pointer"
            >
              {th.moreSettings}
            </button>
          </div>

          <div className="divide-y divide-[#E5DAC6]">
            <TactileSwitch
              id="sw-game-mode"
              checked={gameMode}
              disabled={!connected}
              label={th.gameTitle}
              description={th.gameDesc}
              icon={<GameController size={19} weight="regular" />}
              onChange={(enabled) => onAction('set_game_mode', { enabled })}
            />
            <TactileSwitch
              id="sw-sleep-mode"
              checked={sleepMode}
              disabled={!connected}
              label={th.sleepTitle}
              description={th.sleepDesc}
              icon={<Moon size={19} weight="regular" />}
              onChange={(enabled) => onAction('set_sleep_mode', { enabled })}
            />
            <TactileSwitch
              id="sw-inear-mode"
              checked={inEarDetection}
              disabled={!connected}
              label={th.inEarTitle}
              description={th.inEarDesc}
              icon={<Headphones size={19} weight="regular" />}
              onChange={(enabled) => onAction('set_in_ear', { enabled })}
            />
          </div>
        </section>
      </div>
    </div>
  );
}
