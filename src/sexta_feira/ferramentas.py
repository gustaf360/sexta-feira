"""Registro de ferramentas com níveis de permissão 0–3.

0 consulta · 1 reversível · 2 sensível (confirmação sempre) ·
3 acesso total (desligado por padrão; confirmação sempre, por voz
reconhecida quando o modo apenas-a-mim está ligado).
Ferramenta desconhecida é negada. Toda execução — inclusive negada —
vai para o action_log, sem corpo sensível."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class Ferramenta:
    nome: str
    descricao: str
    nivel: int
    parametros: dict
    executar: object  # callable(db, args) -> str


def _schema(props: dict, obrigatorios: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props,
            "required": obrigatorios or [], "additionalProperties": False}


def validar_argumentos(ferramenta: Ferramenta, args: dict) -> str | None:
    """Validação rígida: extra, faltando ou tipo errado = recusa nomeada."""
    if not isinstance(args, dict):
        return "argumentos não são um objeto"
    props = ferramenta.parametros["properties"]
    extras = set(args) - set(props)
    if extras:
        return f"argumento desconhecido: {', '.join(sorted(extras))}"
    for nome in ferramenta.parametros.get("required", []):
        if nome not in args:
            return f"argumento obrigatório faltando: {nome}"
    tipos = {"string": str, "integer": int, "boolean": bool, "number": (int, float)}
    for nome, valor in args.items():
        esperado = props[nome].get("type")
        if esperado == "integer" and isinstance(valor, bool):
            return f"{nome} deveria ser inteiro"
        if esperado in tipos and not isinstance(valor, tipos[esperado]):
            return f"{nome} deveria ser {esperado}"
        if esperado == "string" and "maxLength" in props[nome] \
                and len(valor) > props[nome]["maxLength"]:
            return f"{nome} passou do limite de {props[nome]['maxLength']} caracteres"
        if esperado == "integer":
            if "minimum" in props[nome] and valor < props[nome]["minimum"]:
                return f"{nome} abaixo do mínimo {props[nome]['minimum']}"
            if "maximum" in props[nome] and valor > props[nome]["maximum"]:
                return f"{nome} acima do máximo {props[nome]['maximum']}"
    return None


# -- guardas do acesso total -------------------------------------------------
_ELEVACAO = ("sudo", "pkexec", "su ", "doas", "runas", "powershell -command start-process -verb runas")


def alvo_catastrofico(caminho: Path) -> bool:
    resolvido = caminho.expanduser()
    try:
        resolvido = resolvido.resolve()
    except OSError:
        pass
    if str(resolvido) in ("/", "\\") or resolvido.parent == resolvido:
        return True
    return resolvido in (Path.home(), Path.home().parent)


def comando_recusado(comando: str) -> str | None:
    baixo = comando.strip().lower()
    for termo in _ELEVACAO:
        if baixo.startswith(termo) or f" {termo}" in baixo or f";{termo}" in baixo:
            return ("Elevação de privilégio é recusada: ela nunca pede nem "
                    "guarda senha. Rode você mesmo no terminal, se precisar.")
    return None


# -- implementações ------------------------------------------------------------
def _hora(db, args):
    agora = datetime.now()
    return agora.strftime("Agora são %H:%M de %d/%m/%Y.")


def _estado_sistema(db, args):
    uso = shutil.disk_usage(Path.home())
    return (f"Sistema {sys.platform}, Python {sys.version.split()[0]}, "
            f"disco livre {uso.free // 2**30} GB de {uso.total // 2**30} GB.")


def _listar_tarefas(db, args):
    tarefas = db.tarefas()
    if not tarefas:
        return "Nenhuma tarefa cadastrada."
    return "\n".join(f"{'[x]' if t['done'] else '[ ]'} {t['title']}" for t in tarefas)


def _criar_tarefa(db, args):
    db.criar_tarefa(args["titulo"])
    return f"Tarefa criada: {args['titulo']}"


def _listar_notas(db, args):
    notas = db.notas()
    return "\n".join(n["body"][:200] for n in notas) or "Nenhuma nota cadastrada."


def _criar_nota(db, args):
    db.criar_nota(args["texto"])
    return "Nota guardada."


def _temporizador(db, args):
    return (f"Temporizador de {args['segundos']} segundos anotado"
            + (f" ({args['rotulo']})" if args.get("rotulo") else "")
            + ". Ele não sobrevive ao fechamento do aplicativo.")


def abrir_caminho(caminho: str) -> None:
    """Abre arquivo/pasta/URL no aplicativo padrão (Windows primeiro)."""
    if os.name == "nt":
        os.startfile(caminho)  # noqa: S606 - ação pedida e confirmada
    elif sys.platform == "darwin":
        subprocess.Popen(["open", caminho])
    else:
        subprocess.Popen(["xdg-open", caminho])


def _abrir_aplicativo(db, args):
    permitidos = [a.strip().lower() for a in
                  db.config("tools_allowed_apps", "notepad,calc,explorer").split(",")]
    app = args["app"].strip()
    if app.lower() not in permitidos and Path(app).name.lower() not in permitidos:
        return (f"Aplicativo fora da lista permitida: {app}. "
                f"Permitidos: {', '.join(permitidos)}.")
    exe = shutil.which(app) or app
    subprocess.Popen([exe], shell=False)
    return f"Abri {app}."


def _notificacao(db, args):
    return f"Notificação: {args['titulo']} — {args['mensagem']}"


# nível 3 — acesso total
def _executar_comando(db, args):
    recusa = comando_recusado(args["comando"])
    if recusa:
        return recusa
    timeout = args.get("timeout_segundos", 60)
    cwd = args.get("diretorio_trabalho") or str(Path.home())
    if os.name == "nt":
        cmd = ["powershell", "-NoProfile", "-Command", args["comando"]]
    else:
        cmd = ["sh", "-c", args["comando"]]
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                              timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return f"Comando passou de {timeout}s e foi interrompido."
    saida = (proc.stdout + proc.stderr).strip()
    return (saida[:8000] or f"Comando terminou sem saída (código {proc.returncode}).")


def _listar_arquivos(db, args):
    pasta = Path(args["caminho"]).expanduser()
    if not pasta.is_dir():
        return f"Não é uma pasta: {pasta}"
    itens = sorted(pasta.iterdir())[: args.get("limite", 200)]
    return "\n".join(f"{'📁' if i.is_dir() else '📄'} {i.name}" for i in itens) \
        or "Pasta vazia."


def _ler_arquivo(db, args):
    arquivo = Path(args["caminho"]).expanduser()
    if not arquivo.is_file():
        return f"Arquivo não encontrado: {arquivo}"
    if arquivo.stat().st_size > 1_000_000:
        return "Arquivo maior que 1 MB: leitura recusada."
    dados = arquivo.read_bytes()
    if b"\x00" in dados[:4096]:
        return "Arquivo binário: leitura recusada."
    return dados.decode("utf-8", "replace")[:8000]


def _escrever_arquivo(db, args):
    arquivo = Path(args["caminho"]).expanduser()
    if alvo_catastrofico(arquivo):
        return "Alvo catastrófico recusado."
    if arquivo.exists() and not args.get("sobrescrever"):
        return "Arquivo já existe e sobrescrever não foi autorizado."
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(args["conteudo"], encoding="utf-8")
    return f"Escrevi {arquivo}."


def _mover(db, args, copiar=False):
    origem, destino = Path(args["origem"]).expanduser(), Path(args["destino"]).expanduser()
    if alvo_catastrofico(origem) or alvo_catastrofico(destino):
        return "Alvo catastrófico recusado."
    if destino.exists() and not args.get("sobrescrever"):
        return "Destino já existe e sobrescrever não foi autorizado."
    (shutil.copy2 if copiar else shutil.move)(origem, destino)
    return f"{'Copiei' if copiar else 'Movi'} {origem} → {destino}."


def _excluir(db, args):
    arquivo = Path(args["caminho"]).expanduser()
    if alvo_catastrofico(arquivo):
        return "Alvo catastrófico recusado."
    if not arquivo.exists():
        return f"Não existe: {arquivo}"
    if os.name == "nt":
        # Lixeira do Windows via shell COM — sem apagar de vez em silêncio.
        script = (
            "$shell = New-Object -ComObject Shell.Application; "
            f"$item = $shell.Namespace(0).ParseName('{arquivo}'); "
            "if ($item) { $item.InvokeVerb('delete') } else { exit 1 }")
        proc = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                              capture_output=True, text=True, timeout=30)
        if proc.returncode != 0:
            return "Não consegui mandar para a lixeira; nada foi apagado."
        return f"Mandei para a lixeira: {arquivo}"
    for cmd in (["gio", "trash", str(arquivo)], ["trash-put", str(arquivo)]):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, check=True, timeout=30)
            return f"Mandei para a lixeira: {arquivo}"
    return "Sem lixeira disponível; nada foi apagado."


def _abrir_qualquer(db, args):
    abrir_caminho(args["alvo"])
    return f"Abri {args['alvo']}."


def _listar_processos(db, args):
    if os.name == "nt":
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process | Sort-Object CPU -Descending | Select-Object -First 30 "
             "Id,ProcessName,CPU | Format-Table -HideTableHeaders | Out-String"],
            capture_output=True, text=True, timeout=30)
    else:
        proc = subprocess.run(["ps", "-u", os.environ.get("USER", ""), "-o", "pid,comm"],
                              capture_output=True, text=True, timeout=30)
    return proc.stdout.strip()[:4000] or "Nenhum processo listado."


def _encerrar_processo(db, args):
    pid = int(args["pid"])
    if pid <= 1 or pid == os.getpid():
        return "Recusado: não encerro o sistema nem a mim mesma."
    if os.name == "nt":
        proc = subprocess.run(["taskkill", "/PID", str(pid)], capture_output=True,
                              text=True, timeout=30)
    else:
        import signal
        os.kill(pid, signal.SIGTERM)
        proc = None
    return f"Encerrei o processo {pid}." if proc is None or proc.returncode == 0 \
        else f"Não consegui encerrar {pid}: {proc.stderr.strip()[:200]}"


def _info_completa(db, args):
    return (f"{_estado_sistema(db, args)} Usuário: {Path.home().name}, "
            f"pasta pessoal: {Path.home()}, acesso total: "
            f"{'ligado' if db.config_bool('acesso_total') else 'desligado'}.")


def registro() -> dict[str, Ferramenta]:
    ferramentas = [
        Ferramenta("hora_atual", "Informa a data e a hora atuais.", 0, _schema({}), _hora),
        Ferramenta("estado_sistema", "Resume sistema e disco.", 0, _schema({}), _estado_sistema),
        Ferramenta("listar_tarefas", "Lista as tarefas cadastradas.", 0, _schema({}), _listar_tarefas),
        Ferramenta("listar_notas", "Lista as notas cadastradas.", 0, _schema({}), _listar_notas),
        Ferramenta("criar_tarefa", "Cria uma tarefa.", 1,
                   _schema({"titulo": {"type": "string", "maxLength": 200}}, ["titulo"]),
                   _criar_tarefa),
        Ferramenta("criar_nota", "Cria uma nota.", 1,
                   _schema({"texto": {"type": "string", "maxLength": 10000}}, ["texto"]),
                   _criar_nota),
        Ferramenta("iniciar_temporizador", "Inicia um temporizador.", 1,
                   _schema({"segundos": {"type": "integer", "minimum": 5, "maximum": 86400},
                            "rotulo": {"type": "string", "maxLength": 100}}, ["segundos"]),
                   _temporizador),
        Ferramenta("abrir_aplicativo", "Abre aplicativo da lista permitida.", 1,
                   _schema({"app": {"type": "string", "maxLength": 100}}, ["app"]),
                   _abrir_aplicativo),
        Ferramenta("enviar_notificacao", "Mostra uma notificação.", 2,
                   _schema({"titulo": {"type": "string", "maxLength": 100},
                            "mensagem": {"type": "string", "maxLength": 500}},
                           ["titulo", "mensagem"]), _notificacao),
        # nível 3 — só oferecidas com acesso total ligado
        Ferramenta("executar_comando", "Executa comando no shell do usuário, sem senha.", 3,
                   _schema({"comando": {"type": "string", "maxLength": 2000},
                            "diretorio_trabalho": {"type": "string", "maxLength": 4096},
                            "timeout_segundos": {"type": "integer", "minimum": 1, "maximum": 300}},
                           ["comando"]), _executar_comando),
        Ferramenta("listar_arquivos", "Lista uma pasta qualquer.", 3,
                   _schema({"caminho": {"type": "string", "maxLength": 4096},
                            "limite": {"type": "integer", "minimum": 1, "maximum": 1000}},
                           ["caminho"]), _listar_arquivos),
        Ferramenta("ler_arquivo", "Lê arquivo de texto (binário recusado).", 3,
                   _schema({"caminho": {"type": "string", "maxLength": 4096}}, ["caminho"]),
                   _ler_arquivo),
        Ferramenta("escrever_arquivo", "Escreve arquivo de texto.", 3,
                   _schema({"caminho": {"type": "string", "maxLength": 4096},
                            "conteudo": {"type": "string", "maxLength": 100000},
                            "sobrescrever": {"type": "boolean"}}, ["caminho", "conteudo"]),
                   _escrever_arquivo),
        Ferramenta("mover_arquivo", "Move arquivo ou pasta.", 3,
                   _schema({"origem": {"type": "string", "maxLength": 4096},
                            "destino": {"type": "string", "maxLength": 4096},
                            "sobrescrever": {"type": "boolean"}}, ["origem", "destino"]),
                   lambda db, a: _mover(db, a)),
        Ferramenta("copiar_arquivo", "Copia arquivo.", 3,
                   _schema({"origem": {"type": "string", "maxLength": 4096},
                            "destino": {"type": "string", "maxLength": 4096},
                            "sobrescrever": {"type": "boolean"}}, ["origem", "destino"]),
                   lambda db, a: _mover(db, a, copiar=True)),
        Ferramenta("excluir_arquivo", "Manda para a lixeira (nunca apaga de vez).", 3,
                   _schema({"caminho": {"type": "string", "maxLength": 4096}}, ["caminho"]),
                   _excluir),
        Ferramenta("abrir_qualquer", "Abre arquivo, pasta ou URL.", 3,
                   _schema({"alvo": {"type": "string", "maxLength": 4096}}, ["alvo"]),
                   _abrir_qualquer),
        Ferramenta("listar_processos", "Lista processos do usuário.", 3,
                   _schema({}), _listar_processos),
        Ferramenta("encerrar_processo", "Encerra um processo do usuário pelo PID.", 3,
                   _schema({"pid": {"type": "integer", "minimum": 2}}, ["pid"]),
                   _encerrar_processo),
        Ferramenta("informacoes_sistema_completas", "Informações completas do sistema.", 3,
                   _schema({}), _info_completa),
    ]
    return {f.nome: f for f in ferramentas}


def definicoes_para_ia(db) -> list[dict]:
    acesso_total = db.config_bool("acesso_total")
    return [
        {"name": f.nome, "description": f.descricao, "parameters": f.parametros}
        for f in registro().values() if f.nivel < 3 or acesso_total
    ]


def anuncio(ferramenta: Ferramenta, args: dict) -> str:
    """Texto exato do que ela pretende fazer — o freio principal."""
    resumo = ", ".join(f"{k}={str(v)[:120]}" for k, v in args.items())
    return f"Vou executar {ferramenta.nome} (nível {ferramenta.nivel}): {resumo}"
