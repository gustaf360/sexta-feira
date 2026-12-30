"""Caminhos e configuração local. Nenhum segredo vive aqui ou no banco:
chaves de API vêm só de variáveis de ambiente do usuário."""
from __future__ import annotations

import os
import sys
from pathlib import Path

NOME = "Sexta-Feira"


def pasta_dados() -> Path:
    """Pasta de dados do usuário (banco, logs). Windows: %APPDATA%\\Sexta-Feira."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "Sexta-Feira"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Sexta-Feira"
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "sexta-feira"


def pasta_modelos() -> Path:
    """Modelos de voz locais. Windows: %USERPROFILE%\\sexta-feira\\modelos."""
    return Path.home() / "sexta-feira" / "modelos"


def caminho_banco() -> Path:
    env = os.environ.get("SEXTA_FEIRA_DB")
    if env:
        return Path(env).expanduser()
    return pasta_dados() / "sexta-feira.db"


def chave_api(nome_env: str) -> str | None:
    valor = os.environ.get(nome_env, "").strip()
    return valor or None
