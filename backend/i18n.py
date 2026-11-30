from __future__ import annotations

import locale
from typing import Literal

LangCode = Literal["en", "pt"]


def detect_default_language() -> LangCode:
    try:
        loc, _ = locale.getdefaultlocale()
        if loc and loc.lower().startswith("pt"):
            return "pt"
    except Exception:
        pass
    return "en"


MESSAGES: dict[str, dict[LangCode, str]] = {
    "disconnected": {"en": "Disconnected", "pt": "Desconectado"},
    "scanning": {
        "en": "Searching for QCY HT08 on Windows...",
        "pt": "Localizando QCY HT08 no Windows...",
    },
    "not_found": {
        "en": "No QCY HT08 detected. Make sure the earbuds are powered on in Windows Bluetooth.",
        "pt": "Nenhum QCY HT08 detectado. Verifique se o fone está ligado no Bluetooth do Windows.",
    },
    "awaiting_ble": {
        "en": "Waiting for QCY HT08 BLE signal (auto-connect active)...",
        "pt": "Aguardando sinal BLE do QCY HT08 (conexão automática ativa)...",
    },
    "ble_sleeping_hint": {
        "en": (
            "The earbuds' BLE control channel entered power-saving mode. "
            "Disconnect and reconnect the earbuds in Windows Bluetooth settings "
            "(or place them in the case for 2 seconds and remove) to wake it."
        ),
        "pt": (
            "O canal BLE do fone entrou em economia de energia. "
            "Desconecte e reconecte o fone no Bluetooth do Windows "
            "(ou guarde no estojo por 2 segundos e retire) para acordá-lo."
        ),
    },
    "connecting": {"en": "Connecting to {name}...", "pt": "Conectando a {name}..."},
    "reading_state": {
        "en": "Reading current QCY HT08 state...",
        "pt": "Lendo estado atual do QCY HT08...",
    },
    "connected": {"en": "Connected · {name}", "pt": "Conectado · {name}"},
    "disconnected_waiting": {
        "en": "Earbuds disconnected — waiting for signal to reconnect...",
        "pt": "Fone desconectado — aguardando sinal para reconectar...",
    },
    "rebooting": {
        "en": "Earbuds restarting — reconnecting automatically...",
        "pt": "Fone reiniciando — reconectando automaticamente...",
    },
    "reconnecting_attempt": {
        "en": "Reconnecting to HT08 ({attempt}/15)...",
        "pt": "Reconectando ao HT08 ({attempt}/15)...",
    },
    "reconnect_expired": {
        "en": "Auto-reconnect timed out. Click Reconnect.",
        "pt": "Reconexão automática expirou. Clique em Reconectar.",
    },
    "mode_active": {"en": "Active mode: {mode}", "pt": "Modo ativo: {mode}"},
    "game_on": {"en": "Game Mode enabled", "pt": "Modo Jogo ativado"},
    "game_off": {"en": "Game Mode disabled", "pt": "Modo Jogo desativado"},
    "sleep_on": {"en": "Sleep Mode enabled", "pt": "Modo Sono ativado"},
    "sleep_off": {"en": "Sleep Mode disabled", "pt": "Modo Sono desativado"},
    "inear_on": {"en": "In-ear detection enabled", "pt": "Detecção intra-auricular ativada"},
    "inear_off": {"en": "In-ear detection disabled", "pt": "Detecção intra-auricular desativada"},
    "ldac_changed": {
        "en": "LDAC updated — reconnecting after earbud restart...",
        "pt": "LDAC alterado — reconectando após reinício do fone...",
    },
    "dual_changed": {
        "en": "Multipoint updated — reconnecting after earbud restart...",
        "pt": "Multiponto alterado — reconectando após reinício do fone...",
    },
    "spatial_on": {"en": "Spatial Audio enabled", "pt": "Áudio Espacial ativado"},
    "spatial_off": {"en": "Spatial Audio disabled", "pt": "Áudio Espacial desativado"},
    "wind_det_on": {"en": "Auto wind detection enabled", "pt": "Detecção de vento ativada"},
    "wind_det_off": {"en": "Auto wind detection disabled", "pt": "Detecção de vento desativada"},
    "find_on": {"en": "Find Earbuds alert active", "pt": "Sinal 'Localizar Fones' ligado"},
    "find_off": {"en": "Find Earbuds alert stopped", "pt": "Sinal 'Localizar Fones' parado"},
    "balance_set": {"en": "Channel balance set to {value}", "pt": "Balanço ajustado para {value}"},
    "auto_off_set": {
        "en": "Auto power-off updated",
        "pt": "Desligamento automático atualizado",
    },
    "eq_preset_set": {"en": "Equalizer preset applied", "pt": "Preset de equalizador aplicado"},
    "eq_custom_set": {
        "en": "Custom equalizer applied",
        "pt": "Equalizador customizado aplicado",
    },
    "keys_saved": {
        "en": "Touch gestures saved to earbuds",
        "pt": "Gestos de toque salvos no fone",
    },
    "renamed": {
        "en": "Name sent ({name}). Reconnect Bluetooth to refresh OS label.",
        "pt": "Nome enviado ({name}). Reconecte o Bluetooth para atualizar.",
    },
    "resetting_default": {
        "en": "Restoring default settings...",
        "pt": "Restaurando configurações padrão...",
    },
    "resetting_factory": {
        "en": "Factory reset command sent...",
        "pt": "Reset de fábrica enviado...",
    },
    "tray_open": {"en": "Open QCY HT08 Control", "pt": "Abrir QCY HT08 Control"},
    "tray_anti_wind": {"en": "Enable Anti-Wind Mode", "pt": "Ativar Modo Anti-Vento"},
    "tray_adaptive": {"en": "Adaptive ANC", "pt": "ANC Adaptativo"},
    "tray_transparency": {"en": "Transparency", "pt": "Transparência"},
    "tray_off": {"en": "Off (Natural Sound)", "pt": "Desligado (Som Natural)"},
    "tray_reconnect": {"en": "Scan / Reconnect", "pt": "Buscar / Reconectar"},
    "tray_quit": {"en": "Quit", "pt": "Sair"},
}

ANC_MODE_NAMES: dict[str, dict[LangCode, str]] = {
    "off": {"en": "Off (Natural Sound)", "pt": "Normal (Desligado)"},
    "adaptive": {"en": "Adaptive ANC", "pt": "Adaptativo"},
    "indoor": {"en": "Indoor ANC", "pt": "Interno"},
    "commuting": {"en": "Commuting ANC", "pt": "Transporte"},
    "noisy": {"en": "Noisy ANC", "pt": "Barulhento"},
    "anti_wind": {"en": "Anti-Wind", "pt": "Anti-Vento"},
    "transparency": {"en": "Transparency", "pt": "Transparência"},
}


def tr(key: str, lang: LangCode, **kwargs: object) -> str:
    entry = MESSAGES.get(key)
    template = entry[lang] if entry and lang in entry else key
    return template.format(**kwargs) if kwargs else template
