"""SQLite local: migrações reaproveitadas da versão Rust (0001–0010),
WAL, chaves estrangeiras e backup antes de migrar banco existente."""
from __future__ import annotations

import shutil
import sqlite3
from importlib import resources
from pathlib import Path


class Banco:
    def __init__(self, caminho: Path):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        existia = self.caminho.exists() and self.caminho.stat().st_size > 0
        self.conn = sqlite3.connect(self.caminho, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._migrar(backup_se_existia=existia)

    def _migrar(self, backup_se_existia: bool) -> None:
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INTEGER PRIMARY KEY, name TEXT NOT NULL, "
            "applied_at TEXT NOT NULL DEFAULT (datetime('now')))"
        )
        aplicadas = {r[0] for r in self.conn.execute("SELECT version FROM schema_migrations")}
        arquivos = sorted(
            p for p in resources.files("sexta_feira.migracoes").iterdir()
            if p.name.endswith(".sql")
        )
        pendentes = [p for p in arquivos if int(p.name[:4]) not in aplicadas]
        if pendentes and backup_se_existia:
            destino = self.caminho.with_suffix(".db.bak-antes-de-migrar")
            shutil.copy2(self.caminho, destino)
        for arquivo in pendentes:
            versao = int(arquivo.name[:4])
            sql = arquivo.read_text(encoding="utf-8")
            with self.conn:  # transação: ou aplica inteira, ou nada
                self.conn.executescript(sql)
                self.conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations (version, name) VALUES (?, ?)",
                    (versao, arquivo.name),
                )

    # -- configurações (sem segredos, por desenho) -------------------------
    def config(self, chave: str, padrao: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (chave,)).fetchone()
        return row[0] if row else padrao

    def config_bool(self, chave: str, padrao: bool = False) -> bool:
        return self.config(chave, "1" if padrao else "0") == "1"

    def definir_config(self, chave: str, valor: str) -> None:
        if any(t in chave.lower() for t in ("key", "token", "secret", "senha", "password")):
            raise ValueError("Segredo não entra no banco: use variável de ambiente.")
        with self.conn:
            self.conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now')",
                (chave, valor),
            )

    # -- conversa -----------------------------------------------------------
    def conversa_atual(self) -> int:
        row = self.conn.execute(
            "SELECT id FROM conversations ORDER BY updated_at DESC, id DESC LIMIT 1"
        ).fetchone()
        if row:
            return int(row[0])
        with self.conn:
            cur = self.conn.execute("INSERT INTO conversations (title) VALUES ('Conversa')")
        return int(cur.lastrowid)

    def gravar_mensagem(self, conversa: int, papel: str, conteudo: str,
                        provedor: str | None = None, modelo: str | None = None) -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO messages (conversation_id, role, content, provider, model) "
                "VALUES (?, ?, ?, ?, ?)",
                (conversa, papel, conteudo, provedor, modelo),
            )
            self.conn.execute(
                "UPDATE conversations SET updated_at=datetime('now') WHERE id=?", (conversa,))
        return int(cur.lastrowid)

    def historico(self, conversa: int, limite: int = 30) -> list[dict]:
        rows = self.conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? "
            "AND role IN ('user','assistant') ORDER BY id DESC LIMIT ?",
            (conversa, limite),
        ).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]

    # -- memória transparente ------------------------------------------------
    def memorias(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT id, content, origin, confidence FROM memories ORDER BY updated_at DESC")]

    def lembrar(self, conteudo: str, origem: str = "manual") -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO memories (content, origin) VALUES (?, ?)", (conteudo, origem))
        return int(cur.lastrowid)

    def esquecer(self, memoria_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM memories WHERE id=?", (memoria_id,))

    # -- tarefas e notas ------------------------------------------------------
    def tarefas(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT id, title, done FROM tasks ORDER BY done, id DESC LIMIT 100")]

    def criar_tarefa(self, titulo: str) -> int:
        with self.conn:
            cur = self.conn.execute("INSERT INTO tasks (title) VALUES (?)", (titulo,))
        return int(cur.lastrowid)

    def concluir_tarefa(self, tarefa_id: int, feito: bool = True) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE tasks SET done=?, completed_at=CASE WHEN ? THEN datetime('now') END "
                "WHERE id=?", (1 if feito else 0, 1 if feito else 0, tarefa_id))

    def tarefas_do_dia(self, agora) -> list[dict]:
        """Tarefas abertas vencendo hoje ou atrasadas (resumo do dia).
        Sem data de vencimento não entra: o resumo não inventa prazo."""
        hoje = agora.date().isoformat()
        rows = self.conn.execute(
            "SELECT id, title, due_at FROM tasks WHERE done=0 "
            "AND due_at IS NOT NULL AND date(due_at) <= date(?) "
            "ORDER BY date(due_at), id LIMIT 20", (hoje,)).fetchall()
        return [{**dict(r), "atrasada": str(r["due_at"])[:10] < hoje}
                for r in rows]

    def proximos_lembretes(self, agora, limite: int = 5) -> list[dict]:
        """Lembretes de agora em diante, em ordem (resumo do dia)."""
        rows = self.conn.execute(
            "SELECT id, title, remind_at FROM reminders "
            "WHERE datetime(remind_at) >= datetime(?) "
            "ORDER BY datetime(remind_at), id LIMIT ?",
            (agora.isoformat(sep=" ", timespec="seconds"), limite)).fetchall()
        return [dict(r) for r in rows]

    def notas(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT id, title, body FROM notes ORDER BY updated_at DESC LIMIT 100")]

    def criar_nota(self, texto: str) -> int:
        with self.conn:
            cur = self.conn.execute("INSERT INTO notes (body) VALUES (?)", (texto,))
        return int(cur.lastrowid)

    # -- auditoria -------------------------------------------------------------
    def registrar_acao(self, ferramenta: str, nivel: int, resumo: str, sucesso: bool) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO action_log (tool_name, risk_level, summary, success) "
                "VALUES (?, ?, ?, ?)",
                (ferramenta, nivel, resumo[:500], 1 if sucesso else 0),
            )
