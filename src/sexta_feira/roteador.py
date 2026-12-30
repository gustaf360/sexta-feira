"""Ela decide provedor e modelo sozinha (decisão de Gustavo, v0.12.2):
simples/privado prefere Ollama local; complexo/código prefere a melhor
nuvem configurada; sem nuvem, volta ao local. O motivo fica visível."""
from __future__ import annotations

import re
import time

_SINAIS_COMPLEXOS = re.compile(
    r"\b(código|codigo|programa|script|bug|erro|arquitetura|analise|análise|"
    r"explique|compare|planeje|pesquise|refatore|implemente|debug)\b", re.I)


def parece_complexo(texto: str) -> bool:
    return len(texto) > 280 or bool(_SINAIS_COMPLEXOS.search(texto))


class Roteador:
    def __init__(self, provedores: dict):
        self.provedores = provedores
        self._cache: dict[str, tuple[bool, float]] = {}

    def _disponivel(self, slug: str) -> bool:
        agora = time.monotonic()
        if slug in self._cache:
            ok, quando = self._cache[slug]
            if agora - quando < (60 if ok else 20):
                return ok
        provedor = self.provedores.get(slug)
        ok = bool(provedor and provedor.disponivel())
        self._cache[slug] = (ok, agora)
        return ok

    def escolher(self, texto: str) -> tuple[object, str, str]:
        """Retorna (provedor, modelo, motivo). Levanta ValueError nomeado
        se nenhum provedor estiver disponível."""
        nuvem = [s for s in ("anthropic", "openai", "gemini", "openai_compatible")
                 if self._disponivel(s)]
        local_ok = self._disponivel("ollama")
        if parece_complexo(texto) and nuvem:
            slug = nuvem[0]
            return self.provedores[slug], self.provedores[slug].modelo_padrao, \
                f"pedido complexo: escolhi {slug} (nuvem configurada)"
        if local_ok:
            return self.provedores["ollama"], self.provedores["ollama"].modelo_padrao, \
                "pedido simples/privado: Ollama local, nada sai do computador"
        if nuvem:
            slug = nuvem[0]
            return self.provedores[slug], self.provedores[slug].modelo_padrao, \
                f"Ollama local indisponível: usei {slug}"
        raise ValueError(
            "Nenhum cérebro disponível: o Ollama local não respondeu e nenhuma "
            "chave de nuvem está definida. Abra o Ollama ou defina uma chave "
            "(OPENAI_API_KEY, ANTHROPIC_API_KEY ou GEMINI_API_KEY).")
