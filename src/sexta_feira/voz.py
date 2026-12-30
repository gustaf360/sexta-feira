"""Voz local: whisper.cpp (ouvido) e Piper (boca), autodetecção de
caminhos Windows, wake word por transcrição local e autorização falada.
Sem a frase de chamada, áudio e transcrição são descartados na hora."""
from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .config import pasta_modelos


@dataclass
class FerramentasVoz:
    whisper: Path | None = None
    modelo_whisper: Path | None = None
    piper: Path | None = None
    voz_piper: Path | None = None

    @property
    def ouve(self) -> bool:
        return bool(self.whisper and self.modelo_whisper)

    @property
    def fala(self) -> bool:
        return bool(self.piper and self.voz_piper)

    def faltando(self) -> list[str]:
        falta = []
        if not self.whisper:
            falta.append("whisper-cli (ouvido)")
        if not self.modelo_whisper:
            falta.append("modelo ggml-base.bin")
        if not self.piper:
            falta.append("piper (voz)")
        if not self.voz_piper:
            falta.append("voz pt_BR-faber-medium.onnx (+ .json)")
        return falta


def detectar_voz() -> FerramentasVoz:
    """Somente leitura: nada é baixado nem executado na detecção."""
    modelos = pasta_modelos()
    exe = ".exe" if os.name == "nt" else ""

    def primeiro(*candidatos: Path | None) -> Path | None:
        for c in candidatos:
            if c and c.is_file():
                return c
        return None

    whisper = primeiro(
        Path(shutil.which(f"whisper-cli{exe}") or "/nao-existe"),
        modelos / f"whisper-cli{exe}",
        modelos / "whisper" / f"whisper-cli{exe}",
        modelos / "whisper.cpp" / f"whisper-cli{exe}",
    )
    modelo = primeiro(*[modelos / f"ggml-{t}.bin" for t in ("base", "small", "tiny")])
    piper = primeiro(modelos / f"piper{exe}", modelos / "piper" / f"piper{exe}")
    voz = modelos / "pt_BR-faber-medium.onnx"
    if not (voz.is_file() and voz.with_suffix(".onnx.json").is_file()):
        voz = None
    return FerramentasVoz(whisper, modelo, piper, voz)


def wav_de_amostras(amostras: list[float], taxa: int = 16000) -> bytes:
    """PCM16 mono com normalização de pico (correção da v0.14.2)."""
    pico = max((abs(v) for v in amostras), default=0.0)
    rms = (sum(v * v for v in amostras) / max(1, len(amostras))) ** 0.5
    # normaliza voz baixa, mas não amplifica silêncio/ruído de fundo
    ganho = min(0.95 / pico, 100.0) if pico > 0.005 and rms > 0.002 else 1.0
    dados = b"".join(struct.pack("<h", max(-32767, min(32767, int(v * ganho * 32767))))
                     for v in amostras)
    cabecalho = b"RIFF" + struct.pack("<I", 36 + len(dados)) + b"WAVEfmt " + \
        struct.pack("<IHHIIHH", 16, 1, 1, taxa, taxa * 2, 2, 16) + \
        b"data" + struct.pack("<I", len(dados))
    return cabecalho + dados


def transcrever(ferramentas: FerramentasVoz, wav: bytes) -> str:
    if not ferramentas.ouve:
        raise RuntimeError("Ouvido não configurado: falta " +
                           ", ".join(ferramentas.faltando()))
    with tempfile.TemporaryDirectory() as tmp:
        arquivo = Path(tmp) / "fala.wav"
        arquivo.write_bytes(wav)
        proc = subprocess.run(
            [str(ferramentas.whisper), "-m", str(ferramentas.modelo_whisper),
             "-f", str(arquivo), "-l", "pt", "--no-timestamps",
             "--beam-size", "5",
             "--prompt", "Conversa em português brasileiro com a Sexta-Feira."],
            capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"whisper falhou: {proc.stderr.strip()[:300]}")
    return " ".join(proc.stdout.split()).strip()


def sintetizar(ferramentas: FerramentasVoz, texto: str) -> bytes:
    """Retorna WAV da fala. Erro é nomeado, nunca silêncio."""
    if not ferramentas.fala:
        raise RuntimeError("Voz não configurada: falta " +
                           ", ".join(ferramentas.faltando()))
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / "resposta.wav"
        proc = subprocess.run(
            [str(ferramentas.piper), "--model", str(ferramentas.voz_piper),
             "--output_file", str(saida)],
            input=texto, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not saida.is_file():
            raise RuntimeError(f"Piper falhou: {proc.stderr.strip()[:300]}")
        return saida.read_bytes()


# -- wake word ------------------------------------------------------------------
def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", " ", sem_acento).split()


def chamou_pelo_nome(transcricao: str, frase: str = "sexta-feira",
                     sensibilidade: str = "normal") -> tuple[bool, str]:
    """(acordou, comando junto). 'amanhã é sexta-feira' não acorda."""
    palavras = normalizar(transcricao)
    alvo = normalizar(frase)
    if not alvo or len(palavras) < len(alvo):
        return False, ""
    saudacoes = {"oi", "ola", "ei", "bom", "dia", "boa", "tarde", "noite"}
    for inicio in range(len(palavras) - len(alvo) + 1):
        if palavras[inicio:inicio + len(alvo)] == alvo:
            antes = palavras[:inicio]
            if sensibilidade == "estrita" and antes:
                return False, ""
            if sensibilidade == "normal" and any(p not in saudacoes for p in antes):
                return False, ""
            return True, " ".join(palavras[inicio + len(alvo):])
    return False, ""


# -- autorização falada ------------------------------------------------------------
def decisao_falada(transcricao: str, palavra: str = "autorizo") -> str:
    """'autoriza' | 'cancela' | 'indefinido'. Cancelar vence autorizar."""
    palavras = normalizar(transcricao)
    texto = " ".join(palavras)
    if any(p in palavras for p in ("cancela", "cancelar", "cancele", "nao")):
        return "cancela"
    if " ".join(normalizar(palavra)) in texto:
        return "autoriza"
    return "indefinido"


def sim_ou_nao(transcricao: str) -> bool | None:
    """None = ambíguo: repete a pergunta, nunca vira sim."""
    palavras = set(normalizar(transcricao))
    sim = bool(palavras & {"sim", "pode", "quero", "claro", "isso", "ok", "aham"})
    nao = bool(palavras & {"nao", "nunca", "jamais", "negativo"})
    if sim == nao:
        return None
    return sim
