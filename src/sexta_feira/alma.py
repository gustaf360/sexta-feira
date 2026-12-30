"""A alma: reator animado em canvas Qt (QPainter), sem WebEngine.
Visual aprovado: fundo escuro, anéis ciano girando, núcleo luminoso,
partículas. Estados: ociosa, ouvindo, pensando, falando, aguardando."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

CORES = {
    "ociosa": QColor(56, 189, 248),
    "ouvindo": QColor(52, 255, 190),
    "pensando": QColor(167, 139, 250),
    "falando": QColor(96, 220, 255),
    "aguardando": QColor(251, 191, 36),
    "erro": QColor(248, 113, 113),
}


class Alma(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.estado = "ociosa"
        self.nivel = 0.0  # 0..1, energia da voz
        self._t = 0.0
        self._particulas = [
            (random.uniform(0, 2 * math.pi), random.uniform(0.55, 1.0),
             random.uniform(0.2, 1.0)) for _ in range(90)]
        self.setMinimumSize(320, 320)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30 fps: leve para CPU disputada

    def definir_estado(self, estado: str) -> None:
        self.estado = estado if estado in CORES else "ociosa"
        self.update()

    def definir_nivel(self, nivel: float) -> None:
        self.nivel = max(0.0, min(1.0, nivel))

    def _tick(self) -> None:
        if not self.isVisible():
            return
        velocidade = {"ociosa": 0.012, "ouvindo": 0.03, "pensando": 0.05,
                      "falando": 0.04, "aguardando": 0.02, "erro": 0.006}[self.estado]
        self._t += velocidade
        self.update()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(4, 10, 20))
        cx, cy = w / 2, h / 2
        raio = min(w, h) * 0.36
        cor = CORES[self.estado]
        pulso = 1 + 0.05 * math.sin(self._t * 6) + 0.25 * self.nivel

        # halo
        halo = QRadialGradient(cx, cy, raio * 2.1)
        halo.setColorAt(0, QColor(cor.red(), cor.green(), cor.blue(), 70))
        halo.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(halo)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(cx - raio * 2.1), int(cy - raio * 2.1),
                      int(raio * 4.2), int(raio * 4.2))

        # partículas orbitando
        for angulo, distancia, brilho in self._particulas:
            a = angulo + self._t * (0.4 + brilho * 0.6)
            r = raio * (1.15 + distancia * 0.75)
            x, y = cx + r * math.cos(a), cy + r * math.sin(a) * 0.92
            alfa = int(40 + 120 * brilho * (0.6 + 0.4 * math.sin(self._t * 4 + angulo)))
            p.setBrush(QColor(cor.red(), cor.green(), cor.blue(), alfa))
            tamanho = 1.5 + brilho * 2.5
            p.drawEllipse(int(x - tamanho / 2), int(y - tamanho / 2),
                          int(tamanho), int(tamanho))

        # anéis segmentados girando em sentidos opostos
        for i, (fator, segmentos, sentido, largura) in enumerate([
                (1.0, 24, 1, 3), (0.82, 16, -1, 5), (0.64, 36, 1, 2)]):
            r = raio * fator * pulso
            caneta = QPen(QColor(cor.red(), cor.green(), cor.blue(), 200 - i * 40))
            caneta.setWidth(largura)
            p.setPen(caneta)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for s in range(segmentos):
                if s % 3 == 2:
                    continue
                inicio = (self._t * sentido * 40 + s * 360 / segmentos) % 360
                p.drawArc(int(cx - r), int(cy - r), int(2 * r), int(2 * r),
                          int(inicio * 16), int(360 / segmentos * 0.62 * 16))

        # núcleo luminoso
        nucleo = QRadialGradient(cx, cy, raio * 0.42 * pulso)
        nucleo.setColorAt(0, QColor(255, 255, 255, 255))
        nucleo.setColorAt(0.35, QColor(cor.red(), cor.green(), cor.blue(), 235))
        nucleo.setColorAt(1, QColor(cor.red(), cor.green(), cor.blue(), 0))
        p.setBrush(nucleo)
        p.setPen(Qt.PenStyle.NoPen)
        r = raio * 0.42 * pulso
        p.drawEllipse(int(cx - r), int(cy - r), int(2 * r), int(2 * r))
        p.end()
