"""Adaptadores de IA: Ollama local, OpenAI, Anthropic, Gemini e
compatível com OpenAI. Só biblioteca padrão (urllib) — nenhuma chave
passa pela interface nem pelo banco; vem de variável de ambiente."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .config import chave_api


class ErroProvedor(Exception):
    """Erro nomeado para aparecer na alma — nunca silêncio."""


@dataclass
class ChamadaFerramenta:
    nome: str
    argumentos: dict


@dataclass
class Resposta:
    texto: str
    chamadas: list[ChamadaFerramenta] = field(default_factory=list)
    provedor: str = ""
    modelo: str = ""


def _post(url: str, corpo: dict, cabecalhos: dict | None = None, timeout: int = 120) -> dict:
    dados = json.dumps(corpo).encode("utf-8")
    req = urllib.request.Request(url, data=dados, method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (cabecalhos or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", "replace")[:300]
        raise ErroProvedor(f"HTTP {e.code} em {url.split('/')[2]}: {detalhe}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErroProvedor(f"Sem conexão com {url.split('/')[2]}: {e}") from e


def _get(url: str, timeout: int = 5) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:  # teste de disponibilidade: falha = indisponível
        raise ErroProvedor(str(e)) from e


class Ollama:
    slug = "ollama"
    modelo_padrao = "llama3.2:3b"

    def __init__(self, base_url: str = "http://127.0.0.1:11434"):
        self.base_url = base_url.rstrip("/")

    def disponivel(self) -> bool:
        try:
            _get(f"{self.base_url}/api/tags", timeout=3)
            return True
        except ErroProvedor:
            return False

    def modelos(self) -> list[str]:
        dados = _get(f"{self.base_url}/api/tags")
        return [m["name"] for m in dados.get("models", [])]

    def conversar(self, mensagens, modelo, ferramentas=None) -> Resposta:
        corpo = {"model": modelo or self.modelo_padrao, "messages": mensagens, "stream": False}
        if ferramentas:
            corpo["tools"] = [
                {"type": "function", "function": f} for f in ferramentas]
        dados = _post(f"{self.base_url}/api/chat", corpo)
        msg = dados.get("message", {})
        chamadas = [
            ChamadaFerramenta(c["function"]["name"], c["function"].get("arguments") or {})
            for c in msg.get("tool_calls") or []
        ]
        return Resposta(msg.get("content", ""), chamadas, self.slug, corpo["model"])


class OpenAICompativel:
    slug = "openai"
    modelo_padrao = "gpt-4o-mini"
    env_chave = "OPENAI_API_KEY"

    def __init__(self, base_url: str = "https://api.openai.com/v1",
                 slug: str | None = None, env_chave: str | None = None):
        self.base_url = base_url.rstrip("/")
        if slug:
            self.slug = slug
        if env_chave:
            self.env_chave = env_chave

    def disponivel(self) -> bool:
        return chave_api(self.env_chave) is not None

    def conversar(self, mensagens, modelo, ferramentas=None) -> Resposta:
        chave = chave_api(self.env_chave)
        if not chave:
            raise ErroProvedor(f"Chave {self.env_chave} não definida no ambiente.")
        corpo = {"model": modelo or self.modelo_padrao, "messages": mensagens}
        if ferramentas:
            corpo["tools"] = [{"type": "function", "function": f} for f in ferramentas]
        dados = _post(f"{self.base_url}/chat/completions", corpo,
                      {"Authorization": f"Bearer {chave}"})
        msg = dados["choices"][0]["message"]
        chamadas = []
        for c in msg.get("tool_calls") or []:
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            chamadas.append(ChamadaFerramenta(c["function"]["name"], args))
        return Resposta(msg.get("content") or "", chamadas, self.slug, corpo["model"])


class Anthropic:
    slug = "anthropic"
    modelo_padrao = "claude-sonnet-4-5"
    env_chave = "ANTHROPIC_API_KEY"

    def disponivel(self) -> bool:
        return chave_api(self.env_chave) is not None

    def conversar(self, mensagens, modelo, ferramentas=None) -> Resposta:
        chave = chave_api(self.env_chave)
        if not chave:
            raise ErroProvedor("Chave ANTHROPIC_API_KEY não definida no ambiente.")
        sistema = "\n".join(m["content"] for m in mensagens if m["role"] == "system")
        conversa = [m for m in mensagens if m["role"] in ("user", "assistant")]
        corpo = {"model": modelo or self.modelo_padrao, "max_tokens": 2048,
                 "system": sistema, "messages": conversa}
        if ferramentas:
            corpo["tools"] = [
                {"name": f["name"], "description": f["description"],
                 "input_schema": f["parameters"]} for f in ferramentas]
        dados = _post("https://api.anthropic.com/v1/messages", corpo,
                      {"x-api-key": chave, "anthropic-version": "2023-06-01"})
        texto, chamadas = "", []
        for bloco in dados.get("content", []):
            if bloco.get("type") == "text":
                texto += bloco.get("text", "")
            elif bloco.get("type") == "tool_use":
                chamadas.append(ChamadaFerramenta(bloco["name"], bloco.get("input") or {}))
        return Resposta(texto, chamadas, self.slug, corpo["model"])


class Gemini:
    slug = "gemini"
    modelo_padrao = "gemini-2.5-flash"
    env_chave = "GEMINI_API_KEY"

    def disponivel(self) -> bool:
        return chave_api(self.env_chave) is not None

    def conversar(self, mensagens, modelo, ferramentas=None) -> Resposta:
        chave = chave_api(self.env_chave)
        if not chave:
            raise ErroProvedor("Chave GEMINI_API_KEY não definida no ambiente.")
        modelo = modelo or self.modelo_padrao
        sistema = "\n".join(m["content"] for m in mensagens if m["role"] == "system")
        conteudos = [
            {"role": "model" if m["role"] == "assistant" else "user",
             "parts": [{"text": m["content"]}]}
            for m in mensagens if m["role"] in ("user", "assistant")]
        corpo = {"contents": conteudos,
                 "systemInstruction": {"parts": [{"text": sistema}]}}
        if ferramentas:
            corpo["tools"] = [{"functionDeclarations": [
                {"name": f["name"], "description": f["description"],
                 "parameters": f["parameters"]} for f in ferramentas]}]
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{modelo}:generateContent")
        dados = _post(url, corpo, {"x-goog-api-key": chave})
        texto, chamadas = "", []
        try:
            partes = dados["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError) as e:
            raise ErroProvedor(f"Resposta inesperada do Gemini: {str(dados)[:200]}") from e
        for parte in partes:
            if "text" in parte:
                texto += parte["text"]
            if "functionCall" in parte:
                fc = parte["functionCall"]
                chamadas.append(ChamadaFerramenta(fc["name"], fc.get("args") or {}))
        return Resposta(texto, chamadas, self.slug, modelo)


def provedores_conhecidos(db) -> dict:
    """Instancia a partir do banco (base_url configurável, sem chaves)."""
    urls = {r["slug"]: r["base_url"] for r in
            db.conn.execute("SELECT slug, base_url FROM providers WHERE enabled=1")}
    todos = {
        "ollama": Ollama(urls.get("ollama") or "http://127.0.0.1:11434"),
        "openai": OpenAICompativel(urls.get("openai") or "https://api.openai.com/v1"),
        "anthropic": Anthropic(),
        "gemini": Gemini(),
    }
    if urls.get("openai_compatible"):
        todos["openai_compatible"] = OpenAICompativel(
            urls["openai_compatible"], slug="openai_compatible",
            env_chave="OPENAI_COMPATIBLE_API_KEY")
    return todos
