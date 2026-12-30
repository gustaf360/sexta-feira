"""Primeira conversa: ela se configura falando, uma pergunta por vez.
Nada sensível liga sem 'sim' claro; ambíguo repete a pergunta."""
from __future__ import annotations

import re

from .voz import sim_ou_nao

FRASES_CADASTRO = [
    "Sexta-Feira, bom dia.",
    "Hoje eu quero organizar meu dia.",
    "Abre o aplicativo que eu pedir.",
    "Minha voz é a minha senha.",
    "Pode executar, eu autorizo.",
]


def extrair_nome(transcricao: str) -> str | None:
    limpo = re.sub(r"(?i)\b(meu nome é|me chama de|pode me chamar de|sou o|sou a|eu sou)\b",
                   "", transcricao).strip(" .,!")
    palavras = limpo.split()
    if not palavras or len(palavras) > 4:
        return None
    return " ".join(p.capitalize() for p in palavras)


class Onboarding:
    """Máquina de estados pura — a interface só fala, ouve e mostra."""

    PASSOS = ["nome", "falar", "cadastro", "chamar", "apenas_eu",
              "acesso_total", "palavra", "resumo"]

    def __init__(self, db, ferramentas_voz):
        self.db = db
        self.voz = ferramentas_voz
        self.indice = 0
        self.cadastro_ok = False
        self.respostas: dict[str, object] = {}

    @property
    def passo(self) -> str:
        return self.PASSOS[min(self.indice, len(self.PASSOS) - 1)]

    @property
    def concluido(self) -> bool:
        return self.indice >= len(self.PASSOS)

    def pergunta(self) -> str:
        nome = self.respostas.get("nome", "")
        perguntas = {
            "nome": "Olá. Eu sou a Sexta-Feira. Como devo te chamar?",
            "falar": f"{nome}, quer que eu responda falando em voz alta?",
            "cadastro": ("Para responder só a você, preciso conhecer sua voz. "
                         "São cinco frases curtas, e só a assinatura da voz fica "
                         "guardada, nunca a gravação. Posso começar?"),
            "chamar": "Quer me chamar só pelo nome, sem apertar nada?",
            "apenas_eu": "Quer que eu responda apenas a você, reconhecendo sua voz?",
            "acesso_total": ("Quer me dar acesso total ao computador? Eu anuncio "
                             "exatamente o que vou fazer e só executo com a sua "
                             "autorização. Sem isso, eu só converso e uso o básico."),
            "palavra": ("Qual palavra você vai dizer para autorizar algo sensível? "
                        "Pode ser só 'autorizo', ou uma frase curta pouco comum."),
            "resumo": self._resumo(),
        }
        return perguntas[self.passo]

    def _resumo(self) -> str:
        partes = [f"Pronto, {self.respostas.get('nome', '')}."]
        if self.respostas.get("falar"):
            partes.append("Respondo falando.")
        if self.respostas.get("chamar"):
            partes.append("Pode me chamar pelo nome.")
        if self.respostas.get("apenas_eu"):
            partes.append("Respondo apenas a você.")
        if self.respostas.get("acesso_total"):
            partes.append("Acesso total ligado, sempre anunciando antes.")
        partes.append("Pode me chamar.")
        return " ".join(partes)

    def responder(self, transcricao: str) -> str | None:
        """Retorna texto de confirmação, ou None se precisa repetir a pergunta."""
        passo = self.passo
        if passo == "nome":
            nome = extrair_nome(transcricao)
            if not nome:
                return None
            self.respostas["nome"] = nome
            self.db.definir_config("user_display_name", nome)
            self.indice += 1
            return f"Prazer, {nome}."
        if passo == "palavra":
            palavras = transcricao.strip().strip(".").split()
            if not 1 <= len(palavras) <= 4:
                return None
            palavra = " ".join(palavras).lower()
            self.respostas["palavra"] = palavra
            self.db.definir_config("voice_authorization_word", palavra)
            self.indice += 1
            return f"Combinado: '{palavra}' autoriza."
        if passo == "resumo":
            self.db.definir_config("onboarding_completed", "1")
            self.indice += 1
            return ""
        # passos sim/não
        decisao = sim_ou_nao(transcricao)
        if decisao is None:
            return None
        self.respostas[passo] = decisao
        if passo == "falar":
            self.db.definir_config("voice_tts_enabled", "1" if decisao else "0")
        elif passo == "cadastro":
            # o cadastro em si acontece na interface; aqui só o consentimento
            if not decisao:
                self.cadastro_ok = False
        elif passo == "chamar":
            self.db.definir_config("voice_wake_word_enabled", "1" if decisao else "0")
        elif passo == "apenas_eu":
            # sem cadastro válido, apenas-a-mim nunca liga — mesmo com 'sim'
            ligar = decisao and self.cadastro_ok
            self.db.definir_config("voice_speaker_only_enabled", "1" if ligar else "0")
            self.respostas["apenas_eu"] = ligar
        elif passo == "acesso_total":
            self.db.definir_config("acesso_total", "1" if decisao else "0")
        self.indice += 1
        return "Entendido." if decisao else "Tudo bem, fica desligado."

    def registrar_cadastro(self, sucesso: bool) -> None:
        self.cadastro_ok = sucesso
