"""Captura e reprodução com QtMultimedia (Windows: WASAPI por baixo).
VAD por energia com limiar/silêncio configuráveis. Indicador de
microfone é responsabilidade da janela — nunca some."""
from __future__ import annotations

import math
import struct

from PySide6.QtCore import QBuffer, QByteArray, QObject, QTimer, Signal
from PySide6.QtMultimedia import (QAudioFormat, QAudioSink, QAudioSource,
                                  QMediaDevices)

TAXA = 16000


class Captura(QObject):
    """Grava até silêncio (VAD) ou teto; emite amostras float mono 16 kHz."""
    terminou = Signal(list)   # amostras
    nivel = Signal(float)     # 0..1 para a alma reagir
    erro = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fonte: QAudioSource | None = None
        self._buffer: QBuffer | None = None
        self._amostras: list[float] = []
        self._falou = False
        self._silencio_ms = 0
        self._limiar = 0.02
        self._silencio_alvo = 900
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._ler)

    @property
    def gravando(self) -> bool:
        return self._fonte is not None

    def iniciar(self, limiar: float = 0.02, silencio_ms: int = 900,
                teto_ms: int = 30000) -> bool:
        if self.gravando:
            return True
        dispositivo = QMediaDevices.defaultAudioInput()
        if dispositivo.isNull():
            self.erro.emit("Nenhum microfone encontrado neste computador.")
            return False
        formato = QAudioFormat()
        formato.setSampleRate(TAXA)
        formato.setChannelCount(1)
        formato.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not dispositivo.isFormatSupported(formato):
            formato = dispositivo.preferredFormat()
        self._limiar, self._silencio_alvo = limiar, silencio_ms
        self._amostras, self._falou, self._silencio_ms = [], False, 0
        self._teto = teto_ms
        self._decorrido = 0
        self._fonte = QAudioSource(dispositivo, formato, self)
        self._taxa_real = formato.sampleRate()
        self._canais = formato.channelCount()
        self._buffer = QBuffer(self)
        self._buffer.open(QBuffer.OpenModeFlag.ReadWrite)
        self._fonte.start(self._buffer)
        self._timer.start(50)
        return True

    def _ler(self) -> None:
        if not self._buffer:
            return
        dados = bytes(self._buffer.data())
        self._buffer.buffer().clear()
        self._buffer.seek(0)
        if len(dados) < 2:
            return
        valores = struct.unpack(f"<{len(dados) // 2}h", dados[:len(dados) // 2 * 2])
        if self._canais > 1:
            valores = valores[::self._canais]
        amostras = [v / 32768.0 for v in valores]
        if self._taxa_real != TAXA:  # reamostragem linear simples
            passo = self._taxa_real / TAXA
            amostras = [amostras[int(i * passo)]
                        for i in range(int(len(amostras) / passo))]
        self._amostras.extend(amostras)
        rms = math.sqrt(sum(v * v for v in amostras) / max(1, len(amostras)))
        self.nivel.emit(min(1.0, rms * 6))
        self._decorrido += 50
        if rms >= self._limiar:
            self._falou, self._silencio_ms = True, 0
        elif self._falou:
            self._silencio_ms += 50
        if (self._falou and self._silencio_ms >= self._silencio_alvo) \
                or self._decorrido >= self._teto:
            self.parar()

    def parar(self) -> None:
        if not self.gravando:
            return
        self._timer.stop()
        self._fonte.stop()
        self._fonte.deleteLater()
        self._fonte = None
        amostras, self._amostras = self._amostras, []
        self.nivel.emit(0.0)
        self.terminou.emit(amostras)


class Reproducao(QObject):
    terminou = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sink: QAudioSink | None = None
        self._buffer: QBuffer | None = None

    def tocar_wav(self, wav: bytes) -> None:
        from .locutor import amostras_de_wav
        amostras = amostras_de_wav(wav)
        formato = QAudioFormat()
        formato.setSampleRate(22050)  # taxa da voz Piper pt_BR-faber-medium
        formato.setChannelCount(1)
        formato.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        dados = b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32767))
                         for v in amostras)
        self._buffer = QBuffer(self)
        self._buffer.setData(QByteArray(dados))
        self._buffer.open(QBuffer.OpenModeFlag.ReadOnly)
        self._sink = QAudioSink(QMediaDevices.defaultAudioOutput(), formato, self)
        self._sink.stateChanged.connect(self._estado)
        self._sink.start(self._buffer)

    def _estado(self, estado) -> None:
        from PySide6.QtMultimedia import QAudio
        if estado == QAudio.State.IdleState:
            self.terminou.emit()

    def parar(self) -> None:
        if self._sink:
            self._sink.stop()
            self._sink = None
