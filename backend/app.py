from __future__ import annotations

import os
import sys
import threading
from typing import Optional

import pystray
import webview

from backend.http_bridge import ApiBridgeServer
from backend.i18n import tr
from backend.icon_builder import create_icon_image, ensure_icon_file
from backend.qcy_protocol import AncMode
from backend.runtime_env import BUNDLE_ROOT, IS_FROZEN, RuntimeSettings

APP_TITLE = "QCY HT08 Control"
ICON_PATH = BUNDLE_ROOT / "assets" / "app-icon.ico"


class DesktopShell:
    def __init__(self, start_minimized: bool = False) -> None:
        self._start_minimized = start_minimized
        self._window: Optional[webview.Window] = None
        self._tray: Optional[pystray.Icon] = None
        self._quitting = False

        if not IS_FROZEN:
            ensure_icon_file(ICON_PATH)
        self.settings = RuntimeSettings.from_env()
        self.bridge = ApiBridgeServer(
            settings=self.settings,
            on_minimize_to_tray=self.hide_to_tray,
            on_quit_app=self.quit_app,
            on_language_change=self._refresh_tray_menu,
        )

    def _refresh_tray_menu(self) -> None:
        if self._tray is not None:
            try:
                self._tray.update_menu()
            except Exception:
                pass

    def _set_anc_from_tray(self, mode: AncMode) -> None:
        self.bridge.ble.submit(self.bridge.ble.set_anc_async(mode))

    def _reconnect_from_tray(self) -> None:
        self.bridge.ble.submit(self.bridge.ble.auto_connect_async())

    def _start_tray(self) -> None:
        def _lbl(key: str):
            return lambda _item: tr(key, self.bridge.ble.language)

        def _run_tray() -> None:
            menu = pystray.Menu(
                pystray.MenuItem(
                    _lbl("tray_open"),
                    lambda _i, _m: self.restore_window(),
                    default=True,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    _lbl("tray_anti_wind"),
                    lambda _i, _m: self._set_anc_from_tray(AncMode.ANTI_WIND),
                ),
                pystray.MenuItem(
                    _lbl("tray_adaptive"),
                    lambda _i, _m: self._set_anc_from_tray(AncMode.ADAPTIVE),
                ),
                pystray.MenuItem(
                    _lbl("tray_transparency"),
                    lambda _i, _m: self._set_anc_from_tray(AncMode.TRANSPARENCY),
                ),
                pystray.MenuItem(
                    _lbl("tray_off"),
                    lambda _i, _m: self._set_anc_from_tray(AncMode.OFF),
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    _lbl("tray_reconnect"),
                    lambda _i, _m: self._reconnect_from_tray(),
                ),
                pystray.MenuItem(
                    _lbl("tray_quit"),
                    lambda _i, _m: self.quit_app(),
                ),
            )
            self._tray = pystray.Icon(
                "qcy-ht08-control",
                create_icon_image(64),
                "QCY HT08 Control",
                menu,
            )
            try:
                self._tray.run()
            except Exception:
                pass

        threading.Thread(target=_run_tray, name="qcy-tray", daemon=True).start()

    def hide_to_tray(self) -> None:
        if self._window is not None:
            try:
                self._window.hide()
            except Exception:
                pass

    def restore_window(self) -> None:
        if self._window is not None:
            try:
                self._window.show()
                self._window.restore()
            except Exception:
                pass

    def quit_app(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        try:
            if self._tray is not None:
                self._tray.stop()
        except Exception:
            pass
        try:
            self.bridge.shutdown()
        except Exception:
            pass
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                pass
        os._exit(0)

    def _on_closing(self) -> bool:
        if self._quitting:
            return True
        if self._tray is not None:
            self.hide_to_tray()
            return False
        return True

    def run(self) -> None:
        port = self.bridge.start()
        self._start_tray()
        self.bridge.ble.submit(self.bridge.ble.auto_connect_async())

        url = f"http://{self.settings.bind_host}:{port}/"
        self._window = webview.create_window(
            title=APP_TITLE,
            url=url,
            width=1140,
            height=780,
            min_size=(820, 620),
            background_color="#FFF9EF",
            hidden=self._start_minimized,
        )
        self._window.events.closing += self._on_closing
        webview.start(icon=str(ICON_PATH))


def main() -> None:
    start_min = "--minimized" in sys.argv
    if "--headless-api" in sys.argv:
        settings = RuntimeSettings.from_env()
        srv = ApiBridgeServer(settings=settings)
        port = srv.start()
        print(f"HTTP/SSE API listening on http://{settings.bind_host}:{port}", flush=True)
        threading.Event().wait()
        return

    shell = DesktopShell(start_minimized=start_min)
    shell.run()


if __name__ == "__main__":
    main()
