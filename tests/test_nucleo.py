import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sexta_feira import ferramentas as F
from sexta_feira import locutor, voz as V
from sexta_feira.agente import _chamada_json_reserva
from sexta_feira.db import Banco
from sexta_feira.onboarding import Onboarding, extrair_nome
from sexta_feira.roteador import parece_complexo


def banco(tmp_path):
    return Banco(tmp_path / "teste.db")


def test_migracoes_e_padroes(tmp_path):
    db = banco(tmp_path)
    versoes = [r[0] for r in db.conn.execute("SELECT version FROM schema_migrations")]
    assert versoes == list(range(1, 12))
    assert db.config("acesso_total") == "0"          # nasce desligado
    assert db.config("router_mode") == "auto"        # ela decide
    assert db.config("voice_speaker_only_enabled") == "0"
    assert db.conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert db.conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_segredo_recusado_no_banco(tmp_path):
    db = banco(tmp_path)
    try:
        db.definir_config("openai_api_key", "sk-x")
        raise AssertionError("deveria recusar")
    except ValueError:
        pass


def test_memoria_e_tarefas(tmp_path):
    db = banco(tmp_path)
    db.lembrar("gosta de café sem açúcar")
    assert db.memorias()[0]["content"].startswith("gosta")
    db.criar_tarefa("testar a Sexta-Feira")
    assert db.tarefas()[0]["title"] == "testar a Sexta-Feira"


def test_validacao_rigida():
    reg = F.registro()
    assert F.validar_argumentos(reg["criar_tarefa"], {"titulo": "x"}) is None
    assert F.validar_argumentos(reg["criar_tarefa"], {}) is not None
    assert F.validar_argumentos(reg["criar_tarefa"], {"titulo": "x", "extra": 1})
    assert F.validar_argumentos(reg["criar_tarefa"], {"titulo": 3})
    assert F.validar_argumentos(reg["encerrar_processo"], {"pid": True})


def test_acesso_total_esconde_nivel3(tmp_path):
    db = banco(tmp_path)
    nomes = {d["name"] for d in F.definicoes_para_ia(db)}
    assert "executar_comando" not in nomes
    db.definir_config("acesso_total", "1")
    nomes = {d["name"] for d in F.definicoes_para_ia(db)}
    assert "executar_comando" in nomes


def test_guardas():
    assert F.comando_recusado("sudo rm -rf /") is not None
    assert F.comando_recusado("dir") is None
    assert F.alvo_catastrofico(Path.home())
    assert F.alvo_catastrofico(Path("/"))


def test_wake_word():
    assert V.chamou_pelo_nome("Sexta-Feira, pausa a música") == (True, "pausa a musica")
    assert V.chamou_pelo_nome("oi sexta-feira") == (True, "")
    assert V.chamou_pelo_nome("amanhã é sexta-feira")[0] is False
    assert V.chamou_pelo_nome("sexta")[0] is False
    assert V.chamou_pelo_nome("feira livre")[0] is False


def test_autorizacao_e_sim_nao():
    assert V.decisao_falada("autorizo") == "autoriza"
    assert V.decisao_falada("autorizo, não, cancela") == "cancela"
    assert V.decisao_falada("talvez") == "indefinido"
    assert V.sim_ou_nao("sim, pode") is True
    assert V.sim_ou_nao("não") is False
    assert V.sim_ou_nao("sim, não") is None
    assert V.sim_ou_nao("talvez") is None


def _tom(freq, segundos=1.0, taxa=16000):
    return [0.5 * math.sin(2 * math.pi * freq * i / taxa)
            + 0.25 * math.sin(2 * math.pi * freq * 2 * i / taxa)
            for i in range(int(segundos * taxa))]


def test_locutor_embedding_e_cadastro(tmp_path):
    db = banco(tmp_path)
    a = locutor.embedding(_tom(140))
    b = locutor.embedding(_tom(145))
    c = locutor.embedding(_tom(320))
    assert len(a) == 26
    assert locutor.similaridade(a, b) > locutor.similaridade(a, c)
    locutor.salvar_cadastro(db, [a, b])
    assert locutor.cadastro(db) is not None
    locutor.excluir_cadastro(db)
    assert locutor.cadastro(db) is None
    assert db.config_bool("voice_speaker_only_enabled") is False


def test_wav_normaliza_pico():
    wav = V.wav_de_amostras([0.01 * math.sin(i / 10) for i in range(16000)])
    amostras = locutor.amostras_de_wav(wav)
    assert max(abs(v) for v in amostras) > 0.5


def test_onboarding_ambiguo_repete_e_apenas_eu_exige_cadastro(tmp_path):
    db = banco(tmp_path)
    ob = Onboarding(db, None)
    assert ob.responder("meu nome é Gustavo") is not None
    assert db.config("user_display_name") == "Gustavo"
    assert ob.responder("talvez") is None       # ambíguo repete
    ob.responder("sim")                          # falar
    ob.responder("não")                          # cadastro recusado
    ob.responder("sim")                          # chamar pelo nome
    ob.responder("sim")                          # apenas eu, sem cadastro
    assert db.config_bool("voice_speaker_only_enabled") is False
    ob.responder("não")                          # acesso total
    assert db.config_bool("acesso_total") is False
    ob.responder("autorizo executar")
    assert db.config("voice_authorization_word") == "autorizo executar"


def test_nome_e_roteador():
    assert extrair_nome("me chama de Gustavo") == "Gustavo"
    assert parece_complexo("refatore esse código para mim")
    assert not parece_complexo("que horas são?")


def test_json_reserva_estrito():
    chamada = _chamada_json_reserva(
        '```json\n{"ferramenta": "hora_atual", "argumentos": {}}\n```')
    assert chamada.nome == "hora_atual"
    assert _chamada_json_reserva("vou chamar hora_atual agora") is None


# -- v0.16.0: saudação, resumo do dia e cartões -----------------------------
from datetime import datetime, timedelta

from sexta_feira import resumo as R


def test_saudacao_por_faixa_de_horario():
    assert R.saudacao(datetime(2027, 1, 1, 8, 0), "Gustavo") == "Bom dia, Gustavo."
    assert R.saudacao(datetime(2027, 1, 1, 5, 0), "Gustavo") == "Bom dia, Gustavo."
    assert R.saudacao(datetime(2027, 1, 1, 12, 0), "Gustavo") == "Boa tarde, Gustavo."
    assert R.saudacao(datetime(2027, 1, 1, 17, 59), "Gustavo") == "Boa tarde, Gustavo."
    assert R.saudacao(datetime(2027, 1, 1, 18, 0), "Gustavo") == "Boa noite, Gustavo."
    assert R.saudacao(datetime(2027, 1, 1, 23, 30), "Gustavo") == "Boa noite, Gustavo."
    assert R.saudacao(datetime(2027, 1, 1, 3, 0), "Gustavo") == "Boa noite, Gustavo."
    assert R.saudacao(datetime(2027, 1, 1, 8, 0), "") == "Bom dia."


def test_resumo_sem_fontes_e_honesto(tmp_path):
    db = banco(tmp_path)
    assert db.config_bool("daily_summary_enabled", padrao=True) is True
    assert db.config("news_feed_url") == ""
    agora = datetime(2027, 1, 1, 8, 0)
    # Buscadores que explodem se forem chamados: sem fonte configurada,
    # nenhuma rede é tocada.
    def proibido(*_a, **_k):
        raise AssertionError("rede chamada sem fonte configurada")
    cartoes = R.montar_cartoes(db, agora, proibido, proibido)
    por_titulo = {c.titulo: c for c in cartoes}
    assert por_titulo["🌤️ Clima"].ligado is False
    assert "Não ligado" in por_titulo["🌤️ Clima"].linhas[0]
    assert por_titulo["📰 Manchetes"].ligado is False
    assert por_titulo["💹 Mercado"].ligado is False
    assert "não invento" in por_titulo["💹 Mercado"].linhas[0]
    frases = R.frases_narradas(db, cartoes, agora)
    assert frases[0] == "Bom dia."          # sem nome configurado ainda
    assert all("clima" not in f.lower() for f in frases)
    assert all("manchete" not in f.lower() for f in frases)


def test_resumo_com_dados_locais(tmp_path):
    db = banco(tmp_path)
    db.definir_config("user_display_name", "Gustavo")
    agora = datetime(2027, 1, 1, 20, 0)
    with db.conn:
        db.conn.execute(
            "INSERT INTO tasks (title, due_at) VALUES (?, ?)",
            ("estudar anatomia", "2027-01-01 21:00"))
        db.conn.execute(
            "INSERT INTO tasks (title, due_at) VALUES (?, ?)",
            ("revisar ficha antiga", "2026-12-30 10:00"))
        db.conn.execute(
            "INSERT INTO tasks (title, due_at) VALUES (?, ?)",
            ("tarefa de amanhã", "2027-01-02 09:00"))
        db.conn.execute(
            "INSERT INTO tasks (title, due_at, done) VALUES (?, ?, 1)",
            ("já feita", "2027-01-01 07:00"))
        db.conn.execute(
            "INSERT INTO reminders (title, remind_at) VALUES (?, ?)",
            ("tomar água", "2027-01-01 21:30"))
    cartao = R.cartao_agenda(db, agora)
    texto = "\n".join(cartao.linhas)
    assert "estudar anatomia (hoje)" in texto
    assert "revisar ficha antiga (atrasada)" in texto
    assert "tarefa de amanhã" not in texto
    assert "já feita" not in texto
    assert "tomar água" in texto and "hoje às 21:30" in texto
    frases = R.frases_narradas(db, [cartao], agora)
    assert frases[0] == "Boa noite, Gustavo."
    assert "2 tarefas para hoje" in frases[1]
    assert "tomar água" in frases[1]


def test_clima_e_manchetes_so_com_fonte_configurada(tmp_path):
    db = banco(tmp_path)
    db.definir_config("weather_enabled", "1")
    db.definir_config("weather_latitude", "-3.1190")
    db.definir_config("weather_longitude", "-60.0217")
    db.definir_config("weather_label", "Manaus")
    falso_clima = lambda lat, lon: {
        "current": {"temperature_2m": 31.4, "weather_code": 2},
        "daily": {"temperature_2m_max": [34.2], "temperature_2m_min": [24.6]},
    }
    cartao = R.cartao_clima(db, falso_clima)
    assert cartao.ligado and "31°C agora em Manaus" in cartao.linhas[0]
    assert "parcialmente nublado" in cartao.narrar
    db.definir_config("news_feed_url", "https://exemplo.invalid/feed")
    cartao = R.cartao_manchetes(db, lambda url: ["Manchete um", "Manchete dois"])
    assert cartao.ligado and "Manchete um" in cartao.narrar
    # Fonte configurada mas fora do ar: erro honesto, sem inventar.
    def fora_do_ar(*_a):
        raise OSError("sem rede")
    assert "Não consegui" in R.cartao_clima(db, fora_do_ar).linhas[0]
    assert "Não consegui" in R.cartao_manchetes(db, fora_do_ar).linhas[0]


def test_pedido_de_parar_resumo():
    assert R.eh_pedido_de_parar("para o resumo")
    assert R.eh_pedido_de_parar("Sexta-Feira, para de falar")
    assert not R.eh_pedido_de_parar("resume meu dia")
