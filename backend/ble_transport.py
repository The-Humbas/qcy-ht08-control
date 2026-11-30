from __future__ import annotations

import asyncio
import ctypes
import json
import threading
import time
import uuid as uuid_mod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from winrt.windows.devices.bluetooth import (
    BluetoothAddressType,
    BluetoothCacheMode,
    BluetoothConnectionStatus,
    BluetoothDevice,
    BluetoothLEDevice,
)
from winrt.windows.devices.bluetooth.advertisement import (
    BluetoothLEAdvertisementWatcher,
    BluetoothLEScanningMode,
)
from winrt.windows.devices.bluetooth.genericattributeprofile import (
    GattCharacteristic,
    GattCharacteristicProperties,
    GattClientCharacteristicConfigurationDescriptorValue,
    GattCommunicationStatus,
    GattDeviceService,
    GattWriteOption,
)
from winrt.windows.devices.enumeration import DeviceInformation
from winrt.windows.storage.streams import DataReader, DataWriter

from backend.qcy_protocol import (
    AUTO_OFF_DISABLED,
    CHAR_BATTERY_UUID,
    CHAR_COMMAND_UUID,
    CHAR_EQ_UUID,
    CHAR_FIRMWARE_UUID,
    CHAR_KEY_FUNC_UUID,
    CHAR_NOTIFY_UUID,
    CUSTOM_EQ_PRESET_INDEX,
    HT08_EQ_FREQUENCIES,
    HT08_VENDOR_IDS,
    MAIN_SERVICE_UUID,
    QCY_COMPANY_ID,
    REBOOT_OPCODES,
    AncMode,
    BatteryLevels,
    EqBand,
    EqParams,
    FirmwareVersion,
    QcyAdvertisement,
    WearingDetectionState,
    build_anc_command,
    build_dual_device_command,
    build_eq_direct_preset,
    build_eq_preset_select_command,
    build_eq_v2_command,
    build_factory_reset_command,
    build_find_earbuds_command,
    build_game_mode_command,
    build_ldac_command,
    build_power_off_command,
    build_rename_command,
    build_request_data_command,
    build_reset_default_command,
    build_sleep_mode_command,
    build_sound_balance_command,
    build_spatial_audio_command,
    build_wind_detection_command,
    default_eq_params,
    derive_ble_random_candidates_from_classic,
    is_ht08_name,
    is_qcy_name,
    parse_eq_data,
    parse_eq_v1_params,
    parse_eq_v2_params,
    parse_key_function_data,
    parse_packet,
    parse_power_off_minutes,
    product_title_for_vendor,
    serialize_key_functions,
    toggle_from_byte,
)
from backend.i18n import ANC_MODE_NAMES, LangCode, detect_default_language, tr
from backend.runtime_env import RuntimeSettings

UUID_MAIN = uuid_mod.UUID(MAIN_SERVICE_UUID)
UUID_CMD = uuid_mod.UUID(CHAR_COMMAND_UUID)
UUID_NOTIFY = uuid_mod.UUID(CHAR_NOTIFY_UUID)
UUID_FW = uuid_mod.UUID(CHAR_FIRMWARE_UUID)
UUID_BAT = uuid_mod.UUID(CHAR_BATTERY_UUID)
UUID_EQ = uuid_mod.UUID(CHAR_EQ_UUID)
UUID_KEY = uuid_mod.UUID(CHAR_KEY_FUNC_UUID)


def format_u64_mac(addr: int) -> str:
    return ":".join(f"{(addr >> (8 * i)) & 0xFF:02X}" for i in reversed(range(6)))


def _read_ibuffer(ibuf) -> bytes:
    if ibuf is None:
        return b""
    reader = DataReader.from_buffer(ibuf)
    length = reader.unconsumed_buffer_length
    if length <= 0:
        return b""
    buf = bytearray(length)
    reader.read_bytes(buf)
    return bytes(buf)


def _make_ibuffer(data: bytes):
    writer = DataWriter()
    writer.write_bytes(data)
    return writer.detach_buffer()


@dataclass
class DiscoveredQcyDevice:
    u64_address: int
    address_type: int = int(BluetoothAddressType.RANDOM)
    name: str = "QCY MeloBuds Pro (HT08)"
    vendor_id: int = 19786
    rssi: int = -55
    advertisement: Optional[QcyAdvertisement] = None
    source: str = "winrt"

    @property
    def address(self) -> str:
        return format_u64_mac(self.u64_address)

    @property
    def display_name(self) -> str:
        if self.name and self.name.upper() != self.address.upper():
            return self.name
        return product_title_for_vendor(self.vendor_id)


@dataclass
class DeviceState:
    connected: bool = False
    busy: bool = False
    status_text: str = "Desconectado"
    error_text: str = ""
    device: Optional[DiscoveredQcyDevice] = None
    battery: Optional[BatteryLevels] = None
    firmware: Optional[FirmwareVersion] = None
    anc_mode: Optional[AncMode] = None
    anc_level: int = 0
    game_mode: bool = False
    sleep_mode: bool = False
    in_ear_detection: bool = False
    wearing_state: Optional[WearingDetectionState] = None
    ldac: bool = False
    dual_device: bool = False
    spatial_audio: bool = False
    wind_detection: bool = False
    find_earbuds: bool = False
    sound_balance: int = 50
    auto_off_minutes: int = AUTO_OFF_DISABLED
    eq_preset_index: int = 1
    eq_params: EqParams = field(default_factory=default_eq_params)
    key_functions: Dict[int, int] = field(default_factory=dict)


class QcyBleManager:
    def __init__(
        self,
        on_state_change: Callable[[DeviceState], None],
        settings: Optional[RuntimeSettings] = None,
    ) -> None:
        self._on_state_change = on_state_change
        self._settings = settings or RuntimeSettings.from_env()
        self._config_file: Path = self._settings.config_dir / "config.json"
        cfg = self._load_config()
        saved_lang = cfg.get("language")
        self.language: LangCode = (
            saved_lang if saved_lang in ("en", "pt") else detect_default_language()
        )
        self.state = DeviceState(status_text=tr("disconnected", self.language))

        self._ble_dev: Optional[BluetoothLEDevice] = None
        self._gatt_svc: Optional[GattDeviceService] = None
        self._chars: Dict[uuid_mod.UUID, GattCharacteristic] = {}
        self._notify_token = None
        self._bat_notify_token = None
        self._conn_token = None

        self._pending_reconnect = False
        self._discovered: List[DiscoveredQcyDevice] = []
        self._battery_task: Optional[asyncio.Task] = None
        self._bg_watcher: Optional[BluetoothLEAdvertisementWatcher] = None
        self._bg_watcher_token = None
        self._last_auto_attempt = 0.0

        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, name="qcy-winrt-ble", daemon=True)
        self._thread.start()

    def _run_loop(self) -> None:
        # Threads secundárias precisam inicializar MTA explicitamente para receber callbacks WinRT.
        try:
            ctypes.windll.ole32.CoInitializeEx(None, 0)
        except Exception:
            pass
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def _load_config(self) -> dict:
        try:
            if self._config_file.exists():
                return json.loads(self._config_file.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {}

    def _save_config(self, data: dict) -> None:
        try:
            self._config_file.parent.mkdir(parents=True, exist_ok=True)
            self._config_file.write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        except Exception:
            pass

    def submit(self, coro) -> asyncio.Future:
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    def shutdown(self) -> None:
        try:
            fut = self.submit(self.disconnect_async())
            fut.result(timeout=3.0)
        except Exception:
            pass
        try:
            self._loop.call_soon_threadsafe(self._loop.stop)
        except Exception:
            pass

    def _emit(self) -> None:
        try:
            self._on_state_change(self.state)
        except Exception:
            pass

    def set_language(self, lang: str) -> None:
        normalized: LangCode = "en" if lang == "en" else "pt"
        self.language = normalized
        cfg = self._load_config()
        cfg["language"] = normalized
        self._save_config(cfg)
        if self.state.connected and self.state.device:
            self.state.status_text = tr(
                "connected", normalized, name=self.state.device.display_name
            )
            self.state.error_text = ""
        elif not self.state.busy:
            if self.state.error_text:
                self.state.status_text = tr("awaiting_ble", normalized)
                self.state.error_text = tr("ble_sleeping_hint", normalized)
            else:
                self.state.status_text = tr("disconnected", normalized)
        self._emit()

    @property
    def discovered_devices(self) -> List[DiscoveredQcyDevice]:
        return list(self._discovered)

    async def scan_async(self, watcher_seconds: Optional[float] = None) -> List[DiscoveredQcyDevice]:
        scan_window = (
            watcher_seconds if watcher_seconds is not None else self._settings.ble_scan_seconds
        )
        self.state.busy = True
        self.state.error_text = ""
        self.state.status_text = tr("scanning", self.language)
        self._emit()

        found: Dict[int, DiscoveredQcyDevice] = {}

        cfg = self._load_config()
        saved_u64 = cfg.get("last_u64_address")
        if isinstance(saved_u64, int) and saved_u64 > 0:
            found[saved_u64] = DiscoveredQcyDevice(
                u64_address=saved_u64,
                address_type=int(cfg.get("last_address_type", int(BluetoothAddressType.RANDOM))),
                name=cfg.get("last_name", "QCY MeloBuds Pro (HT08)"),
                vendor_id=int(cfg.get("last_vendor_id", 19786)),
                rssi=-45,
                source="saved",
            )

        # Consulta apenas pairing_state=True; pairing_state=False dispara inquiry de 30s no Windows.
        try:
            sel = BluetoothLEDevice.get_device_selector_from_pairing_state(True)
            infos = await DeviceInformation.find_all_async_aqs_filter(sel)
            for info in infos:
                if not is_qcy_name(info.name):
                    continue
                try:
                    dev = await BluetoothLEDevice.from_id_async(info.id)
                    if not dev:
                        continue
                    u64 = dev.bluetooth_address
                    atype = int(dev.bluetooth_address_type)
                    name = dev.name or info.name or "QCY MeloBuds Pro"
                    dev.close()
                    found[u64] = DiscoveredQcyDevice(
                        u64_address=u64,
                        address_type=atype,
                        name=name,
                        vendor_id=19786,
                        rssi=-48,
                        source="ble-paired",
                    )
                except Exception:
                    continue
        except Exception:
            pass

        try:
            csel = BluetoothDevice.get_device_selector_from_pairing_state(True)
            cinfos = await DeviceInformation.find_all_async_aqs_filter(csel)
            for cinfo in cinfos:
                if not is_qcy_name(cinfo.name):
                    continue
                try:
                    cdev = await BluetoothDevice.from_id_async(cinfo.id)
                    if not cdev:
                        continue
                    classic_u64 = cdev.bluetooth_address
                    cname = cdev.name or cinfo.name or "QCY MeloBuds Pro"
                    is_conn = cdev.connection_status == BluetoothConnectionStatus.CONNECTED
                    cdev.close()
                    for cand_u64 in derive_ble_random_candidates_from_classic(classic_u64):
                        if cand_u64 not in found:
                            found[cand_u64] = DiscoveredQcyDevice(
                                u64_address=cand_u64,
                                address_type=int(BluetoothAddressType.RANDOM),
                                name=cname,
                                vendor_id=19786,
                                rssi=-40 if is_conn else -65,
                                source="classic-derived",
                            )
                        if is_conn:
                            break
                except Exception:
                    continue
        except Exception:
            pass

        try:
            watcher = BluetoothLEAdvertisementWatcher()
            watcher.scanning_mode = BluetoothLEScanningMode.ACTIVE

            def _on_adv(_w, args):
                try:
                    for md in args.advertisement.manufacturer_data:
                        if md.company_id != QCY_COMPANY_ID:
                            continue
                        payload = _read_ibuffer(md.data)
                        qcy_adv = QcyAdvertisement.parse(payload)
                        vid = qcy_adv.vendor_id if qcy_adv else (
                            ((payload[0] << 8) | payload[1]) if len(payload) >= 2 else 19786
                        )
                        u64 = args.bluetooth_address
                        atype = int(args.bluetooth_address_type)
                        local_name = args.advertisement.local_name or product_title_for_vendor(vid)
                        found[u64] = DiscoveredQcyDevice(
                            u64_address=u64,
                            address_type=atype,
                            name=local_name,
                            vendor_id=vid,
                            rssi=args.raw_signal_strength_in_dbm,
                            advertisement=qcy_adv,
                            source="live-adv",
                        )
                except Exception:
                    pass

            tok = watcher.add_received(_on_adv)
            watcher.start()
            wait_time = 1.0 if found else scan_window
            await asyncio.sleep(wait_time)
            watcher.stop()
            watcher.remove_received(tok)
        except Exception:
            pass

        src_order = {"live-adv": 0, "saved": 1, "ble-paired": 2, "classic-derived": 3}

        def _sort_key(d: DiscoveredQcyDevice):
            ht08_prio = 0 if (d.vendor_id in HT08_VENDOR_IDS or is_ht08_name(d.name)) else 1
            return (ht08_prio, src_order.get(d.source, 9), -d.rssi)

        self._discovered = sorted(found.values(), key=_sort_key)
        self.state.busy = False
        if not self._discovered:
            self.state.status_text = tr("not_found", self.language)
        self._emit()
        return self._discovered

    def _start_background_watcher(self) -> None:
        if self._bg_watcher is not None:
            return
        try:
            watcher = BluetoothLEAdvertisementWatcher()
            watcher.scanning_mode = BluetoothLEScanningMode.ACTIVE

            def _on_wake_adv(_w, args):
                if self.state.connected or self.state.busy:
                    return
                now = time.monotonic()
                if now - self._last_auto_attempt < 4.0:
                    return
                try:
                    for md in args.advertisement.manufacturer_data:
                        if md.company_id != QCY_COMPANY_ID:
                            continue
                        payload = _read_ibuffer(md.data)
                        qcy_adv = QcyAdvertisement.parse(payload)
                        vid = qcy_adv.vendor_id if qcy_adv else (
                            ((payload[0] << 8) | payload[1]) if len(payload) >= 2 else 19786
                        )
                        dev = DiscoveredQcyDevice(
                            u64_address=args.bluetooth_address,
                            address_type=int(args.bluetooth_address_type),
                            name=args.advertisement.local_name or product_title_for_vendor(vid),
                            vendor_id=vid,
                            rssi=args.raw_signal_strength_in_dbm,
                            advertisement=qcy_adv,
                            source="live-adv",
                        )
                        self._last_auto_attempt = now
                        asyncio.run_coroutine_threadsafe(self._auto_wake_connect(dev), self._loop)
                        break
                except Exception:
                    pass

            self._bg_watcher_token = watcher.add_received(_on_wake_adv)
            watcher.start()
            self._bg_watcher = watcher
        except Exception:
            self._bg_watcher = None

    def _stop_background_watcher(self) -> None:
        w = self._bg_watcher
        self._bg_watcher = None
        if w is not None:
            try:
                w.stop()
            except Exception:
                pass
            if self._bg_watcher_token is not None:
                try:
                    w.remove_received(self._bg_watcher_token)
                except Exception:
                    pass
        self._bg_watcher_token = None

    async def _auto_wake_connect(self, dev: DiscoveredQcyDevice) -> None:
        if self.state.connected or self.state.busy:
            return
        try:
            await self.connect_async(dev)
        except Exception:
            self._start_background_watcher()

    async def auto_connect_async(self) -> bool:
        devices = await self.scan_async()
        if not devices:
            self._start_background_watcher()
            return False

        for dev in devices[:2]:
            try:
                await self.connect_async(dev)
                self._discovered = [dev] + [
                    d
                    for d in devices
                    if d.u64_address != dev.u64_address and d.source != "classic-derived"
                ]
                self._emit()
                return True
            except Exception:
                continue

        self.state.busy = False
        self.state.connected = False
        self.state.status_text = tr("awaiting_ble", self.language)
        self.state.error_text = tr("ble_sleeping_hint", self.language)
        self._start_background_watcher()
        self._emit()
        return False

    async def connect_async(self, device: DiscoveredQcyDevice) -> None:
        self._stop_background_watcher()
        await self._teardown_link()
        self._pending_reconnect = False
        self.state.busy = True
        self.state.connected = False
        self.state.device = device
        self.state.error_text = ""
        self.state.status_text = tr("connecting", self.language, name=device.display_name)
        if device.advertisement:
            self.state.battery = BatteryLevels.from_advertisement(device.advertisement)
        self._emit()

        addr_types = [BluetoothAddressType(device.address_type)]
        if device.source not in ("classic-derived", "live-adv"):
            alt_type = (
                BluetoothAddressType.PUBLIC
                if device.address_type == int(BluetoothAddressType.RANDOM)
                else BluetoothAddressType.RANDOM
            )
            addr_types.append(alt_type)

        ble_dev: Optional[BluetoothLEDevice] = None
        qcy_svc: Optional[GattDeviceService] = None
        last_status = None
        gatt_timeout = self._settings.gatt_timeout_seconds

        for atype in addr_types:
            try:
                d = await asyncio.wait_for(
                    BluetoothLEDevice.from_bluetooth_address_async(device.u64_address, atype),
                    timeout=3.0,
                )
                if d is None:
                    continue
                for _attempt in range(2):
                    try:
                        # O HT08 rejeita FindByTypeValueRequest direto; exige enumeração completa de serviços primários.
                        sres = await asyncio.wait_for(
                            d.get_gatt_services_async(BluetoothCacheMode.UNCACHED),
                            timeout=gatt_timeout,
                        )
                    except asyncio.TimeoutError:
                        last_status = "BLE em repouso (timeout)"
                        break
                    last_status = sres.status
                    if sres.status == GattCommunicationStatus.SUCCESS and len(sres.services) > 0:
                        svc = next((s for s in sres.services if s.uuid == UUID_MAIN), None)
                        if svc is not None:
                            ble_dev = d
                            qcy_svc = svc
                            device.address_type = int(atype)
                            if d.name:
                                device.name = d.name
                            break
                    await asyncio.sleep(0.3)
                if qcy_svc is not None:
                    break
                d.close()
            except Exception as exc:
                last_status = exc

        if ble_dev is None or qcy_svc is None:
            self.state.busy = False
            self.state.connected = False
            self._start_background_watcher()
            raise RuntimeError(f"Canal BLE indisponível ({last_status})")

        # Mantém o link GATT acordado enquanto a sessão estiver aberta.
        qcy_svc.session.maintain_connection = True

        cres = await qcy_svc.get_characteristics_async(BluetoothCacheMode.UNCACHED)
        if cres.status != GattCommunicationStatus.SUCCESS:
            qcy_svc.session.maintain_connection = False
            qcy_svc.close()
            ble_dev.close()
            self.state.busy = False
            raise RuntimeError(f"Falha ao listar características GATT ({cres.status})")

        chars = {c.uuid: c for c in cres.characteristics}
        if UUID_CMD not in chars or UUID_NOTIFY not in chars:
            qcy_svc.session.maintain_connection = False
            qcy_svc.close()
            ble_dev.close()
            self.state.busy = False
            raise RuntimeError("Características 1001/1002 não encontradas no fone.")

        self._ble_dev = ble_dev
        self._gatt_svc = qcy_svc
        self._chars = chars

        not_ch = chars[UUID_NOTIFY]
        self._notify_token = not_ch.add_value_changed(self._on_gatt_notify)
        sub_st = await not_ch.write_client_characteristic_configuration_descriptor_async(
            GattClientCharacteristicConfigurationDescriptorValue.NOTIFY
        )
        if sub_st != GattCommunicationStatus.SUCCESS:
            await self._teardown_link()
            self.state.busy = False
            raise RuntimeError(f"Falha ao assinar notificações 1002 ({sub_st})")

        if UUID_BAT in chars:
            bat_ch = chars[UUID_BAT]
            if bat_ch.characteristic_properties & GattCharacteristicProperties.NOTIFY:
                try:
                    self._bat_notify_token = bat_ch.add_value_changed(self._on_battery_char_notify)
                    await bat_ch.write_client_characteristic_configuration_descriptor_async(
                        GattClientCharacteristicConfigurationDescriptorValue.NOTIFY
                    )
                except Exception:
                    self._bat_notify_token = None

        self._conn_token = ble_dev.add_connection_status_changed(self._on_conn_status_changed)

        cfg = self._load_config()
        cfg["last_u64_address"] = device.u64_address
        cfg["last_address_type"] = device.address_type
        cfg["last_name"] = device.display_name
        cfg["last_vendor_id"] = device.vendor_id
        self._save_config(cfg)

        self.state.connected = True
        self.state.status_text = tr("reading_state", self.language)
        self._emit()

        await asyncio.sleep(0.12)
        await self.refresh_all_async()

        self.state.busy = False
        self.state.error_text = ""
        self.state.status_text = tr("connected", self.language, name=device.display_name)
        self._emit()

        self._start_battery_loop()

    def _on_conn_status_changed(self, sender: BluetoothLEDevice, _args) -> None:
        try:
            if sender.connection_status == BluetoothConnectionStatus.DISCONNECTED:
                asyncio.run_coroutine_threadsafe(self._handle_disconnected_async(), self._loop)
        except Exception:
            pass

    async def _handle_disconnected_async(self) -> None:
        if self._pending_reconnect:
            await self._reconnect_after_reboot()
            return
        await self._teardown_link()
        self.state.connected = False
        self.state.busy = False
        self.state.status_text = tr("disconnected_waiting", self.language)
        self._start_background_watcher()
        self._emit()

    async def _reconnect_after_reboot(self) -> None:
        dev = self.state.device
        if not dev:
            self._pending_reconnect = False
            return
        self.state.connected = False
        self.state.busy = True
        self.state.status_text = tr("rebooting", self.language)
        self._emit()
        await self._teardown_link()

        for attempt in range(1, 16):
            self.state.status_text = tr("reconnecting_attempt", self.language, attempt=attempt)
            self._emit()
            await asyncio.sleep(2.0)
            try:
                await self.connect_async(dev)
                self._pending_reconnect = False
                return
            except Exception:
                continue

        self._pending_reconnect = False
        self.state.busy = False
        self.state.status_text = tr("reconnect_expired", self.language)
        self._emit()

    async def _teardown_link(self) -> None:
        if self._battery_task and not self._battery_task.done():
            self._battery_task.cancel()
        self._battery_task = None

        if self._notify_token is not None and UUID_NOTIFY in self._chars:
            try:
                self._chars[UUID_NOTIFY].remove_value_changed(self._notify_token)
            except Exception:
                pass
        self._notify_token = None

        if self._bat_notify_token is not None and UUID_BAT in self._chars:
            try:
                self._chars[UUID_BAT].remove_value_changed(self._bat_notify_token)
            except Exception:
                pass
        self._bat_notify_token = None

        if self._conn_token is not None and self._ble_dev is not None:
            try:
                self._ble_dev.remove_connection_status_changed(self._conn_token)
            except Exception:
                pass
        self._conn_token = None

        self._chars.clear()

        if self._gatt_svc is not None:
            try:
                self._gatt_svc.session.maintain_connection = False
            except Exception:
                pass
            try:
                self._gatt_svc.close()
            except Exception:
                pass
        self._gatt_svc = None

        if self._ble_dev is not None:
            try:
                self._ble_dev.close()
            except Exception:
                pass
        self._ble_dev = None

    async def disconnect_async(self) -> None:
        self._pending_reconnect = False
        self._stop_background_watcher()
        await self._teardown_link()
        self.state.connected = False
        self.state.busy = False
        self.state.status_text = tr("disconnected", self.language)
        self._emit()

    def _start_battery_loop(self) -> None:
        if self._battery_task and not self._battery_task.done():
            self._battery_task.cancel()

        async def _loop_fn():
            while self.state.connected and self._ble_dev is not None:
                await asyncio.sleep(60.0)
                try:
                    await self._read_battery()
                    self._emit()
                except Exception:
                    pass

        self._battery_task = self._loop.create_task(_loop_fn())

    async def _read_char(self, char_uuid: uuid_mod.UUID) -> Optional[bytes]:
        ch = self._chars.get(char_uuid)
        if ch is None:
            return None
        res = await ch.read_value_async(BluetoothCacheMode.UNCACHED)
        if res.status != GattCommunicationStatus.SUCCESS:
            return None
        return _read_ibuffer(res.value)

    async def _write_char(self, char_uuid: uuid_mod.UUID, payload: bytes) -> None:
        ch = self._chars.get(char_uuid)
        if ch is None:
            raise RuntimeError("Característica GATT indisponível (fone desconectado).")
        opt = (
            GattWriteOption.WRITE_WITHOUT_RESPONSE
            if (ch.characteristic_properties & GattCharacteristicProperties.WRITE_WITHOUT_RESPONSE)
            else GattWriteOption.WRITE_WITH_RESPONSE
        )
        res = await ch.write_value_with_result_async(_make_ibuffer(payload), opt)
        if res.status != GattCommunicationStatus.SUCCESS:
            raise RuntimeError(f"Falha ao enviar comando Bluetooth ({res.status}).")

    async def _send(self, packet: bytes) -> None:
        await self._write_char(UUID_CMD, packet)

    async def _send_and_refresh(self, opcode: int, packet: bytes) -> None:
        await self._send(packet)
        if opcode in REBOOT_OPCODES:
            self._pending_reconnect = True
            return
        await asyncio.sleep(0.20)
        try:
            await self._send(build_request_data_command(opcode))
        except Exception:
            pass
        await asyncio.sleep(0.15)

    def _on_battery_char_notify(self, _sender, args) -> None:
        try:
            raw = _read_ibuffer(args.characteristic_value)
            if raw:
                supports_case = (
                    self.state.device is not None
                    and self.state.device.vendor_id not in HT08_VENDOR_IDS
                )
                incoming = BatteryLevels.from_bytes(raw, supports_case=supports_case)
                adv = self.state.device.advertisement if self.state.device else None
                self.state.battery = incoming.merged_with(adv, keep_case_from=self.state.battery)
                self._loop.call_soon_threadsafe(self._emit)
        except Exception:
            pass

    def _on_gatt_notify(self, _sender, args) -> None:
        try:
            raw = _read_ibuffer(args.characteristic_value)
            if raw:
                self._loop.call_soon_threadsafe(self._process_notify_bytes, raw)
        except Exception:
            pass

    def _process_notify_bytes(self, data: bytes) -> None:
        for opcode, params in parse_packet(data):
            if opcode == 0x17 and len(params) >= 3:
                mode = AncMode.from_ack(params[0], params[1], params[2])
                if mode is not None:
                    self.state.anc_mode = mode
                    self.state.anc_level = min(params[2], mode.levels - 1)
            elif opcode == 0x0C and params:
                mode = AncMode.from_simple_mode(params[0])
                if mode is not None:
                    self.state.anc_mode = mode
                    self.state.anc_level = mode.default_level
            elif opcode == 0x09 and params:
                self.state.game_mode = toggle_from_byte(params[0])
            elif opcode == 0x10 and params:
                self.state.sleep_mode = toggle_from_byte(params[0])
            elif opcode == 0x2C and len(params) in (3, 4):
                ws = WearingDetectionState.parse(params)
                if ws is not None:
                    self.state.wearing_state = ws
                    self.state.in_ear_detection = ws.enabled
            elif opcode == 0x06 and params:
                self.state.in_ear_detection = toggle_from_byte(params[0])
            elif opcode == 0x23 and params:
                self.state.ldac = toggle_from_byte(params[0])
            elif opcode == 0x24 and params:
                self.state.dual_device = toggle_from_byte(params[0])
            elif opcode == 0x2D and params:
                self.state.spatial_audio = toggle_from_byte(params[0])
            elif opcode == 0x2A and params:
                self.state.wind_detection = params[0] == 0x01
            elif opcode == 0x16 and params:
                self.state.sound_balance = params[0]
            elif opcode == 0x14 and len(params) >= 2:
                self.state.auto_off_minutes = parse_power_off_minutes(params)
            elif opcode == 0x2B and len(params) >= 2:
                self.state.key_functions = parse_key_function_data(params)
            elif opcode == 0x2F and params:
                supports_case = (
                    self.state.device is not None
                    and self.state.device.vendor_id not in HT08_VENDOR_IDS
                )
                incoming = BatteryLevels.from_bytes(params, supports_case=supports_case)
                adv = self.state.device.advertisement if self.state.device else None
                self.state.battery = incoming.merged_with(adv, keep_case_from=self.state.battery)
            elif opcode == 0x20 and params:
                parsed = parse_eq_v1_params(params)
                if parsed:
                    self.state.eq_preset_index = parsed.preset_index
                    if len(parsed.bands) == 10:
                        self.state.eq_params = parsed
            elif opcode == 0x22 and params:
                parsed = parse_eq_v2_params(params)
                if parsed:
                    self.state.eq_preset_index = parsed.preset_index
                    if len(parsed.bands) == 10:
                        self.state.eq_params = parsed
                else:
                    self.state.eq_preset_index = params[0]
        self._emit()

    async def _read_battery(self) -> None:
        raw = await self._read_char(UUID_BAT)
        if raw:
            supports_case = (
                self.state.device is not None
                and self.state.device.vendor_id not in HT08_VENDOR_IDS
            )
            parsed = BatteryLevels.from_bytes(raw, supports_case=supports_case)
            adv = self.state.device.advertisement if self.state.device else None
            self.state.battery = parsed.merged_with(adv, keep_case_from=self.state.battery)

    async def _read_firmware(self) -> None:
        raw = await self._read_char(UUID_FW)
        if raw:
            self.state.firmware = FirmwareVersion.from_bytes(raw)

    async def _read_key_functions(self) -> None:
        raw = await self._read_char(UUID_KEY)
        if raw:
            self.state.key_functions = parse_key_function_data(raw)

    async def _read_eq(self) -> None:
        raw = await self._read_char(UUID_EQ)
        if raw:
            parsed = parse_eq_data(raw)
            if parsed:
                self.state.eq_preset_index = parsed.preset_index
                if len(parsed.bands) == 10:
                    self.state.eq_params = parsed

    async def refresh_all_async(self) -> None:
        if not self._chars:
            return
        await self._read_battery()
        await self._read_firmware()
        await self._read_key_functions()
        await self._read_eq()

        for op in (0x17, 0x09, 0x2C, 0x23, 0x24, 0x10, 0x16, 0x14, 0x2D, 0x2A):
            try:
                await self._send(build_request_data_command(op))
                await asyncio.sleep(0.08)
            except Exception:
                pass

        await asyncio.sleep(0.25)
        self._emit()

    async def set_anc_async(self, mode: AncMode, level: Optional[int] = None) -> None:
        await self._send(build_anc_command(mode, level))
        self.state.anc_mode = mode
        self.state.anc_level = (
            mode.default_level if level is None else max(0, min(level, mode.levels - 1))
        )
        mode_name = ANC_MODE_NAMES.get(mode.value, {}).get(self.language, mode.value)
        self.state.status_text = tr("mode_active", self.language, mode=mode_name)
        self._emit()
        await asyncio.sleep(0.25)
        try:
            await self._send(build_request_data_command(0x17))
        except Exception:
            pass

    async def set_game_mode_async(self, enabled: bool) -> None:
        await self._send_and_refresh(0x09, build_game_mode_command(enabled))
        self.state.game_mode = enabled
        self.state.status_text = tr("game_on" if enabled else "game_off", self.language)
        self._emit()

    async def set_sleep_mode_async(self, enabled: bool) -> None:
        await self._send_and_refresh(0x10, build_sleep_mode_command(enabled))
        self.state.sleep_mode = enabled
        self.state.status_text = tr("sleep_on" if enabled else "sleep_off", self.language)
        self._emit()

    async def set_in_ear_detection_async(self, enabled: bool) -> None:
        ws = self.state.wearing_state or WearingDetectionState()
        await self._send_and_refresh(0x2C, ws.build_set_command(enabled))
        self.state.in_ear_detection = enabled
        self.state.status_text = tr("inear_on" if enabled else "inear_off", self.language)
        self._emit()

    async def set_ldac_async(self, enabled: bool) -> None:
        await self._send_and_refresh(0x23, build_ldac_command(enabled))
        self.state.ldac = enabled
        self.state.status_text = tr("ldac_changed", self.language)
        self._emit()

    async def set_dual_device_async(self, enabled: bool) -> None:
        await self._send_and_refresh(0x24, build_dual_device_command(enabled))
        self.state.dual_device = enabled
        self.state.status_text = tr("dual_changed", self.language)
        self._emit()

    async def set_spatial_audio_async(self, enabled: bool) -> None:
        await self._send_and_refresh(0x2D, build_spatial_audio_command(enabled))
        self.state.spatial_audio = enabled
        self.state.status_text = tr("spatial_on" if enabled else "spatial_off", self.language)
        self._emit()

    async def set_wind_detection_async(self, enabled: bool) -> None:
        await self._send_and_refresh(0x2A, build_wind_detection_command(enabled))
        self.state.wind_detection = enabled
        self.state.status_text = tr("wind_det_on" if enabled else "wind_det_off", self.language)
        self._emit()

    async def set_find_earbuds_async(self, enabled: bool) -> None:
        await self._send(build_find_earbuds_command(enabled))
        self.state.find_earbuds = enabled
        self.state.status_text = tr("find_on" if enabled else "find_off", self.language)
        self._emit()

    async def set_sound_balance_async(self, value: int) -> None:
        await self._send_and_refresh(0x16, build_sound_balance_command(value))
        self.state.sound_balance = value
        self.state.status_text = tr("balance_set", self.language, value=value)
        self._emit()

    async def set_auto_off_async(self, minutes: int) -> None:
        await self._send_and_refresh(0x14, build_power_off_command(minutes))
        self.state.auto_off_minutes = minutes
        self.state.status_text = tr("auto_off_set", self.language)
        self._emit()

    async def set_eq_preset_async(self, preset_index: int) -> None:
        if UUID_EQ in self._chars:
            try:
                await self._write_char(UUID_EQ, build_eq_direct_preset(preset_index))
            except Exception:
                await self._send(build_eq_preset_select_command(preset_index))
        else:
            await self._send(build_eq_preset_select_command(preset_index))

        self.state.eq_preset_index = preset_index
        self.state.status_text = tr("eq_preset_set", self.language)
        self._emit()
        await asyncio.sleep(0.25)
        await self._read_eq()
        self._emit()

    async def set_custom_eq_async(self, params: EqParams) -> None:
        custom = EqParams(
            preset_index=CUSTOM_EQ_PRESET_INDEX,
            master_gain_db=params.master_gain_db,
            bands=[
                EqBand(
                    freq_hz=HT08_EQ_FREQUENCIES[i],
                    gain_db=params.bands[i].gain_db,
                    q=1.0,
                    band_type=0,
                )
                for i in range(min(10, len(params.bands)))
            ],
        )
        await self._send(build_eq_v2_command(custom))
        self.state.eq_preset_index = CUSTOM_EQ_PRESET_INDEX
        self.state.eq_params = custom
        self.state.status_text = tr("eq_custom_set", self.language)
        self._emit()
        await asyncio.sleep(0.20)
        await self._read_eq()
        self._emit()

    async def set_key_functions_async(self, mappings: Dict[int, int]) -> None:
        merged = dict(self.state.key_functions)
        merged.update(mappings)
        await self._write_char(UUID_KEY, serialize_key_functions(merged))
        self.state.key_functions = merged
        self.state.status_text = tr("keys_saved", self.language)
        self._emit()
        await asyncio.sleep(0.20)
        await self._read_key_functions()
        self._emit()

    async def rename_device_async(self, new_name: str) -> None:
        if not new_name.strip():
            raise ValueError("Invalid Bluetooth name." if self.language == "en" else "Digite um nome válido.")
        await self._send(build_rename_command(new_name))
        self.state.status_text = tr("renamed", self.language, name=new_name.strip())
        self._emit()

    async def reset_default_async(self) -> None:
        await self._send(build_reset_default_command())
        self._pending_reconnect = True
        self.state.status_text = tr("resetting_default", self.language)
        self._emit()

    async def factory_reset_async(self) -> None:
        await self._send(build_factory_reset_command())
        self._pending_reconnect = True
        self.state.status_text = tr("resetting_factory", self.language)
        self._emit()
