-- Sexta-Feira — migração 0001 (inicial)
-- Modelo de dados da fundação (Fase 1), conforme ARQUITETURA-E-PLANO.md §4.
-- Regras: segredos NUNCA entram aqui (chave vive no Secret Service/KWallet,
-- aqui só a referência); histórico separado da memória de longo prazo.
-- Esta migração é aplicada pelo núcleo Rust dentro de uma transação e
-- registrada em schema_migrations. Não editar depois de publicada:
-- mudanças futuras entram como 0002, 0003, ...

CREATE TABLE IF NOT EXISTS schema_migrations (
    version    INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Histórico de conversa (separado da memória)
CREATE TABLE conversations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system', 'tool')),
    content         TEXT NOT NULL,
    provider        TEXT,
    model           TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_messages_conversation ON messages(conversation_id, id);

-- Memória de longo prazo, independente do provedor, editável/excluível
CREATE TABLE memories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    content    TEXT NOT NULL,
    origin     TEXT NOT NULL DEFAULT 'manual',
    confidence REAL NOT NULL DEFAULT 1.0 CHECK (confidence >= 0.0 AND confidence <= 1.0),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Configurações do aplicativo e preferências do usuário (sem segredos)
CREATE TABLE settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE preferences (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Produtividade
CREATE TABLE tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    done         INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    priority     INTEGER NOT NULL DEFAULT 0,
    due_at       TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now')),
    completed_at TEXT
);
CREATE INDEX idx_tasks_done ON tasks(done, id);

CREATE TABLE reminders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    remind_at  TEXT NOT NULL,
    recurrence TEXT,
    task_id    INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT,
    body       TEXT NOT NULL,
    category   TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE timers (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    label            TEXT,
    duration_seconds INTEGER NOT NULL CHECK (duration_seconds > 0),
    started_at       TEXT,
    ends_at          TEXT,
    state            TEXT NOT NULL DEFAULT 'idle'
                     CHECK (state IN ('idle', 'running', 'paused', 'done', 'cancelled')),
    created_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Provedores e modelos de IA (sem chaves: só referência ao cofre do sistema)
CREATE TABLE providers (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    slug           TEXT NOT NULL UNIQUE,
    display_name   TEXT NOT NULL,
    kind           TEXT NOT NULL CHECK (kind IN ('local', 'cloud', 'openai_compatible')),
    base_url       TEXT,
    secret_ref     TEXT,
    enabled        INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE models (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id    INTEGER NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
    slug           TEXT NOT NULL,
    display_name   TEXT,
    capabilities   TEXT,
    context_window INTEGER,
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (provider_id, slug)
);

CREATE TABLE usage_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_slug TEXT,
    model_slug    TEXT,
    purpose       TEXT,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    latency_ms    INTEGER,
    success       INTEGER NOT NULL DEFAULT 1 CHECK (success IN (0, 1)),
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Ferramentas, permissões (níveis 0–3) e auditoria de execuções
CREATE TABLE tool_registry (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL UNIQUE,
    description  TEXT NOT NULL,
    risk_level   INTEGER NOT NULL CHECK (risk_level BETWEEN 0 AND 3),
    params_schema TEXT,
    enabled      INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE permissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_name   TEXT NOT NULL,
    granted     INTEGER NOT NULL DEFAULT 0 CHECK (granted IN (0, 1)),
    scope       TEXT,
    granted_at  TEXT,
    revoked_at  TEXT,
    updated_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (tool_name, scope)
);

CREATE TABLE action_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_name   TEXT NOT NULL,
    risk_level  INTEGER NOT NULL CHECK (risk_level BETWEEN 0 AND 3),
    summary     TEXT NOT NULL,
    success     INTEGER NOT NULL DEFAULT 1 CHECK (success IN (0, 1)),
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_action_log_created ON action_log(created_at);

-- Registro do importador (idempotência: reexecutar não duplica)
CREATE TABLE import_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    origin        TEXT NOT NULL,
    source_table  TEXT NOT NULL,
    source_id     INTEGER NOT NULL,
    dest_table    TEXT NOT NULL,
    dest_id       INTEGER NOT NULL,
    imported_at   TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (origin, source_table, source_id)
);
