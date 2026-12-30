"""Integração Windows: autostart opcional (chave Run do usuário, só por
ação explícita dele) e caminhos. Fora do Windows, declara indisponível."""
from __future__ import annotations

import os
import sys
from pathlib import Path

_CHAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"
_VALOR = "Sexta-Feira"


def comando_executavel() -> str:
    if getattr(sys, "frozen", False):  # PyInstaller
        return f'"{sys.executable}"'
    return f'"{sys.executable}" -m sexta_feira'


def autostart_ligado() -> bool:
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CHAVE) as chave:
            winreg.QueryValueEx(chave, _VALOR)
            return True
    except OSError:
        return False


def definir_autostart(ligar: bool) -> str:
    if os.name != "nt":
        return "Autostart só está implementado no Windows."
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _CHAVE) as chave:
        if ligar:
            winreg.SetValueEx(chave, _VALOR, 0, winreg.REG_SZ, comando_executavel())
            return "Vou iniciar junto com o Windows."
        try:
            winreg.DeleteValue(chave, _VALOR)
        except OSError:
            pass
        return "Não inicio mais junto com o Windows."


def pasta_downloads() -> Path:
    return Path.home() / "Downloads"
