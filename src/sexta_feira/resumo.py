"""Saudação por horário, resumo do dia e cartões deslizantes (v0.16.0).

Conceitos aproveitados da auditoria do Kobi (01/01/2027), no desenho
da Sexta-Feira: custo zero, nada silencioso, nenhuma fonte inventada.

- Saudação pelo horário com o nome configurado.
- Resumo montado só do que existe: tarefas e lembretes do banco local;
  clima (Open-Meteo, sem chave) só se o usuário ligou e digitou as
  coordenadas — sem geolocalização silenciosa; manchetes só se ele
  configurou um feed RSS/Atom. Sem fonte, o cartão diz honestamente
  que não está ligado, em vez de inventar conteúdo.
- Mercado: não havia fonte pública sem chave no código, então o cartão
  nasce "não ligado" (decisão da auditoria, não esquecimento).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta

# ---------------------------------------------------------------- saudação

def saudacao(agora: datetime, nome: str = "") -> str:
    """Bom dia (5–11), boa tarde (12–17), boa noite (18–4), com o nome."""
    hora = agora.hour
    if 5 <= hora < 12:
        base = "Bom dia"
    elif 12 <= hora < 18:
        base = "Boa tarde"
    else:
        base = "Boa noite"
    nome = (nome or "").strip()
    return f"{base}, {nome}." if nome else f"{base}."


# ------------------------------------------------------------------ cartões

@dataclass
class Cartao:
    titulo: str
    linhas: list[str] = field(default_factory=list)
    ligado: bool = True          # False = fonte não configurada (honesto)
    narrar: str = ""             # frase falada; vazio = não entra na narração


def _fmt_quando(iso: str, agora: datetime) -> str:
    try:
        quando = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if quando.tzinfo is not None:
            quando = quando.astimezone().replace(tzinfo=None)
    except ValueError:
        return str(iso)
    if quando.date() == agora.date():
        return f"hoje às {quando:%H:%M}"
    if quando.date() == (agora + timedelta(days=1)).date():
        return f"amanhã às {quando:%H:%M}"
    return quando.strftime("%d/%m às %H:%M")


def cartao_agenda(db, agora: datetime) -> Cartao:
    """Tarefas abertas de hoje/atrasadas e próximos lembretes (banco local)."""
    tarefas = db.tarefas_do_dia(agora)
    lembretes = db.proximos_lembretes(agora)
    linhas: list[str] = []
    for t in tarefas[:5]:
        marca = "atrasada" if t.get("atrasada") else "hoje"
        linhas.append(f"• {t['title']} ({marca})")
    for r in lembretes[:3]:
        linhas.append(f"⏰ {r['title']} — {_fmt_quando(r['remind_at'], agora)}")
    if not linhas:
        linhas = ["Nenhuma tarefa para hoje e nenhum lembrete próximo."]
        narrar = "Você não tem tarefas para hoje nem lembretes próximos."
    else:
        partes = []
        if tarefas:
            n = len(tarefas)
            partes.append(f"{n} tarefa{'s' if n > 1 else ''} para hoje"
                          + (f", sendo {sum(1 for t in tarefas if t.get('atrasada'))} atrasada(s)"
                             if any(t.get("atrasada") for t in tarefas) else ""))
        if lembretes:
            partes.append(f"próximo lembrete: {lembretes[0]['title']}, "
                          f"{_fmt_quando(lembretes[0]['remind_at'], agora)}")
        narrar = "Na sua agenda: " + "; ".join(partes) + "."
    return Cartao("📅 Agenda de hoje", linhas, ligado=True, narrar=narrar)


# --------------------------------------------------------------------- clima

_CONDICOES = {
    0: "céu limpo", 1: "quase limpo", 2: "parcialmente nublado", 3: "nublado",
    45: "neblina", 48: "neblina com geada", 51: "garoa fraca",
    53: "garoa", 55: "garoa forte", 61: "chuva fraca", 63: "chuva",
    65: "chuva forte", 66: "chuva congelante fraca", 67: "chuva congelante",
    71: "neve fraca", 73: "neve", 75: "neve forte", 77: "grãos de neve",
    80: "pancadas fracas", 81: "pancadas de chuva", 82: "pancadas fortes",
    85: "pancadas de neve fracas", 86: "pancadas de neve fortes",
    95: "trovoada", 96: "trovoada com granizo fraco",
    99: "trovoada com granizo forte",
}


def buscar_clima(latitude: float, longitude: float, timeout: float = 6.0) -> dict:
    """Open-Meteo, sem chave e sem custo. Só chamado com coordenadas que
    o usuário digitou e clima ligado por ele."""
    params = urllib.parse.urlencode({
        "latitude": latitude, "longitude": longitude,
        "current": "temperature_2m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": "auto", "forecast_days": 1,
    })
    req = urllib.request.Request(
        f"https://api.open-meteo.com/v1/forecast?{params}",
        headers={"User-Agent": "Sexta-Feira/0.16 (assistente pessoal)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cartao_clima(db, buscar=buscar_clima) -> Cartao:
    if not db.config_bool("weather_enabled"):
        return Cartao("🌤️ Clima", ["Não ligado. Ligue na gaveta Config e "
                                    "digite as coordenadas da sua cidade."],
                      ligado=False)
    try:
        lat = float(db.config("weather_latitude"))
        lon = float(db.config("weather_longitude"))
    except (TypeError, ValueError):
        return Cartao("🌤️ Clima", ["Ligado, mas sem coordenadas válidas. "
                                    "Confira na gaveta Config."], ligado=False)
    rotulo = db.config("weather_label").strip()
    try:
        dados = buscar(lat, lon)
        atual = dados["current"]
        temp = round(float(atual["temperature_2m"]))
        condicao = _CONDICOES.get(int(atual["weather_code"]), "tempo variável")
        diaria = dados.get("daily") or {}
        maxima = diaria.get("temperature_2m_max", [None])[0]
        minima = diaria.get("temperature_2m_min", [None])[0]
    except (urllib.error.URLError, TimeoutError, OSError, KeyError,
            TypeError, ValueError, json.JSONDecodeError) as e:
        return Cartao("🌤️ Clima",
                      [f"Não consegui buscar o clima agora ({e}). "
                       "Nada foi inventado no lugar."],
                      ligado=True,
                      narrar="Não consegui buscar o clima agora.")
    onde = f" em {rotulo}" if rotulo else ""
    linhas = [f"{temp}°C agora{onde} — {condicao}."]
    narrar = f"O clima{onde}: {temp} graus, {condicao}."
    if maxima is not None and minima is not None:
        linhas.append(f"Hoje: mínima de {round(float(minima))}°C, "
                      f"máxima de {round(float(maxima))}°C.")
        narrar += (f" Mínima de {round(float(minima))} e máxima de "
                   f"{round(float(maxima))} graus.")
    return Cartao("🌤️ Clima", linhas, ligado=True, narrar=narrar)


# ----------------------------------------------------------------- manchetes

def buscar_manchetes(url: str, limite: int = 3, timeout: float = 6.0) -> list[str]:
    """Títulos de um feed RSS/Atom que o usuário configurou. Sem feed
    configurado, nada é buscado."""
    req = urllib.request.Request(
        url, headers={"User-Agent": "Sexta-Feira/0.16 (assistente pessoal)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raiz = ET.fromstring(resp.read())
    titulos: list[str] = []
    for item in raiz.iter():
        if item.tag.rsplit("}", 1)[-1] in ("item", "entry"):
            for filho in item:
                if filho.tag.rsplit("}", 1)[-1] == "title" and filho.text:
                    titulos.append(" ".join(filho.text.split()))
                    break
        if len(titulos) >= limite:
            break
    return titulos


def cartao_manchetes(db, buscar=buscar_manchetes) -> Cartao:
    url = db.config("news_feed_url").strip()
    if not url:
        return Cartao("📰 Manchetes",
                      ["Não ligado. Configure um feed de notícias na "
                       "gaveta Config para eu ler as manchetes."],
                      ligado=False)
    try:
        titulos = buscar(url)
    except (urllib.error.URLError, TimeoutError, OSError, ET.ParseError) as e:
        return Cartao("📰 Manchetes",
                      [f"Não consegui ler o feed configurado ({e})."],
                      ligado=True,
                      narrar="Não consegui ler as manchetes agora.")
    if not titulos:
        return Cartao("📰 Manchetes", ["O feed configurado não trouxe manchetes."],
                      ligado=True, narrar="O feed não trouxe manchetes hoje.")
    return Cartao("📰 Manchetes", [f"• {t}" for t in titulos], ligado=True,
                  narrar="Manchetes: " + "; ".join(titulos) + ".")


def cartao_mercado() -> Cartao:
    # Sem fonte pública sem chave no padrão do código: cartão honesto,
    # nunca cotação inventada (auditoria Kobi, 01/01/2027).
    return Cartao("💹 Mercado",
                  ["Não ligado. Ainda não há fonte de cotações sem chave "
                   "configurada — não invento número."],
                  ligado=False)


# -------------------------------------------------------------------- resumo

def montar_cartoes(db, agora: datetime | None = None,
                   buscar_clima_fn=buscar_clima,
                   buscar_manchetes_fn=buscar_manchetes) -> list[Cartao]:
    """Ordem dos cartões deslizantes: agenda, clima, manchetes, mercado."""
    agora = agora or datetime.now()
    return [
        cartao_agenda(db, agora),
        cartao_clima(db, buscar_clima_fn),
        cartao_manchetes(db, buscar_manchetes_fn),
        cartao_mercado(),
    ]


def frases_narradas(db, cartoes: list[Cartao],
                    agora: datetime | None = None) -> list[str]:
    """Sequência falada: saudação + só cartões ligados com frase.
    Cartão não ligado não é narrado — a tela mostra o estado honesto."""
    agora = agora or datetime.now()
    frases = [saudacao(agora, db.config("user_display_name"))]
    frases += [c.narrar for c in cartoes if c.ligado and c.narrar]
    return frases


def eh_pedido_de_parar(texto: str) -> bool:
    """'Para o resumo', 'para de falar' e afins interrompem a narração."""
    from .voz import normalizar
    t = " ".join(normalizar(texto or ""))
    return any(f in t for f in (
        "para o resumo", "pare o resumo", "para de falar", "pare de falar",
        "para a narracao", "chega de resumo", "silencio",
    ))
