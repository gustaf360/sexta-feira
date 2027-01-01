"""Janela principal: só a alma. Gaveta escondida (☰ / clique na alma /
Ctrl+Shift+P), indicador permanente de microfone, erro sempre visível."""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QMainWindow,
                               QMenu, QMessageBox, QPushButton, QSystemTrayIcon,
                               QTabWidget, QTextEdit, QVBoxLayout, QWidget)

from . import __version__, locutor, resumo as R, voz as V
from .agente import Agente
from .alma import Alma
from .audio import Captura, Reproducao
from .config import caminho_banco
from .db import Banco
from .onboarding import FRASES_CADASTRO, Onboarding
from .windows_util import autostart_ligado, definir_autostart

ESTILO = """
QMainWindow, QDialog { background: #040a14; }
QLabel { color: #dbeafe; }
QPushButton { background: #0b2239; color: #bae6fd; border: 1px solid #155e75;
  border-radius: 8px; padding: 6px 14px; }
QPushButton:hover { background: #123a5c; }
QLineEdit, QTextEdit, QListWidget { background: #07182b; color: #e0f2fe;
  border: 1px solid #164e63; border-radius: 8px; padding: 6px; }
QTabWidget::pane { border: 1px solid #164e63; }
QTabBar::tab { background: #07182b; color: #7dd3fc; padding: 8px 14px; }
QTabBar::tab:selected { background: #0b2239; color: #f0f9ff; }
QCheckBox { color: #dbeafe; }
"""


class Trabalhador(QThread):
    """Roda função fora da interface; resultado volta por sinal."""
    pronto = Signal(object)
    falhou = Signal(str)

    def __init__(self, funcao, parent=None):
        super().__init__(parent)
        self.funcao = funcao

    def run(self):
        try:
            self.pronto.emit(self.funcao())
        except Exception as e:
            self.falhou.emit(str(e))


class Confirmacao(QDialog):
    """Anúncio exato + botões sempre visíveis. Com apenas-a-mim ligado e
    voz cadastrada, ouve a palavra dele; outra voz é ignorada."""

    def __init__(self, janela, anuncio: str):
        super().__init__(janela)
        self.janela = janela
        self.setWindowTitle("Autorização necessária")
        self.resultado = (False, "cancelado_tela")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("⚠️ Ela quer fazer isto:"))
        texto = QLabel(anuncio)
        texto.setWordWrap(True)
        layout.addWidget(texto)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        botoes = QHBoxLayout()
        confirmar = QPushButton("Confirmar")
        confirmar.clicked.connect(lambda: self._decidir(True, "tela"))
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(lambda: self._decidir(False, "cancelado_tela"))
        botoes.addWidget(confirmar)
        botoes.addWidget(cancelar)
        layout.addLayout(botoes)
        self._captura = Captura(self)
        self._captura.terminou.connect(self._ouviu)
        QTimer.singleShot(0, lambda: self._anunciar(anuncio))

    def _decidir(self, aprovado: bool, metodo: str):
        self.resultado = (aprovado, metodo)
        self._captura.parar()
        self.accept()

    def _anunciar(self, anuncio: str):
        db = self.janela.db
        palavra = db.config("voice_authorization_word", "autorizo")
        pode_voz = db.config_bool("voice_speaker_only_enabled") \
            and locutor.cadastro(db) is not None and self.janela.voz.ouve
        if not pode_voz:
            self.status.setText(
                "Confirmação só na tela: autorização por voz exige "
                "'responder apenas a mim' ligado e voz cadastrada.")
            self.janela.falar(anuncio)
            return
        self.status.setText(f"Diga '{palavra}' para autorizar, ou 'cancela'. "
                            "Só a sua voz vale.")
        timeout = int(db.config("voice_authorization_timeout_ms", "15000") or 15000)
        QTimer.singleShot(timeout, lambda: self._decidir(False, "timeout")
                          if self.isVisible() else None)
        self.janela.falar(anuncio, depois=lambda: self._captura.iniciar(
            teto_ms=timeout))

    def _ouviu(self, amostras):
        if not amostras:
            return
        db = self.janela.db
        aceita, _ = locutor.e_a_voz_dele(db, amostras)
        if not aceita:
            self.status.setText("Essa não é a sua voz cadastrada. Ignorado.")
            return
        try:
            transcricao = V.transcrever(self.janela.voz, V.wav_de_amostras(amostras))
        except RuntimeError as e:
            self.status.setText(f"Não consegui ouvir a autorização: {e}")
            return
        decisao = V.decisao_falada(transcricao,
                                   db.config("voice_authorization_word", "autorizo"))
        if decisao == "autoriza":
            self._decidir(True, "voz_reconhecida")
        elif decisao == "cancela":
            self._decidir(False, "cancelado_voz")
        else:
            self.status.setText(f"Ouvi '{transcricao}', mas não é a palavra "
                                "combinada. Nada foi executado ainda.")


class Janela(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Sexta-Feira v{__version__}")
        self.resize(1100, 760)
        self.db = Banco(caminho_banco())
        self.voz = V.detectar_voz()
        self._autodetectar_voz()
        self.captura = Captura(self)
        self.reproducao = Reproducao(self)
        self.ocupada = False
        self._narrando = False
        self._fila_narracao: list[str] = []
        self._cartoes: list[R.Cartao] = []
        self._cartao_atual = 0
        self._trabalhadores: list[Trabalhador] = []
        self.agente = Agente(self.db, self._confirmar)
        self._montar()
        self._bandeja()
        if not self.db.config_bool("onboarding_completed"):
            QTimer.singleShot(600, self._iniciar_onboarding)
        else:
            QTimer.singleShot(600, lambda: self._saudar_e_resumir("abrir"))
        self._timer_wake = QTimer(self)
        self._timer_wake.timeout.connect(self._ciclo_wake)
        self._timer_wake.start(1500)

    # -- construção ---------------------------------------------------------
    def _autodetectar_voz(self):
        """Caminhos encontrados entram sozinhos; TTS nasce ligado se há Piper
        e a primeira conversa ainda não concluiu (correção da v0.14.2)."""
        if self.voz.whisper:
            self.db.definir_config("voice_whisper_path", str(self.voz.whisper))
        if self.voz.modelo_whisper:
            self.db.definir_config("voice_whisper_model", str(self.voz.modelo_whisper))
        if self.voz.piper:
            self.db.definir_config("voice_piper_path", str(self.voz.piper))
        if self.voz.voz_piper:
            self.db.definir_config("voice_piper_model", str(self.voz.voz_piper))
        if self.voz.fala and not self.db.config_bool("onboarding_completed"):
            self.db.definir_config("voice_tts_enabled", "1")

    def _montar(self):
        central = QWidget()
        layout = QVBoxLayout(central)
        topo = QHBoxLayout()
        self.indicador_mic = QLabel("🎙️ Mic desligado")
        topo.addWidget(self.indicador_mic)
        topo.addStretch()
        self.relogio = QLabel("")
        topo.addWidget(self.relogio)
        botao_gaveta = QPushButton("☰")
        botao_gaveta.clicked.connect(self._alternar_gaveta)
        topo.addWidget(botao_gaveta)
        layout.addLayout(topo)

        self.alma = Alma()
        self.alma.mousePressEvent = lambda _e: self._alternar_gaveta()
        layout.addWidget(self.alma, stretch=1)
        self.nome_estado = QLabel("Sexta-Feira · pronta")
        self.nome_estado.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.nome_estado)
        self.ultima_fala = QLabel("")
        self.ultima_fala.setWordWrap(True)
        self.ultima_fala.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.ultima_fala)
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        self.aviso.setStyleSheet("color: #fca5a5;")
        layout.addWidget(self.aviso)
        layout.addLayout(self._montar_cartoes())

        botoes = QHBoxLayout()
        self.botao_falar = QPushButton("🎤 Falar (Ctrl+Espaço)")
        self.botao_falar.clicked.connect(self._falar_agora)
        botoes.addWidget(self.botao_falar)
        self.entrada = QLineEdit()
        self.entrada.setPlaceholderText("Ou digite aqui…")
        self.entrada.returnPressed.connect(
            lambda: self._enviar_texto(self.entrada.text()))
        botoes.addWidget(self.entrada, stretch=1)
        enviar = QPushButton("Enviar")
        enviar.clicked.connect(lambda: self._enviar_texto(self.entrada.text()))
        botoes.addWidget(enviar)
        layout.addLayout(botoes)

        self.gaveta = self._montar_gaveta()
        self.gaveta.setVisible(False)
        layout.addWidget(self.gaveta, stretch=1)
        self.setCentralWidget(central)

        QShortcut(QKeySequence("Ctrl+Space"), self, self._falar_agora)
        QShortcut(QKeySequence("Ctrl+Shift+P"), self, self._alternar_gaveta)
        QShortcut(QKeySequence("Alt+Left"), self,
                  lambda: self._deslizar_cartao(-1))
        QShortcut(QKeySequence("Alt+Right"), self,
                  lambda: self._deslizar_cartao(1))
        QShortcut(QKeySequence("Escape"), self,
                  lambda: self.gaveta.setVisible(False))
        self.captura.nivel.connect(self.alma.definir_nivel)
        self.captura.erro.connect(self._mostrar_erro)
        self._timer_relogio = QTimer(self)
        self._timer_relogio.timeout.connect(self._atualizar_relogio)
        self._timer_relogio.start(1000)
        self._atualizar_relogio()
        self._atualizar_indicador()


    # -- cartões deslizantes, saudação e resumo do dia (v0.16.0) -------------
    def _montar_cartoes(self) -> QHBoxLayout:
        faixa = QHBoxLayout()
        anterior = QPushButton("‹")
        anterior.setToolTip("Cartão anterior (Alt+←)")
        anterior.clicked.connect(lambda: self._deslizar_cartao(-1))
        faixa.addWidget(anterior)
        caixa = QVBoxLayout()
        self.cartao_titulo = QLabel("")
        self.cartao_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cartao_titulo.setStyleSheet("font-weight: bold; color: #7dd3fc;")
        caixa.addWidget(self.cartao_titulo)
        self.cartao_texto = QLabel("")
        self.cartao_texto.setWordWrap(True)
        self.cartao_texto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cartao_texto.setMinimumHeight(44)
        caixa.addWidget(self.cartao_texto)
        self.cartao_pontos = QLabel("")
        self.cartao_pontos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caixa.addWidget(self.cartao_pontos)
        faixa.addLayout(caixa, stretch=1)
        proximo = QPushButton("›")
        proximo.setToolTip("Próximo cartão (Alt+→)")
        proximo.clicked.connect(lambda: self._deslizar_cartao(1))
        faixa.addWidget(proximo)
        self.botao_parar_resumo = QPushButton("⏹ Parar resumo")
        self.botao_parar_resumo.setVisible(False)
        self.botao_parar_resumo.clicked.connect(self._parar_narracao)
        faixa.addWidget(self.botao_parar_resumo)
        return faixa

    def _mostrar_cartao(self):
        if not self._cartoes:
            self.cartao_titulo.setText("")
            self.cartao_texto.setText("")
            self.cartao_pontos.setText("")
            return
        self._cartao_atual %= len(self._cartoes)
        cartao = self._cartoes[self._cartao_atual]
        self.cartao_titulo.setText(cartao.titulo)
        self.cartao_texto.setText("\n".join(cartao.linhas))
        self.cartao_pontos.setText(" ".join(
            "●" if i == self._cartao_atual else "○"
            for i in range(len(self._cartoes))))

    def _deslizar_cartao(self, passo: int):
        if self._cartoes:
            self._cartao_atual = (self._cartao_atual + passo) % len(self._cartoes)
            self._mostrar_cartao()

    def _atualizar_cartoes(self, narrar: bool = False):
        """Cartões locais na hora; clima/manchetes (se configurados) chegam
        por trabalhador, sem travar a tela nem buscar nada não autorizado."""
        from datetime import datetime
        agora = datetime.now()
        locais = [R.cartao_agenda(self.db, agora), R.cartao_mercado()]
        self._cartoes = [locais[0],
                         R.Cartao("🌤️ Clima", ["Buscando…"] if
                                  self.db.config_bool("weather_enabled")
                                  else ["Não ligado. Ligue na gaveta Config e "
                                        "digite as coordenadas da sua cidade."],
                                  ligado=self.db.config_bool("weather_enabled")),
                         R.Cartao("📰 Manchetes", ["Buscando…"] if
                                  self.db.config("news_feed_url").strip()
                                  else ["Não ligado. Configure um feed de "
                                        "notícias na gaveta Config."],
                                  ligado=bool(self.db.config("news_feed_url").strip())),
                         locais[1]]
        self._mostrar_cartao()

        def montar():
            return R.montar_cartoes(self.db, agora)

        def pronto(cartoes):
            self._cartoes = cartoes
            self._mostrar_cartao()
            if narrar:
                self._narrar(R.frases_narradas(self.db, cartoes, agora))

        self._rodar(montar, pronto,
                    lambda e: self._mostrar_aviso(f"Resumo falhou: {e}"))

    def _saudar_e_resumir(self, origem: str):
        """Ao abrir e ao acordar pelo nome: saudação por horário visível e
        falada; resumo narrado só se ligado (padrão: só dados locais)."""
        from datetime import datetime
        saudacao = R.saudacao(datetime.now(),
                              self.db.config("user_display_name"))
        self.ultima_fala.setText(f"Sexta-Feira: {saudacao}")
        self.historico.append(f"Sexta-Feira: {saudacao}")
        if self.db.config_bool("daily_summary_enabled", padrao=True):
            self._atualizar_cartoes(narrar=True)
        else:
            self._atualizar_cartoes(narrar=False)
            self.falar(saudacao)

    def _narrar(self, frases: list[str]):
        if not self.db.config_bool("voice_tts_enabled") or not self.voz.fala:
            # Sem voz: o resumo inteiro fica visível de uma vez na alma.
            self.ultima_fala.setText("Sexta-Feira: " + " ".join(frases))
            for frase in frases:
                self.historico.append(f"Sexta-Feira: {frase}")
            return
        self._fila_narracao = list(frases)
        self._narrando = True
        self.botao_parar_resumo.setVisible(True)
        self._proxima_frase()

    def _proxima_frase(self):
        if not self._narrando or not self._fila_narracao:
            self._encerrar_narracao()
            return
        frase = self._fila_narracao.pop(0)
        self.ultima_fala.setText(f"Sexta-Feira: {frase}")
        self.historico.append(f"Sexta-Feira: {frase}")
        self.falar(frase, depois=self._proxima_frase)

    def _encerrar_narracao(self):
        self._narrando = False
        self._fila_narracao = []
        self.botao_parar_resumo.setVisible(False)
        if not self.ocupada:
            self._estado("ociosa", "pronta")

    def _parar_narracao(self):
        if self._narrando:
            self.reproducao.parar()
            self._encerrar_narracao()
            self._mostrar_aviso("Resumo interrompido.")

    def _montar_gaveta(self) -> QTabWidget:
        abas = QTabWidget()
        # Conversa
        conversa = QWidget()
        lc = QVBoxLayout(conversa)
        self.historico = QTextEdit(readOnly=True)
        lc.addWidget(self.historico)
        abas.addTab(conversa, "Conversa")
        # Voz
        voz_w = QWidget()
        lv = QVBoxLayout(voz_w)
        falta = self.voz.faltando()
        lv.addWidget(QLabel("Ouvido e voz detectados." if not falta else
                            "Falta instalar: " + ", ".join(falta) +
                            " (veja scripts/baixar-modelos.ps1)"))
        self.chk_tts = QCheckBox("Responder falando")
        self.chk_tts.setChecked(self.db.config_bool("voice_tts_enabled"))
        self.chk_tts.toggled.connect(
            lambda v: self.db.definir_config("voice_tts_enabled", "1" if v else "0"))
        lv.addWidget(self.chk_tts)
        self.chk_wake = QCheckBox("Chamar pelo nome")
        self.chk_wake.setChecked(self.db.config_bool("voice_wake_word_enabled"))
        self.chk_wake.toggled.connect(self._ligar_wake)
        lv.addWidget(self.chk_wake)
        self.chk_apenas = QCheckBox("Responder apenas a mim (voz cadastrada)")
        self.chk_apenas.setChecked(self.db.config_bool("voice_speaker_only_enabled"))
        self.chk_apenas.toggled.connect(self._ligar_apenas_eu)
        lv.addWidget(self.chk_apenas)
        cadastrar = QPushButton("Cadastrar minha voz (5 frases)")
        cadastrar.clicked.connect(self._cadastrar_voz)
        lv.addWidget(cadastrar)
        excluir = QPushButton("Excluir cadastro de voz")
        excluir.clicked.connect(lambda: (locutor.excluir_cadastro(self.db),
                                         self._mostrar_aviso("Cadastro de voz excluído.")))
        lv.addWidget(excluir)
        lv.addStretch()
        abas.addTab(voz_w, "Voz")
        # Tarefas e Memória
        tarefas_w = QWidget()
        lt = QVBoxLayout(tarefas_w)
        self.lista_tarefas = QListWidget()
        lt.addWidget(self.lista_tarefas)
        abas.addTab(tarefas_w, "Tarefas")
        memoria_w = QWidget()
        lm = QVBoxLayout(memoria_w)
        self.lista_memorias = QListWidget()
        lm.addWidget(self.lista_memorias)
        abas.addTab(memoria_w, "Memória")
        # Config
        config_w = QWidget()
        lg = QVBoxLayout(config_w)
        self.chk_acesso = QCheckBox("Acesso total (nível 3, sempre com autorização)")
        self.chk_acesso.setChecked(self.db.config_bool("acesso_total"))
        self.chk_acesso.toggled.connect(
            lambda v: self.db.definir_config("acesso_total", "1" if v else "0"))
        lg.addWidget(self.chk_acesso)
        self.chk_autostart = QCheckBox("Iniciar junto com o Windows")
        self.chk_autostart.setChecked(autostart_ligado())
        self.chk_autostart.toggled.connect(
            lambda v: self._mostrar_aviso(definir_autostart(v)))
        lg.addWidget(self.chk_autostart)
        self.chk_resumo = QCheckBox("Resumo do dia ao abrir e ao acordar")
        self.chk_resumo.setChecked(
            self.db.config_bool("daily_summary_enabled", padrao=True))
        self.chk_resumo.toggled.connect(
            lambda v: self.db.definir_config(
                "daily_summary_enabled", "1" if v else "0"))
        lg.addWidget(self.chk_resumo)
        ouvir_resumo = QPushButton("Ouvir o resumo do dia agora")
        ouvir_resumo.clicked.connect(lambda: self._saudar_e_resumir("manual"))
        lg.addWidget(ouvir_resumo)
        self.chk_clima = QCheckBox("Clima no resumo (Open-Meteo, sem chave)")
        self.chk_clima.setChecked(self.db.config_bool("weather_enabled"))
        self.chk_clima.toggled.connect(
            lambda v: self.db.definir_config(
                "weather_enabled", "1" if v else "0"))
        lg.addWidget(self.chk_clima)
        self.campo_cidade = QLineEdit(self.db.config("weather_label"))
        self.campo_cidade.setPlaceholderText("Cidade do clima (ex.: Manaus)")
        lg.addWidget(self.campo_cidade)
        self.campo_lat = QLineEdit(self.db.config("weather_latitude"))
        self.campo_lat.setPlaceholderText("Latitude (ex.: -3.1190)")
        lg.addWidget(self.campo_lat)
        self.campo_lon = QLineEdit(self.db.config("weather_longitude"))
        self.campo_lon.setPlaceholderText("Longitude (ex.: -60.0217)")
        lg.addWidget(self.campo_lon)
        self.campo_feed = QLineEdit(self.db.config("news_feed_url"))
        self.campo_feed.setPlaceholderText(
            "Feed de manchetes RSS/Atom (vazio = desligado)")
        lg.addWidget(self.campo_feed)
        salvar_fontes = QPushButton("Salvar clima e manchetes")
        salvar_fontes.clicked.connect(self._salvar_fontes_resumo)
        lg.addWidget(salvar_fontes)
        refazer = QPushButton("Refazer configuração por voz")
        refazer.clicked.connect(self._iniciar_onboarding)
        lg.addWidget(refazer)
        lg.addWidget(QLabel(f"Sexta-Feira v{__version__} · Python · banco local, "
                            "sem segredos. Chaves de nuvem só por variável de ambiente."))
        lg.addStretch()
        abas.addTab(config_w, "Config")
        return abas

    def _salvar_fontes_resumo(self):
        self.db.definir_config("weather_label", self.campo_cidade.text().strip())
        self.db.definir_config("weather_latitude", self.campo_lat.text().strip())
        self.db.definir_config("weather_longitude", self.campo_lon.text().strip())
        self.db.definir_config("news_feed_url", self.campo_feed.text().strip())
        self._mostrar_aviso("Fontes do resumo salvas. Nada é buscado sem "
                            "você ter ligado/configurado.")
        self._atualizar_cartoes()

    def _bandeja(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        bandeja = QSystemTrayIcon(self)
        menu = QMenu()
        abrir = QAction("Abrir a Sexta-Feira", self)
        abrir.triggered.connect(lambda: (self.show(), self.raise_()))
        sair = QAction("Sair", self)
        sair.triggered.connect(QApplication.quit)
        menu.addAction(abrir)
        menu.addAction(sair)
        bandeja.setContextMenu(menu)
        bandeja.setToolTip("Sexta-Feira")
        bandeja.show()
        self._bandeja_ref = bandeja

    # -- estado e avisos ------------------------------------------------------
    def _atualizar_relogio(self):
        from datetime import datetime
        self.relogio.setText(datetime.now().strftime("%d/%m/%Y %H:%M"))

    def _atualizar_indicador(self):
        if self.captura.gravando:
            texto = "🔴 Ouvindo…"
        elif self.db.config_bool("voice_wake_word_enabled"):
            texto = "🎙️ Ouvindo chamada"
        else:
            texto = "🎙️ Mic desligado"
        self.indicador_mic.setText(texto)

    def _estado(self, estado: str, rotulo: str):
        self.alma.definir_estado(estado)
        self.nome_estado.setText(f"Sexta-Feira · {rotulo}")

    def _mostrar_erro(self, mensagem: str):
        self.aviso.setText(f"⚠️ {mensagem}")
        self._estado("erro", "algo falhou")
        self.historico.append(f"[erro] {mensagem}")

    def _mostrar_aviso(self, mensagem: str):
        self.aviso.setText(mensagem)

    def _alternar_gaveta(self):
        self.gaveta.setVisible(not self.gaveta.isVisible())
        if self.gaveta.isVisible():
            self._recarregar_listas()

    def _recarregar_listas(self):
        self.lista_tarefas.clear()
        for t in self.db.tarefas():
            self.lista_tarefas.addItem(f"{'[x]' if t['done'] else '[ ]'} {t['title']}")
        self.lista_memorias.clear()
        for m in self.db.memorias():
            self.lista_memorias.addItem(f"{m['content']}  ({m['origin']})")

    def _rodar(self, funcao, ao_pronto, ao_falhar=None):
        trabalhador = Trabalhador(funcao, self)
        trabalhador.pronto.connect(ao_pronto)
        trabalhador.falhou.connect(ao_falhar or self._mostrar_erro)
        trabalhador.finished.connect(
            lambda: self._trabalhadores.remove(trabalhador)
            if trabalhador in self._trabalhadores else None)
        self._trabalhadores.append(trabalhador)
        trabalhador.start()

    # -- conversa ---------------------------------------------------------------
    def _enviar_texto(self, texto: str):
        texto = texto.strip()
        if not texto or self.ocupada:
            return
        self.entrada.clear()
        self._turno(texto)

    def _turno(self, texto: str):
        if self._narrando and R.eh_pedido_de_parar(texto):
            self._parar_narracao()
            self.ultima_fala.setText("Sexta-Feira: Parei o resumo.")
            return
        self.ocupada = True
        self.aviso.setText("")
        self.ultima_fala.setText(f"Você: {texto}")
        self.historico.append(f"Você: {texto}")
        self._estado("pensando", "pensando…")
        self._rodar(lambda: self.agente.conversar(texto), self._resposta_pronta)

    def _resposta_pronta(self, resultado):
        self.ocupada = False
        self._narrando = False
        self._fila_narracao: list[str] = []
        self._cartoes: list[R.Cartao] = []
        self._cartao_atual = 0
        for acao in resultado.acoes:
            self.historico.append(acao)
        if resultado.erro:
            self._mostrar_erro(resultado.erro)
            self.falar("Algo falhou. O erro está na tela.")
            return
        self.ultima_fala.setText(f"Sexta-Feira: {resultado.texto}")
        self.historico.append(f"Sexta-Feira: {resultado.texto}")
        if resultado.motivo:
            self.historico.append(f"[{resultado.provedor}/{resultado.modelo} — {resultado.motivo}]")
        self._estado("ociosa", "pronta")
        self.falar(resultado.texto)

    def falar(self, texto: str, depois=None):
        if not self.db.config_bool("voice_tts_enabled") or not self.voz.fala:
            if depois:
                depois()
            return
        self._estado("falando", "falando…")

        def sintetizar():
            return V.sintetizar(self.voz, texto[:600])

        def tocar(wav):
            self.reproducao.tocar_wav(wav)
            if depois:
                self.reproducao.terminou.connect(depois, Qt.ConnectionType.SingleShotConnection)
            else:
                self.reproducao.terminou.connect(
                    lambda: self._estado("ociosa", "pronta"),
                    Qt.ConnectionType.SingleShotConnection)

        self._rodar(sintetizar, tocar,
                    lambda e: (self._mostrar_aviso(f"Voz falhou: {e}"),
                               depois() if depois else None))

    # -- confirmação (chamada da thread do agente) ------------------------------
    def _confirmar(self, ferramenta, args, anuncio: str):
        caixa: dict = {}
        pronto = threading.Event()

        def mostrar():
            self._estado("aguardando", "aguardando sua autorização")
            dialogo = Confirmacao(self, anuncio)
            dialogo.exec()
            caixa["resultado"] = dialogo.resultado
            pronto.set()

        QTimer.singleShot(0, mostrar)
        pronto.wait(timeout=180)
        return caixa.get("resultado", (False, "timeout"))

    # -- voz: falar agora, wake, cadastro ----------------------------------------
    def _falar_agora(self):
        if self.captura.gravando:
            self.captura.parar()
            return
        if not self.voz.ouve:
            self._mostrar_erro("Ouvido não configurado: falta " +
                               ", ".join(self.voz.faltando()))
            return
        self._estado("ouvindo", "ouvindo… (clique de novo para enviar)")
        self.captura.terminou.connect(self._transcrever_e_enviar,
                                      Qt.ConnectionType.SingleShotConnection)
        self.captura.iniciar(
            limiar=float(self.db.config("voice_vad_threshold", "0.02") or 0.02),
            silencio_ms=int(self.db.config("voice_vad_silence_ms", "900") or 900))
        self._atualizar_indicador()

    def _transcrever_e_enviar(self, amostras):
        self._atualizar_indicador()
        if not amostras:
            self._estado("ociosa", "pronta")
            return
        if self.db.config_bool("voice_speaker_only_enabled") and \
                self.db.config_bool("voice_speaker_apply_push_to_talk"):
            aceita, _ = locutor.e_a_voz_dele(self.db, amostras)
            if not aceita:
                self._mostrar_aviso("Essa não é a sua voz cadastrada.")
                self._estado("ociosa", "pronta")
                return
        self._estado("pensando", "transcrevendo…")
        self._rodar(
            lambda: V.transcrever(self.voz, V.wav_de_amostras(amostras)),
            lambda texto: self._turno(texto) if texto else
            self._mostrar_aviso("Não entendi nada — tente de novo."))

    def _ligar_wake(self, ligar: bool):
        if ligar and not self.voz.ouve:
            self._mostrar_erro("Chamar pelo nome exige o ouvido: falta " +
                               ", ".join(self.voz.faltando()))
            self.chk_wake.setChecked(False)
            return
        self.db.definir_config("voice_wake_word_enabled", "1" if ligar else "0")
        self._atualizar_indicador()

    def _ligar_apenas_eu(self, ligar: bool):
        if ligar and locutor.cadastro(self.db) is None:
            self._mostrar_erro("Cadastre sua voz primeiro (5 frases).")
            self.chk_apenas.setChecked(False)
            return
        self.db.definir_config("voice_speaker_only_enabled", "1" if ligar else "0")

    def _ciclo_wake(self):
        if self.ocupada or self.captura.gravando or \
                not self.db.config_bool("voice_wake_word_enabled") or not self.voz.ouve:
            return
        self.captura.terminou.connect(self._segmento_wake,
                                      Qt.ConnectionType.SingleShotConnection)
        self.captura.iniciar(teto_ms=4000, silencio_ms=700)
        self._atualizar_indicador()

    def _segmento_wake(self, amostras):
        self._atualizar_indicador()
        if not amostras or len(amostras) < 8000:
            return
        if self.db.config_bool("voice_speaker_only_enabled"):
            aceita, _ = locutor.e_a_voz_dele(self.db, amostras)
            if not aceita:
                return  # outra pessoa: silêncio total, nada registrado

        def analisar():
            texto = V.transcrever(self.voz, V.wav_de_amostras(amostras))
            return V.chamou_pelo_nome(
                texto, self.db.config("voice_wake_phrase", "sexta-feira"),
                self.db.config("voice_wake_sensitivity", "normal"))

        def decidir(resultado):
            acordou, comando = resultado
            if not acordou:
                return
            self.show()
            self.raise_()
            if comando:
                self._turno(comando)
            else:
                self._estado("ouvindo", "pode falar")
                self._saudar_e_resumir("acordar")
                if not self._narrando:
                    self.falar("Pois não?", depois=self._falar_agora)

        self._rodar(analisar, decidir, lambda _e: None)

    def _cadastrar_voz(self, ao_terminar=None):
        embeddings: list[list[float]] = []
        indice = [0]

        def pedir_frase():
            if indice[0] >= len(FRASES_CADASTRO):
                locutor.salvar_cadastro(self.db, embeddings)
                self._mostrar_aviso("Voz cadastrada. Só a assinatura ficou guardada.")
                self.falar("Voz cadastrada.")
                if ao_terminar:
                    ao_terminar(True)
                return
            frase = FRASES_CADASTRO[indice[0]]
            self.ultima_fala.setText(f"Repita: “{frase}” ({indice[0] + 1}/5)")
            self._estado("ouvindo", "cadastrando sua voz…")
            self.captura.terminou.connect(receber, Qt.ConnectionType.SingleShotConnection)
            self.captura.iniciar(silencio_ms=900, teto_ms=10000)

        def receber(amostras):
            ok, motivo = locutor.qualidade(amostras)
            if not ok:
                self._mostrar_aviso(f"De novo: {motivo}.")
                pedir_frase()
                return
            try:
                embeddings.append(locutor.embedding(amostras))
            except ValueError as e:
                self._mostrar_aviso(f"De novo: {e}.")
                pedir_frase()
                return
            indice[0] += 1
            pedir_frase()

        pedir_frase()

    # -- onboarding por voz ---------------------------------------------------------
    def _iniciar_onboarding(self):
        self._onboarding = Onboarding(self.db, self.voz)
        self._perguntar_onboarding()

    def _perguntar_onboarding(self):
        ob = self._onboarding
        if ob.concluido:
            self._estado("ociosa", "pronta")
            return
        pergunta = ob.pergunta()
        self.ultima_fala.setText(pergunta)
        self._estado("falando", "primeira conversa")
        if ob.passo == "resumo":
            self.falar(pergunta)
            ob.responder("")
            QTimer.singleShot(500, self._perguntar_onboarding)
            return
        caixa = QMessageBox(self)
        caixa.setWindowTitle("Primeira conversa")
        caixa.setText(pergunta)
        caixa.setInformativeText("Responda falando, ou use os botões.")
        sim = caixa.addButton("Sim", QMessageBox.ButtonRole.YesRole)
        nao = caixa.addButton("Não", QMessageBox.ButtonRole.NoRole)
        depois = caixa.addButton("Configurar depois", QMessageBox.ButtonRole.RejectRole)
        self.falar(pergunta)
        if self.voz.ouve:
            self.captura.terminou.connect(
                lambda amostras: self._resposta_onboarding(caixa, amostras),
                Qt.ConnectionType.SingleShotConnection)
            self.captura.iniciar(silencio_ms=1000, teto_ms=15000)
            self._atualizar_indicador()
        caixa.exec()
        self.captura.parar()
        clicado = caixa.clickedButton()
        if clicado is depois:
            self._mostrar_aviso("Configuração adiada; pergunto na próxima abertura.")
            self._estado("ociosa", "pronta")
        elif clicado in (sim, nao):
            self._aplicar_resposta_onboarding("sim" if clicado is sim else "não")

    def _resposta_onboarding(self, caixa, amostras):
        self._atualizar_indicador()
        if not caixa.isVisible() or not amostras:
            return
        self._rodar(
            lambda: V.transcrever(self.voz, V.wav_de_amostras(amostras)),
            lambda texto: (caixa.done(0), self._aplicar_resposta_onboarding(texto))
            if caixa.isVisible() else None)

    def _aplicar_resposta_onboarding(self, texto: str):
        ob = self._onboarding
        if ob.passo == "cadastro" and V.sim_ou_nao(texto):
            ob.responder(texto)
            self._cadastrar_voz(ao_terminar=lambda ok: (
                ob.registrar_cadastro(ok), self._perguntar_onboarding()))
            return
        confirmacao = ob.responder(texto)
        if confirmacao is None:
            self._mostrar_aviso("Não entendi — pode repetir?")
            self.falar("Não entendi. Pode repetir?")
            QTimer.singleShot(800, self._perguntar_onboarding)
            return
        if confirmacao:
            self.falar(confirmacao)
        QTimer.singleShot(600, self._perguntar_onboarding)


def main() -> int:
    app = QApplication([])
    app.setApplicationName("Sexta-Feira")
    app.setStyleSheet(ESTILO)
    janela = Janela()
    janela.show()
    return app.exec()
