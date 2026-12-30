"""Verificação de locutor local e experimental (MFCC simplificado,
só biblioteca padrão). Gravação bruta NUNCA é persistida: só o
embedding derivado (centroide) fica no banco. Sem prova de vida:
gravação da voz pode enganar — limitação declarada, não escondida."""
from __future__ import annotations

import json
import math
import struct


def amostras_de_wav(dados: bytes) -> list[float]:
    """Lê WAV PCM16 mono (formato que a captura produz)."""
    if dados[:4] != b"RIFF":
        raise ValueError("áudio não é WAV")
    pos = 12
    while pos + 8 <= len(dados):
        bloco, tamanho = dados[pos:pos + 4], struct.unpack("<I", dados[pos + 4:pos + 8])[0]
        if bloco == b"data":
            bruto = dados[pos + 8:pos + 8 + tamanho]
            n = len(bruto) // 2
            return [v / 32768.0 for v in struct.unpack(f"<{n}h", bruto[:n * 2])]
        pos += 8 + tamanho + (tamanho % 2)
    raise ValueError("WAV sem bloco de dados")


def _fft(valores: list[complex]) -> list[complex]:
    n = len(valores)
    if n == 1:
        return valores
    pares, impares = _fft(valores[0::2]), _fft(valores[1::2])
    saida = [0j] * n
    for k in range(n // 2):
        t = complex(math.cos(-2 * math.pi * k / n), math.sin(-2 * math.pi * k / n)) * impares[k]
        saida[k], saida[k + n // 2] = pares[k] + t, pares[k] - t
    return saida


def embedding(amostras: list[float], taxa: int = 16000) -> list[float]:
    """MFCC médio+desvio (13+13=26 dimensões), normalizado."""
    if len(amostras) < taxa // 4:
        raise ValueError("amostra curta demais para reconhecer a voz")
    # pré-ênfase + quadros de 25 ms com salto de 10 ms, janela de Hann
    enfase = [amostras[0]] + [amostras[i] - 0.97 * amostras[i - 1]
                              for i in range(1, len(amostras))]
    tamanho, salto = 400, 160
    janela = [0.5 - 0.5 * math.cos(2 * math.pi * i / (tamanho - 1)) for i in range(tamanho)]
    filtros = _filtros_mel(taxa, 512, 26)
    quadros = []
    for inicio in range(0, len(enfase) - tamanho, salto):
        quadro = [enfase[inicio + i] * janela[i] for i in range(tamanho)] + [0.0] * 112
        espectro = _fft([complex(v, 0) for v in quadro])
        potencia = [(c.real ** 2 + c.imag ** 2) / 512 for c in espectro[:257]]
        energias = [math.log(max(sum(p * f for p, f in zip(potencia, filtro)), 1e-10))
                    for filtro in filtros]
        quadros.append([sum(energias[m] * math.cos(math.pi * k * (m + 0.5) / 26)
                            for m in range(26)) for k in range(13)])
    if not quadros:
        raise ValueError("amostra curta demais para reconhecer a voz")
    media = [sum(q[k] for q in quadros) / len(quadros) for k in range(13)]
    desvio = [math.sqrt(sum((q[k] - media[k]) ** 2 for q in quadros) / len(quadros))
              for k in range(13)]
    vetor = media + desvio
    norma = math.sqrt(sum(v * v for v in vetor)) or 1.0
    return [v / norma for v in vetor]


def _filtros_mel(taxa: int, n_fft: int, n_filtros: int) -> list[list[float]]:
    def hz_para_mel(hz): return 2595 * math.log10(1 + hz / 700)
    def mel_para_hz(mel): return 700 * (10 ** (mel / 2595) - 1)
    pontos = [mel_para_hz(hz_para_mel(300) + i * (hz_para_mel(taxa / 2) - hz_para_mel(300))
                          / (n_filtros + 1)) for i in range(n_filtros + 2)]
    bins = [int((n_fft + 1) * p / taxa) for p in pontos]
    filtros = []
    for m in range(1, n_filtros + 1):
        filtro = [0.0] * (n_fft // 2 + 1)
        for k in range(bins[m - 1], bins[m]):
            if bins[m] > bins[m - 1]:
                filtro[k] = (k - bins[m - 1]) / (bins[m] - bins[m - 1])
        for k in range(bins[m], bins[m + 1]):
            if bins[m + 1] > bins[m]:
                filtro[k] = (bins[m + 1] - k) / (bins[m + 1] - bins[m])
        filtros.append(filtro)
    return filtros


def similaridade(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def centroide(embeddings: list[list[float]]) -> list[float]:
    media = [sum(e[k] for e in embeddings) / len(embeddings)
             for k in range(len(embeddings[0]))]
    norma = math.sqrt(sum(v * v for v in media)) or 1.0
    return [v / norma for v in media]


def qualidade(amostras: list[float]) -> tuple[bool, str]:
    if len(amostras) < 8000:
        return False, "fale um pouco mais (pelo menos meio segundo)"
    pico = max(abs(v) for v in amostras)
    if pico < 0.05:
        return False, "voz baixa demais — chegue mais perto do microfone"
    if pico > 0.99:
        return False, "voz estourando — afaste um pouco do microfone"
    return True, "ok"


# -- persistência: só o centroide, nunca o áudio ------------------------------
def salvar_cadastro(db, embeddings: list[list[float]]) -> None:
    db.definir_config("voice_speaker_centroid", json.dumps(centroide(embeddings)))
    db.definir_config("voice_speaker_samples", str(len(embeddings)))


def cadastro(db) -> list[float] | None:
    bruto = db.config("voice_speaker_centroid")
    if not bruto:
        return None
    try:
        vetor = json.loads(bruto)
        return vetor if isinstance(vetor, list) and len(vetor) == 26 else None
    except json.JSONDecodeError:
        return None


def excluir_cadastro(db) -> None:
    db.definir_config("voice_speaker_centroid", "")
    db.definir_config("voice_speaker_samples", "0")
    db.definir_config("voice_speaker_only_enabled", "0")


def e_a_voz_dele(db, amostras: list[float]) -> tuple[bool, float]:
    """(aceita, similaridade). Zona cinzenta não acorda nem autoriza."""
    centro = cadastro(db)
    if centro is None:
        return False, 0.0
    limiar = float(db.config("voice_speaker_threshold", "0.78") or 0.78)
    sim = similaridade(embedding(amostras), centro)
    return sim >= limiar, sim
