export type LangCode = 'en' | 'pt';

export type AncModeId =
  | 'off'
  | 'adaptive'
  | 'indoor'
  | 'commuting'
  | 'noisy'
  | 'anti_wind'
  | 'transparency';

export interface DiscoveredDeviceDto {
  u64Address: string;
  address: string;
  name: string;
  vendorId: number;
  rssi: number;
  source: string;
}

export interface BatteryDto {
  left: number;
  right: number;
  caseLevel: number | null;
  leftCharging: boolean;
  rightCharging: boolean;
  caseCharging: boolean;
}

export interface EqBandDto {
  freqHz: number;
  gainDb: number;
}

export interface CatalogDto {
  eqPresets: { id: number; label: string }[];
  eqFrequencies: number[];
  autoOffPresets: { minutes: number; label: string }[];
  keyGestures: { name: string; leftId: number; rightId: number }[];
  keyFunctions: { id: number; label: string }[];
}

export interface QcyAppState {
  language?: LangCode;
  connected: boolean;
  busy: boolean;
  statusText: string;
  errorText: string;
  startupEnabled: boolean;
  device: DiscoveredDeviceDto | null;
  discoveredDevices: DiscoveredDeviceDto[];
  battery: BatteryDto | null;
  firmware: string | null;
  ancMode: AncModeId | null;
  ancLevel: number;
  ancMaxLevels: number;
  gameMode: boolean;
  sleepMode: boolean;
  inEarDetection: boolean;
  ldac: boolean;
  dualDevice: boolean;
  spatialAudio: boolean;
  windDetection: boolean;
  findEarbuds: boolean;
  soundBalance: number;
  autoOffMinutes: number;
  eqPresetIndex: number;
  eqBands: EqBandDto[];
  keyFunctions: Record<string, number>;
  catalog: CatalogDto;
}
