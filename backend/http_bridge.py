from __future__ import annotations

import json
import mimetypes
import queue
import sys
import threading
import winreg
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Dict, List, Optional
from urllib.parse import urlparse

from backend.ble_transport import DeviceState, QcyBleManager
from backend.qcy_protocol import (
    AUTO_OFF_PRESETS,
    HT08_EQ_FREQUENCIES,
    HT08_EQ_PRESETS,
    HT08_KEY_FUNCTIONS,
    HT08_KEY_GESTURES,
    AncMode,
    EqBand,
    EqParams,
)
from backend.runtime_env import APP_ROOT, BUNDLE_ROOT, IS_FROZEN, RuntimeSettings

WEB_DIST_DIR = BUNDLE_ROOT / "frontend" / "dist"
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_REG_NAME = "QCY HT08 Control"


def is_startup_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, RUN_REG_NAME)
            return bool(val)
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> None:
    if IS_FROZEN:
        cmd = f'"{sys.executable}" --minimized'
    else:
        launcher = APP_ROOT / "launch.pyw"
        pythonw = sys.executable.replace("python.exe", "pythonw.exe")
        cmd = f'"{pythonw}" "{launcher}" --minimized'
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH) as key:
        if enabled:
            winreg.SetValueEx(key, RUN_REG_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, RUN_REG_NAME)
            except FileNotFoundError:
                pass


def serialize_state(ble: QcyBleManager) -> dict:
    st: DeviceState = ble.state
    dev = st.device
    batt = st.battery
    return {
        "language": ble.language,
        "connected": st.connected,
        "busy": st.busy,
        "statusText": st.status_text,
        "errorText": st.error_text,
        "startupEnabled": is_startup_enabled(),
        "device": {
            "u64Address": str(dev.u64_address),
            "address": dev.address,
            "name": dev.display_name,
            "vendorId": dev.vendor_id,
            "rssi": dev.rssi,
            "source": dev.source,
        }
        if dev
        else None,
        "discoveredDevices": [
            {
                "u64Address": str(d.u64_address),
                "address": d.address,
                "name": d.display_name,
                "vendorId": d.vendor_id,
                "rssi": d.rssi,
                "source": d.source,
            }
            for d in ble.discovered_devices
        ],
        "battery": {
            "left": batt.left,
            "right": batt.right,
            "caseLevel": batt.case_level,
            "leftCharging": batt.left_charging,
            "rightCharging": batt.right_charging,
            "caseCharging": batt.case_charging,
        }
        if batt
        else None,
        "firmware": st.firmware.display() if st.firmware else None,
        "ancMode": st.anc_mode.value if st.anc_mode else None,
        "ancLevel": st.anc_level,
        "ancMaxLevels": st.anc_mode.levels if st.anc_mode else 1,
        "gameMode": st.game_mode,
        "sleepMode": st.sleep_mode,
        "inEarDetection": st.in_ear_detection,
        "ldac": st.ldac,
        "dualDevice": st.dual_device,
        "spatialAudio": st.spatial_audio,
        "windDetection": st.wind_detection,
        "findEarbuds": st.find_earbuds,
        "soundBalance": st.sound_balance,
        "autoOffMinutes": st.auto_off_minutes,
        "eqPresetIndex": st.eq_preset_index,
        "eqBands": [
            {"freqHz": b.freq_hz, "gainDb": round(b.gain_db, 1)}
            for b in (st.eq_params.bands if st.eq_params else [])
        ],
        "keyFunctions": {str(k): v for k, v in st.key_functions.items()},
        "catalog": {
            "eqPresets": [{"id": pid, "label": lbl} for pid, lbl in HT08_EQ_PRESETS],
            "eqFrequencies": HT08_EQ_FREQUENCIES,
            "autoOffPresets": [{"minutes": m, "label": lbl} for m, lbl in AUTO_OFF_PRESETS],
            "keyGestures": [
                {"name": name, "leftId": lid, "rightId": rid}
                for name, lid, rid in HT08_KEY_GESTURES
            ],
            "keyFunctions": [{"id": fid, "label": lbl} for fid, lbl in HT08_KEY_FUNCTIONS],
        },
    }


class ApiBridgeServer:
    def __init__(
        self,
        settings: Optional[RuntimeSettings] = None,
        on_minimize_to_tray: Optional[Callable[[], None]] = None,
        on_quit_app: Optional[Callable[[], None]] = None,
        on_language_change: Optional[Callable[[], None]] = None,
    ) -> None:
        self.settings = settings or RuntimeSettings.from_env()
        self._subscribers_lock = threading.Lock()
        self._subscribers: List[queue.Queue] = []
        self._on_minimize_to_tray = on_minimize_to_tray
        self._on_quit_app = on_quit_app
        self._on_language_change = on_language_change
        self.ble = QcyBleManager(on_state_change=self._broadcast_state, settings=self.settings)
        self._httpd: Optional[ThreadingHTTPServer] = None
        self.port: int = 0

    def _broadcast_state(self, _state: DeviceState) -> None:
        payload = json.dumps(serialize_state(self.ble), ensure_ascii=False)
        with self._subscribers_lock:
            dead: List[queue.Queue] = []
            for q in self._subscribers:
                try:
                    q.put_nowait(payload)
                except queue.Full:
                    dead.append(q)
            for d in dead:
                self._subscribers.remove(d)

    def _add_subscriber(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=32)
        with self._subscribers_lock:
            self._subscribers.append(q)
        return q

    def _remove_subscriber(self, q: queue.Queue) -> None:
        with self._subscribers_lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def handle_action(self, action: str, params: dict) -> dict:
        ble = self.ble

        def _dispatch(coro) -> None:
            def _done(fut):
                exc = fut.exception()
                if exc:
                    ble.state.error_text = str(exc)
                    self._broadcast_state(ble.state)

            fut = ble.submit(coro)
            fut.add_done_callback(_done)

        if action == "auto_connect":
            ble.state.error_text = ""
            _dispatch(ble.auto_connect_async())
        elif action == "refresh":
            if ble.state.connected:
                _dispatch(ble.refresh_all_async())
            else:
                _dispatch(ble.auto_connect_async())
        elif action == "connect_device":
            target_u64 = int(params["u64Address"])
            match = next((d for d in ble.discovered_devices if d.u64_address == target_u64), None)
            if match:
                ble.state.error_text = ""
                _dispatch(ble.connect_async(match))
        elif action == "disconnect":
            _dispatch(ble.disconnect_async())
        elif action == "set_anc":
            mode = AncMode(params["mode"])
            level = params.get("level")
            _dispatch(ble.set_anc_async(mode, int(level) if level is not None else None))
        elif action == "set_game_mode":
            _dispatch(ble.set_game_mode_async(bool(params["enabled"])))
        elif action == "set_sleep_mode":
            _dispatch(ble.set_sleep_mode_async(bool(params["enabled"])))
        elif action == "set_in_ear":
            _dispatch(ble.set_in_ear_detection_async(bool(params["enabled"])))
        elif action == "set_ldac":
            _dispatch(ble.set_ldac_async(bool(params["enabled"])))
        elif action == "set_dual_device":
            _dispatch(ble.set_dual_device_async(bool(params["enabled"])))
        elif action == "set_spatial_audio":
            _dispatch(ble.set_spatial_audio_async(bool(params["enabled"])))
        elif action == "set_wind_detection":
            _dispatch(ble.set_wind_detection_async(bool(params["enabled"])))
        elif action == "set_find_earbuds":
            _dispatch(ble.set_find_earbuds_async(bool(params["enabled"])))
        elif action == "set_sound_balance":
            _dispatch(ble.set_sound_balance_async(int(params["value"])))
        elif action == "set_auto_off":
            _dispatch(ble.set_auto_off_async(int(params["minutes"])))
        elif action == "set_eq_preset":
            _dispatch(ble.set_eq_preset_async(int(params["presetIndex"])))
        elif action == "set_custom_eq":
            gains = [float(x) for x in params["gains"]]
            eq = EqParams(
                preset_index=8,
                master_gain_db=0.0,
                bands=[
                    EqBand(freq_hz=HT08_EQ_FREQUENCIES[i], gain_db=gains[i], q=1.0, band_type=0)
                    for i in range(min(10, len(gains)))
                ],
            )
            _dispatch(ble.set_custom_eq_async(eq))
        elif action == "set_key_functions":
            raw_map: Dict[str, int] = params.get("mappings", {})
            mappings = {int(k): int(v) for k, v in raw_map.items()}
            _dispatch(ble.set_key_functions_async(mappings))
        elif action == "rename_device":
            _dispatch(ble.rename_device_async(str(params.get("name", ""))))
        elif action == "set_startup":
            set_startup_enabled(bool(params["enabled"]))
            self._broadcast_state(ble.state)
        elif action == "set_language":
            ble.set_language(str(params.get("language", "en")))
            if self._on_language_change:
                self._on_language_change()
        elif action == "reset_default":
            _dispatch(ble.reset_default_async())
        elif action == "factory_reset":
            _dispatch(ble.factory_reset_async())
        elif action == "minimize_to_tray":
            if self._on_minimize_to_tray:
                self._on_minimize_to_tray()
        elif action == "quit_app":
            if self._on_quit_app:
                self._on_quit_app()
        else:
            raise ValueError(f"Ação desconhecida: {action}")

        return serialize_state(ble)

    def start(self, host: Optional[str] = None, port: Optional[int] = None) -> int:
        bind_host = host if host is not None else self.settings.bind_host
        bind_port = port if port is not None else self.settings.bind_port
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, _format: str, *_args) -> None:
                pass

            def _is_allowed_origin(self) -> bool:
                # Restringe chamadas de API ao próprio WebView2 local (e porta do Vite em dev)
                # para impedir leitura cruzada de estado Bluetooth por páginas externas no navegador.
                origin = self.headers.get("Origin")
                if not origin:
                    return True
                allowed = {
                    f"http://127.0.0.1:{bridge.port}",
                    f"http://localhost:{bridge.port}",
                    "http://localhost:5173",
                    "http://127.0.0.1:5173",
                }
                return origin in allowed

            def _send_cors(self) -> None:
                origin = self.headers.get("Origin")
                if origin and self._is_allowed_origin():
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Vary", "Origin")
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                    self.send_header("Access-Control-Allow-Headers", "Content-Type")

            def do_OPTIONS(self) -> None:
                self.send_response(HTTPStatus.NO_CONTENT)
                self._send_cors()
                self.end_headers()

            def do_GET(self) -> None:
                parsed = urlparse(self.path)
                path = parsed.path

                if path.startswith("/api/") and not self._is_allowed_origin():
                    self.send_response(HTTPStatus.FORBIDDEN)
                    self.end_headers()
                    return

                if path == "/api/state":
                    body = json.dumps(serialize_state(bridge.ble), ensure_ascii=False).encode(
                        "utf-8"
                    )
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self._send_cors()
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if path == "/api/events":
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "keep-alive")
                    self._send_cors()
                    self.end_headers()

                    sub_q = bridge._add_subscriber()
                    try:
                        initial = json.dumps(serialize_state(bridge.ble), ensure_ascii=False)
                        self.wfile.write(f"data: {initial}\n\n".encode("utf-8"))
                        self.wfile.flush()
                        while True:
                            try:
                                msg = sub_q.get(timeout=15.0)
                                self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                            except queue.Empty:
                                self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                        pass
                    finally:
                        bridge._remove_subscriber(sub_q)
                    return

                rel = path.lstrip("/") or "index.html"
                candidate = (WEB_DIST_DIR / rel).resolve()
                if (
                    not str(candidate).startswith(str(WEB_DIST_DIR.resolve()))
                    or not candidate.is_file()
                ):
                    candidate = WEB_DIST_DIR / "index.html"

                if not candidate.is_file():
                    msg = b"Frontend bundle not found. Run 'npm run build' inside frontend/."
                    self.send_response(HTTPStatus.NOT_FOUND)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(msg)))
                    self.end_headers()
                    self.wfile.write(msg)
                    return

                data = candidate.read_bytes()
                mime, _ = mimetypes.guess_type(str(candidate))
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime or "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self) -> None:
                if not self._is_allowed_origin():
                    self.send_response(HTTPStatus.FORBIDDEN)
                    self.end_headers()
                    return
                parsed = urlparse(self.path)
                if parsed.path != "/api/action":
                    self.send_response(HTTPStatus.NOT_FOUND)
                    self.end_headers()
                    return

                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    payload = json.loads(raw.decode("utf-8"))
                    action = str(payload.get("action", ""))
                    params = payload.get("params") or {}
                    state = bridge.handle_action(action, params)
                    body = json.dumps({"ok": True, "state": state}, ensure_ascii=False).encode(
                        "utf-8"
                    )
                    self.send_response(HTTPStatus.OK)
                except Exception as exc:
                    body = json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode(
                        "utf-8"
                    )
                    self.send_response(HTTPStatus.BAD_REQUEST)

                self.send_header("Content-Type", "application/json; charset=utf-8")
                self._send_cors()
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._httpd = ThreadingHTTPServer((bind_host, bind_port), Handler)
        self.port = self._httpd.server_address[1]
        threading.Thread(
            target=self._httpd.serve_forever, name="qcy-http-api", daemon=True
        ).start()
        return self.port

    def shutdown(self) -> None:
        if self._httpd:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
        self.ble.shutdown()
