# qcy-ht08-control

English | [Português (Brasil)](README.pt-BR.md)

Local desktop utility for Windows 10/11 that controls QCY HT08 (MeloBuds Pro) earbuds over Bluetooth Low Energy (GATT service `A001`), without cloud accounts or mobile app dependencies. It provides noise-cancellation switching (including Anti-Wind mode), per-earbud battery readouts, a 10-band equalizer, touch gesture mapping, and toggles for LDAC, multipoint, game mode, sleep mode, and in-ear detection, with a bilingual English and Portuguese interface.

## Technical architecture and trade-offs

The codebase splits low-level Windows Bluetooth communication (Python + WinRT) from the desktop interface (React 18 + Tailwind CSS rendered inside a native WebView2 window):

1. **Direct WinRT BLE instead of generic cross-platform wrappers:** on Windows 11, the QCY HT08 pairs audio over its Classic Bluetooth MAC while exposing the proprietary GATT `0000a001-0000-1000-8000-00805f9b34fb` control service over a separate, unpaired `Static Random` BLE address. Scan-cache wrappers fail once the earbuds stop advertising BLE packets roughly two minutes after leaving the case. `backend/ble_transport.py` derives the BLE endpoint directly from the paired Classic MAC (`(classic | 0x400000000000) + 1`), opens it with `BluetoothAddressType.RANDOM`, and holds `GattSession.maintain_connection = True`.
2. **Loopback HTTP + Server-Sent Events (`127.0.0.1`):** asynchronous notifications from characteristic `1002` and battery notifications (`0008`) stream to the UI over SSE (`/api/events`), avoiding UI polling. `Origin` headers are validated so external browser tabs cannot read local Bluetooth state.
3. **WebView2 (`pywebview`) + `pystray`:** reuses the built-in Windows 10/11 WebView2 runtime instead of bundling ~150 MB of Chromium via Electron, paired with a native system tray menu for quick ANC/Anti-Wind switching.

## Download (Standalone Windows Executable)

If you just want to use the application without installing Python or Node.js, download `QCY-HT08-Control.exe` from the [Releases](https://github.com/The-Humbas/qcy-ht08-control/releases) page and run it on Windows 10 (1903+) or Windows 11. Because the binary is not signed with a paid code-signing certificate, Windows SmartScreen may prompt for confirmation on the first launch.

## Prerequisites (Building from source)

- Windows 10 (1903+) or Windows 11 with a Bluetooth 4.0+ adapter (BLE Central Role support) and WebView2 Runtime.
- Python 3.11 or newer.
- Node.js 20 or newer (required to compile the static frontend bundle).

## Local setup and execution

### 1. Install dependencies and build the UI bundle

```powershell
# From repository root: install Python dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Build the static frontend served by the backend
cd frontend
npm install
npm run build
cd ..
```

### 2. Run the desktop application

```powershell
# With console output (useful when debugging)
python -m backend.app

# Windowless launch on Windows
pythonw launch.pyw
```

> **Note on HT08 BLE power-saving:** if the earbuds have been out of the charging case for several minutes with no active GATT client, the earbud firmware puts its BLE radio to sleep while keeping Classic audio active. Disconnect and reconnect the earbuds once in Windows Bluetooth settings (or place them in the case for 2 seconds and remove); the background watcher catches the `0x521C` advertisement, connects automatically, and keeps the GATT link awake for the rest of the session.

### 3. Frontend development mode (hot reload)

```powershell
# Terminal 1 — start only the HTTP/SSE API on port 8765
$env:QCY_BIND_PORT="8765"
python -m backend.app --headless-api

# Terminal 2 — start Vite dev server (proxies /api -> 127.0.0.1:8765)
cd frontend
npm run dev
```

### 4. Tests and static checks

```powershell
# Binary protocol unit tests (Python)
python -m unittest discover -s tests -v

# Frontend lint and type check (Biome + TypeScript)
cd frontend
npm run check
npx tsc --noEmit
```

### 5. Build standalone `.exe`

```powershell
pip install pyinstaller
powershell -ExecutionPolicy Bypass -File .\scripts\build-exe.ps1
# Output: dist\QCY-HT08-Control.exe and dist\SHA256SUMS.txt
```

## Environment variables

Copy `.env.example` to `.env` in the repository root only if you need to override defaults:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `QCY_BIND_HOST` | `127.0.0.1` | Local interface bound by the HTTP/SSE bridge. Keep on loopback. |
| `QCY_BIND_PORT` | `0` | Local TCP port (`0` picks an ephemeral free port; set `8765` when using `npm run dev`). |
| `QCY_BLE_SCAN_SECONDS` | `2.5` | Maximum duration (seconds) of the initial active `0x521C` advertisement scan on startup. |
| `QCY_GATT_TIMEOUT_SECONDS` | `4.0` | Timeout (seconds) for WinRT GATT primary service discovery before treating BLE as asleep. |
| `QCY_CONFIG_DIR` | *(empty)* | Overrides where `config.json` (last connected address and language preference) is stored. Defaults to `%LOCALAPPDATA%\QCY-HT08-Control`. |

## Directory layout

```text
qcy-ht08-control/
├── assets/                  # Multi-size .ico generated for the native window and system tray
├── backend/                 # WinRT BLE transport, A001 binary protocol, SSE server, and WebView2 shell
│   ├── app.py               # Desktop window bootstrap, system tray (pystray), and --headless-api mode
│   ├── ble_transport.py     # 4-tier discovery, WinRT GATT session, and post-reboot reconnection
│   ├── http_bridge.py       # Loopback HTTP/SSE server and UI action router
│   ├── i18n.py              # English and Portuguese strings for backend status and tray menu
│   ├── icon_builder.py      # Programmatic vector icon generator via Pillow
│   ├── qcy_protocol.py      # 0xFF packet encoder/decoder (ANC, EQ v2, gestures, battery)
│   └── runtime_env.py       # Typed environment variable and .env loader
├── frontend/                # React 18, TypeScript, Vite, Tailwind CSS v4, and Phosphor Icons SPA
│   └── src/
│       ├── api/             # HTTP client and SSE stream subscription (/api/events)
│       ├── components/      # Accessible reusable UI controls (ARIA / keyboard)
│       ├── features/        # Domain modules (home, equalizer, gestures, settings)
│       ├── hooks/           # Real-time session state and language persistence
│       ├── i18n/            # Strongly-typed EN / PT interface dictionary
│       ├── styles/          # Design tokens (#FFF9EF / #B69A63) and native range styling
│       └── types/           # TypeScript contracts mirroring backend payloads
├── tests/                   # Deterministic unit tests for binary packet framing and parsing
└── launch.pyw               # Console-free Windows entry point (pythonw.exe)
```

## Current status and next steps

Validated on physical **QCY MeloBuds Pro (HT08, vendor ID `19786`, firmware `2.0.6`)** hardware running on Windows 11:
- **Verified on hardware:** GATT discovery and auto-wake reconnect, firmware and L/R battery reads, all ANC/Transparency/Anti-Wind modes (`0x17`), in-ear wearing detection (`0x2C`), LDAC (`0x23`), multipoint (`0x24`), game mode (`0x09`), sleep mode (`0x10`), channel balance (`0x16`), auto power-off (`0x14`), 10-band presets/custom EQ (`0x22` / `000b`), touch gesture mapping (`000d`), and live `EN | PT` switching across UI and tray.
- **UI status:** the Home screen (`features/home/HomeScreen.tsx`) implements the target visual design system; the secondary tabs (`EqualizerPanel`, `GesturesPanel`, `SettingsPanel`) are functional baselines slated for a matching visual pass.
- **Known limitations:** Windows 10/11 only due to direct WinRT bindings; QCY models built on JieLi chips / GATT service `A002` (such as T13 ANC, N30, and N65) use RCSP and are not compatible.
- **Next steps:** single-file `.exe` packaging via PyInstaller/Inno Setup for machines without Python installed, and visual refinement of the three secondary panels.

## Protocol references

No proprietary QCY source code, decompiled APK assets, or firmware binaries are included. Binary protocol interoperability builds on direct hardware verification and open documentation from the following MIT-licensed community projects:

- [hui1601/Quicky](https://github.com/hui1601/Quicky) — initial GATT `A001` opcode documentation and model ID catalog.
- [HttpKiwi/OpenQCY](https://github.com/HttpKiwi/OpenQCY) — reference for MeloBuds Pro ANC, EQ v2, and touch gesture payloads.
- [GiorgioRafael/OpenQCY-Desktop](https://github.com/GiorgioRafael/OpenQCY-Desktop) — reference for `0x2C` wearing-detection framing and Windows 11 `GattSession` behavior.

## License

Released under the [MIT License](LICENSE).
