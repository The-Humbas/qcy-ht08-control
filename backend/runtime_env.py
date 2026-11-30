from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

IS_FROZEN = bool(getattr(sys, "frozen", False))
BUNDLE_ROOT = (
    Path(getattr(sys, "_MEIPASS"))
    if IS_FROZEN and hasattr(sys, "_MEIPASS")
    else Path(__file__).resolve().parent.parent
)
APP_ROOT = (
    Path(sys.executable).resolve().parent
    if IS_FROZEN
    else Path(__file__).resolve().parent.parent
)


def _load_dotenv_file(dotenv_path: Path) -> None:
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class RuntimeSettings:
    bind_host: str
    bind_port: int
    ble_scan_seconds: float
    gatt_timeout_seconds: float
    config_dir: Path

    @classmethod
    def from_env(cls) -> "RuntimeSettings":
        _load_dotenv_file(APP_ROOT / ".env")
        default_cfg = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "QCY-HT08-Control"
        raw_cfg = os.environ.get("QCY_CONFIG_DIR", "").strip()
        return cls(
            bind_host=os.environ.get("QCY_BIND_HOST", "127.0.0.1").strip() or "127.0.0.1",
            bind_port=int(os.environ.get("QCY_BIND_PORT", "0")),
            ble_scan_seconds=float(os.environ.get("QCY_BLE_SCAN_SECONDS", "2.5")),
            gatt_timeout_seconds=float(os.environ.get("QCY_GATT_TIMEOUT_SECONDS", "4.0")),
            config_dir=Path(raw_cfg) if raw_cfg else default_cfg,
        )
