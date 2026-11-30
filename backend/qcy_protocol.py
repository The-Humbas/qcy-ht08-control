from __future__ import annotations

import struct
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Sequence, Tuple

MAIN_SERVICE_UUID = "0000a001-0000-1000-8000-00805f9b34fb"
CHAR_COMMAND_UUID = "00001001-0000-1000-8000-00805f9b34fb"
CHAR_NOTIFY_UUID = "00001002-0000-1000-8000-00805f9b34fb"
CHAR_FIRMWARE_UUID = "00000007-0000-1000-8000-00805f9b34fb"
CHAR_BATTERY_UUID = "00000008-0000-1000-8000-00805f9b34fb"
CHAR_EQ_UUID = "0000000b-0000-1000-8000-00805f9b34fb"
CHAR_KEY_FUNC_UUID = "0000000d-0000-1000-8000-00805f9b34fb"

QCY_COMPANY_ID = 0x521C
HT08_VENDOR_IDS = frozenset({19785, 19786, 19790})

KNOWN_PRODUCTS: Dict[int, str] = {
    19785: "QCY HT08",
    19786: "QCY MeloBuds Pro (HT08)",
    19790: "QCY HT08 MeloBuds Pro Plus",
    21020: "QCY MeloBuds",
    23155: "QCY MeloBuds Neo",
    23872: "QCY MeloBuds N70",
    23877: "QCY MeloBuds N70",
}

# Opcodes 0x23 (LDAC) e 0x24 (Multiponto) reiniciam o rádio do fone após escrita.
REBOOT_OPCODES = frozenset({0x23, 0x24})

# O firmware 2.0.6 do HT08 retorna 0xFFFF para desligamento automático inativo;
# tabelas públicas de outros modelos usam o sentinela 50000.
AUTO_OFF_DISABLED = 0xFFFF
AUTO_OFF_PRESETS: List[Tuple[int, str]] = [
    (AUTO_OFF_DISABLED, "Nunca"),
    (30, "30 minutos"),
    (60, "60 minutos"),
    (90, "90 minutos"),
    (120, "120 minutos"),
]


def normalize_auto_off_minutes(minutes: int) -> int:
    if minutes == 0 or minutes >= 50000:
        return AUTO_OFF_DISABLED
    return minutes


HT08_EQ_PRESETS: List[Tuple[int, str]] = [
    (0, "Espacial"),
    (1, "Padrão"),
    (2, "Pop"),
    (3, "Graves Pesados"),
    (4, "Rock"),
    (5, "Suave"),
    (6, "Clássico"),
]
CUSTOM_EQ_PRESET_INDEX = 8
HT08_EQ_FREQUENCIES: List[int] = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
HT08_EQ_LIMIT_DB = 8.0

KEY_LEFT_SINGLE = 0x01
KEY_RIGHT_SINGLE = 0x02
KEY_LEFT_DOUBLE = 0x03
KEY_RIGHT_DOUBLE = 0x04
KEY_LEFT_TRIPLE = 0x05
KEY_RIGHT_TRIPLE = 0x06
KEY_LEFT_LONG = 0x07
KEY_RIGHT_LONG = 0x08

HT08_KEY_GESTURES: List[Tuple[str, int, int]] = [
    ("1 Toque", KEY_LEFT_SINGLE, KEY_RIGHT_SINGLE),
    ("2 Toques", KEY_LEFT_DOUBLE, KEY_RIGHT_DOUBLE),
    ("3 Toques", KEY_LEFT_TRIPLE, KEY_RIGHT_TRIPLE),
    ("Toque Longo", KEY_LEFT_LONG, KEY_RIGHT_LONG),
]

HT08_KEY_FUNCTIONS: List[Tuple[int, str]] = [
    (0x00, "Desativado"),
    (0x01, "Reproduzir / Pausar"),
    (0x02, "Faixa Anterior"),
    (0x03, "Próxima Faixa"),
    (0x04, "Assistente de Voz"),
    (0x05, "Aumentar Volume"),
    (0x06, "Diminuir Volume"),
    (0x07, "Modo Jogo"),
    (0x08, "Alternar ANC"),
]


def product_title_for_vendor(vendor_id: int) -> str:
    return KNOWN_PRODUCTS.get(vendor_id, f"QCY Device ({vendor_id})")


def is_ht08_name(name: Optional[str]) -> bool:
    if not name:
        return False
    low = name.lower()
    return (
        "ht08" in low
        or "melobuds pro" in low
        or ("qcy" in low and ("melobuds" in low or "ht08" in low or "pro" in low))
    )


def is_qcy_name(name: Optional[str]) -> bool:
    if not name:
        return False
    low = name.lower()
    return "qcy" in low or "ht08" in low or "melobuds" in low


def derive_ble_random_candidates_from_classic(classic_u64: int) -> List[int]:
    # O HT08 para de anunciar pacotes BLE ~2 min após sair do estojo, mas mantém
    # o GATT A001 acessível num endereço Static Random derivado de ((classic | 0x400000000000) + 1).
    candidates: List[int] = []
    for mask in (0x400000000000, 0xC00000000000):
        base = classic_u64 | mask
        for delta in (1, 0, -1, 2):
            cand = (base + delta) & 0xFFFFFFFFFFFF
            if cand not in candidates:
                candidates.append(cand)
    return candidates


def pack_command(opcode: int, parameters: Sequence[int] = ()) -> bytes:
    params = bytes(parameters)
    body = bytes([opcode & 0xFF, len(params)]) + params
    return bytes([0xFF, len(body)]) + body


def parse_packet(data: Sequence[int]) -> List[Tuple[int, bytes]]:
    raw = bytes(data)
    if len(raw) < 4 or raw[0] != 0xFF:
        return []
    body_len = raw[1]
    if body_len + 2 != len(raw):
        return []

    commands: List[Tuple[int, bytes]] = []
    offset = 2
    while offset + 2 <= len(raw):
        opcode = raw[offset]
        param_len = raw[offset + 1]
        offset += 2
        if offset + param_len > len(raw):
            break
        commands.append((opcode, raw[offset : offset + param_len]))
        offset += param_len
    return commands


def toggle_from_byte(b: int) -> bool:
    return b == 0x01


@dataclass(frozen=True)
class QcyAdvertisement:
    vendor_id: int
    left_battery: int
    right_battery: int
    box_battery: int
    left_charging: bool
    right_charging: bool
    box_charging: bool
    control_mac: str

    @classmethod
    def parse(cls, data: Sequence[int]) -> Optional["QcyAdvertisement"]:
        raw = bytes(data)
        if len(raw) < 8:
            return None
        vendor_id = (raw[0] << 8) | raw[1]
        left = raw[5]
        right = raw[6]
        box = raw[7]
        control_mac = ""
        if len(raw) >= 17:
            mac_bytes = [raw[12], raw[11], raw[13], raw[16], raw[15], raw[14]]
            control_mac = ":".join(f"{b:02X}" for b in mac_bytes)
        return cls(
            vendor_id=vendor_id,
            left_battery=min(left & 0x7F, 100),
            right_battery=min(right & 0x7F, 100),
            box_battery=min(box & 0x7F, 100),
            left_charging=bool(left & 0x80),
            right_charging=bool(right & 0x80),
            box_charging=bool(box & 0x80),
            control_mac=control_mac,
        )


def _valid_case_level(raw: int) -> Optional[int]:
    if raw <= 0 or raw > 100:
        return None
    return raw


@dataclass(frozen=True)
class BatteryLevels:
    left: int = 0
    right: int = 0
    case_level: Optional[int] = None
    left_charging: bool = False
    right_charging: bool = False
    case_charging: bool = False

    @classmethod
    def from_advertisement(cls, adv: QcyAdvertisement) -> "BatteryLevels":
        # O estojo do HT08 não possui telemetria BLE própria; o 3º byte vem zerado.
        has_case = adv.vendor_id not in HT08_VENDOR_IDS
        return cls(
            left=adv.left_battery,
            right=adv.right_battery,
            case_level=_valid_case_level(adv.box_battery) if has_case else None,
            left_charging=adv.left_charging,
            right_charging=adv.right_charging,
            case_charging=adv.box_charging if has_case else False,
        )

    @classmethod
    def from_bytes(cls, data: Sequence[int], supports_case: bool = False) -> "BatteryLevels":
        raw = bytes(data)
        if not raw:
            return cls()
        left = min(raw[0] & 0x7F, 100)
        right = min(raw[1] & 0x7F, 100) if len(raw) > 1 else 0
        case_level = _valid_case_level(raw[2] & 0x7F) if (supports_case and len(raw) > 2) else None
        return cls(
            left=left,
            right=right,
            case_level=case_level,
            left_charging=bool(raw[0] & 0x80),
            right_charging=bool(len(raw) > 1 and (raw[1] & 0x80)),
            case_charging=bool(supports_case and len(raw) > 2 and (raw[2] & 0x80)),
        )

    def merged_with(
        self,
        adv: Optional[QcyAdvertisement] = None,
        keep_case_from: Optional["BatteryLevels"] = None,
    ) -> "BatteryLevels":
        supports_case = adv is not None and adv.vendor_id not in HT08_VENDOR_IDS
        adv_case = _valid_case_level(adv.box_battery) if (adv and supports_case) else None
        merged_case = (
            self.case_level
            if self.case_level is not None
            else (
                keep_case_from.case_level
                if (keep_case_from and keep_case_from.case_level is not None)
                else adv_case
            )
        )
        case_from_adv = adv is not None and merged_case == adv_case and adv_case is not None
        return BatteryLevels(
            left=self.left,
            right=self.right,
            case_level=merged_case,
            left_charging=self.left_charging,
            right_charging=self.right_charging,
            case_charging=self.case_charging or (case_from_adv and adv.box_charging),
        )


@dataclass(frozen=True)
class FirmwareVersion:
    left: str
    right: Optional[str] = None

    @classmethod
    def from_bytes(cls, data: Sequence[int]) -> "FirmwareVersion":
        raw = bytes(data)
        if len(raw) == 3:
            return cls(left=f"{raw[0]}.{raw[1]}.{raw[2]}")
        if len(raw) >= 6:
            return cls(
                left=f"{raw[0]}.{raw[1]}.{raw[2]}",
                right=f"{raw[3]}.{raw[4]}.{raw[5]}",
            )
        return cls(left="Desconhecida")

    def display(self) -> str:
        if self.right and self.right != self.left:
            return f"E: {self.left} / D: {self.right}"
        return self.left


class AncMode(Enum):
    OFF = "off"
    ADAPTIVE = "adaptive"
    INDOOR = "indoor"
    COMMUTING = "commuting"
    NOISY = "noisy"
    ANTI_WIND = "anti_wind"
    TRANSPARENCY = "transparency"

    @property
    def label_pt(self) -> str:
        return {
            AncMode.OFF: "Normal (Desligado)",
            AncMode.ADAPTIVE: "Adaptativo",
            AncMode.INDOOR: "Interno",
            AncMode.COMMUTING: "Transporte",
            AncMode.NOISY: "Barulhento",
            AncMode.ANTI_WIND: "Anti-Vento",
            AncMode.TRANSPARENCY: "Transparência",
        }[self]

    @property
    def base_packed(self) -> int:
        return {
            AncMode.OFF: 131072,
            AncMode.INDOOR: 65792,
            AncMode.COMMUTING: 66048,
            AncMode.NOISY: 66304,
            AncMode.ANTI_WIND: 66560,
            AncMode.ADAPTIVE: 66816,
            AncMode.TRANSPARENCY: 196864,
        }[self]

    @property
    def levels(self) -> int:
        if self in (AncMode.INDOOR, AncMode.COMMUTING, AncMode.NOISY):
            return 3
        if self == AncMode.TRANSPARENCY:
            return 7
        return 1

    @property
    def default_level(self) -> int:
        if self in (AncMode.INDOOR, AncMode.COMMUTING, AncMode.NOISY):
            return 2
        if self == AncMode.TRANSPARENCY:
            return 4
        return 0

    def packed_at(self, level: Optional[int] = None) -> int:
        lvl = self.default_level if level is None else max(0, min(level, self.levels - 1))
        return self.base_packed + lvl

    @classmethod
    def from_ack(cls, mode: int, sub_scene: int, noise: int) -> Optional["AncMode"]:
        for m in cls:
            m_mode, m_sub, _ = unpack_packed(m.base_packed)
            if m_mode == mode and m_sub == sub_scene and noise < m.levels:
                return m
        if mode == 3 and sub_scene in (1, 2):
            return cls.TRANSPARENCY
        if mode == 2 and sub_scene == 0 and noise == 0:
            return cls.OFF
        if mode == 1 and sub_scene == 1:
            return cls.INDOOR
        if mode == 1 and sub_scene == 2:
            return cls.COMMUTING
        if mode == 1 and sub_scene == 3:
            return cls.NOISY
        if mode == 1 and sub_scene == 4:
            return cls.ANTI_WIND
        if mode == 1 and sub_scene == 5:
            return cls.ADAPTIVE
        return None

    @classmethod
    def from_simple_mode(cls, mode: int) -> Optional["AncMode"]:
        return {
            0: cls.OFF,
            1: cls.INDOOR,
            2: cls.COMMUTING,
            3: cls.TRANSPARENCY,
        }.get(mode)


def unpack_packed(packed: int) -> Tuple[int, int, int]:
    return ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)


def build_anc_command(mode: AncMode, level: Optional[int] = None) -> bytes:
    m, sub, noise = unpack_packed(mode.packed_at(level))
    # No nível 0 de transparência, o firmware do HT08 espera sub_scene = 2 em vez de 1.
    if m == 3 and sub == 1 and noise == 0:
        sub = 2
    return pack_command(0x17, [m, sub, noise])


def build_request_data_command(cmd_id: int) -> bytes:
    return pack_command(0xFE, [cmd_id & 0xFF])


def build_toggle_command(opcode: int, enabled: bool) -> bytes:
    return pack_command(opcode, [0x01 if enabled else 0x02])


def build_game_mode_command(enabled: bool) -> bytes:
    return build_toggle_command(0x09, enabled)


def build_sleep_mode_command(enabled: bool) -> bytes:
    return build_toggle_command(0x10, enabled)


def build_in_ear_detection_command(enabled: bool) -> bytes:
    return build_toggle_command(0x06, enabled)


@dataclass(frozen=True)
class WearingDetectionState:
    enabled: bool = False
    music_action: int = 0x01
    anc_action: int = 0x01
    tone_byte: Optional[int] = 0x00

    @classmethod
    def parse(cls, params: Sequence[int]) -> Optional["WearingDetectionState"]:
        if len(params) not in (3, 4):
            return None
        return cls(
            enabled=params[0] == 0x01,
            music_action=params[1],
            anc_action=params[2],
            tone_byte=params[3] if len(params) == 4 else None,
        )

    def build_set_command(self, enabled: bool) -> bytes:
        # Preserva os bytes de ação de música/ANC retornados pelo fone na leitura prévia de 0x2C.
        state_byte = 0x01 if enabled else 0x02
        if self.tone_byte is not None:
            tone_out = 0x01 if self.tone_byte == 0x01 else 0x02
            return pack_command(0x2C, [state_byte, self.music_action, self.anc_action, tone_out])
        return pack_command(0x2C, [state_byte, self.music_action, self.anc_action])


def build_ldac_command(enabled: bool) -> bytes:
    return build_toggle_command(0x23, enabled)


def build_dual_device_command(enabled: bool) -> bytes:
    return build_toggle_command(0x24, enabled)


def build_spatial_audio_command(enabled: bool) -> bytes:
    return build_toggle_command(0x2D, enabled)


def build_wind_detection_command(enabled: bool) -> bytes:
    return build_toggle_command(0x2A, enabled)


def build_find_earbuds_command(enabled: bool) -> bytes:
    return pack_command(0x05, [0x01 if enabled else 0x00])


def build_sound_balance_command(value: int) -> bytes:
    clamped = max(0, min(100, int(value)))
    return pack_command(0x16, [clamped])


def build_volume_command(left: int, right: int) -> bytes:
    return pack_command(0x08, [max(0, min(100, left)), max(0, min(100, right)), 0x00])


def build_power_off_command(minutes: int) -> bytes:
    m = max(0, min(0xFFFF, int(minutes)))
    return pack_command(0x14, [m & 0xFF, (m >> 8) & 0xFF, 0x00, 0x00])


def parse_power_off_minutes(params: Sequence[int]) -> int:
    if len(params) < 2:
        return AUTO_OFF_DISABLED
    return normalize_auto_off_minutes(params[0] | (params[1] << 8))


def build_rename_command(name: str) -> bytes:
    encoded = name.strip().encode("utf-8")[:32]
    return pack_command(0x18, encoded)


def build_reset_default_command() -> bytes:
    return pack_command(0x01, [])


def build_factory_reset_command() -> bytes:
    return pack_command(0x03, [])


@dataclass
class EqBand:
    freq_hz: int
    gain_db: float = 0.0
    q: float = 1.0
    band_type: int = 0


@dataclass
class EqParams:
    preset_index: int = 1
    master_gain_db: float = 0.0
    bands: List[EqBand] = field(
        default_factory=lambda: [EqBand(freq_hz=f) for f in HT08_EQ_FREQUENCIES]
    )


def default_eq_params(preset_index: int = 1) -> EqParams:
    return EqParams(
        preset_index=preset_index,
        master_gain_db=0.0,
        bands=[EqBand(freq_hz=f, gain_db=0.0, q=1.0, band_type=0) for f in HT08_EQ_FREQUENCIES],
    )


def _clamp_gain_centidb(db: float, limit: float = HT08_EQ_LIMIT_DB) -> int:
    centidb = round(db * 100)
    lim = round(min(limit, 12.7) * 100)
    return max(-lim, min(lim, centidb))


def build_eq_direct_preset(preset_index: int) -> bytes:
    return bytes([preset_index & 0xFF])


def build_eq_preset_select_command(preset_index: int) -> bytes:
    return pack_command(0x22, [preset_index & 0xFF, 0x00, 0x00])


def build_eq_v2_body(params: EqParams, gain_limit_db: float = HT08_EQ_LIMIT_DB) -> bytes:
    out = bytearray([params.preset_index & 0xFF])
    out += struct.pack("<h", round(params.master_gain_db * 100))
    for band in params.bands:
        out += struct.pack("<H", band.freq_hz)
        out += struct.pack("<h", _clamp_gain_centidb(band.gain_db, gain_limit_db))
        out += struct.pack("<H", round(band.q * 100))
        out.append(band.band_type & 0xFF)
    return bytes(out)


def build_eq_v2_command(params: EqParams, gain_limit_db: float = HT08_EQ_LIMIT_DB) -> bytes:
    return pack_command(0x22, build_eq_v2_body(params, gain_limit_db))


def parse_eq_char_simple(data: Sequence[int]) -> Optional[EqParams]:
    raw = bytes(data)
    if len(raw) == 11:
        preset_index = raw[0]
        bands = [
            EqBand(
                freq_hz=HT08_EQ_FREQUENCIES[i],
                gain_db=float(struct.unpack("b", bytes([raw[i + 1]]))[0]),
                q=1.0,
                band_type=0,
            )
            for i in range(10)
        ]
        return EqParams(preset_index=preset_index, master_gain_db=0.0, bands=bands)
    return None


def parse_eq_v2_params(params: Sequence[int]) -> Optional[EqParams]:
    raw = bytes(params)
    if len(raw) < 10:
        return None
    preset_index = raw[0]
    master_gain = struct.unpack_from("<h", raw, 1)[0] / 100.0
    bands: List[EqBand] = []
    offset = 3
    while offset + 7 <= len(raw):
        freq, gain_raw, q_raw, band_type = struct.unpack_from("<HhHB", raw, offset)
        offset += 7
        # Slots paramétricos não utilizados vêm preenchidos com band_type=0xFF e freq=0.
        if band_type == 0xFF or freq == 0:
            continue
        bands.append(EqBand(freq_hz=freq, gain_db=gain_raw / 100.0, q=q_raw / 100.0, band_type=band_type))
    if not bands:
        return EqParams(
            preset_index=preset_index,
            master_gain_db=master_gain,
            bands=[EqBand(freq_hz=f) for f in HT08_EQ_FREQUENCIES],
        )
    return EqParams(preset_index=preset_index, master_gain_db=master_gain, bands=bands)


def parse_eq_v1_params(params: Sequence[int]) -> Optional[EqParams]:
    raw = bytes(params)
    if len(raw) < 9:
        return None
    preset_index = raw[0]
    master_gain = struct.unpack_from("<h", raw, 1)[0] / 100.0
    bands: List[EqBand] = []
    offset = 3
    while offset + 6 <= len(raw):
        freq, gain_raw, q_raw = struct.unpack_from("<HhH", raw, offset)
        offset += 6
        if freq == 0:
            continue
        bands.append(EqBand(freq_hz=freq, gain_db=gain_raw / 100.0, q=q_raw / 100.0, band_type=0))
    if not bands:
        return None
    return EqParams(preset_index=preset_index, master_gain_db=master_gain, bands=bands)


def parse_eq_data(data: Sequence[int]) -> Optional[EqParams]:
    raw = bytes(data)
    if len(raw) == 11:
        return parse_eq_char_simple(raw)
    rem = len(raw) - 3
    if rem >= 7 and rem % 7 == 0:
        return parse_eq_v2_params(raw)
    if rem >= 6 and rem % 6 == 0:
        return parse_eq_v1_params(raw)
    return parse_eq_v2_params(raw) or parse_eq_v1_params(raw)


def parse_key_function_data(data: Sequence[int]) -> Dict[int, int]:
    raw = bytes(data)
    mapping: Dict[int, int] = {}
    for i in range(0, len(raw) - 1, 2):
        k = raw[i]
        # A característica 000d possui tamanho fixo de 20 bytes e preenche a cauda com 0x00.
        if k == 0x00:
            continue
        mapping[k] = raw[i + 1]
    return mapping


def serialize_key_functions(mappings: Dict[int, int]) -> bytes:
    out = bytearray()
    for key in sorted(k for k in mappings.keys() if k != 0x00):
        out.append(key & 0xFF)
        out.append(mappings[key] & 0xFF)
    return bytes(out)
