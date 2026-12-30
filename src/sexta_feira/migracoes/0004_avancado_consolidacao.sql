-- Sexta-Feira — migração 0004 (Fase 6 avançado + Fase 7 consolidação)
--
-- Memória transparente: a memória ganha vínculo opcional com a
-- mensagem de origem ("lembrar disso" a partir do chat). Origem e
-- confiança já existiam desde a 0001 e passam a ser exibidas/editáveis.
-- NENHUMA extração automática de memória é semeada ou ligada aqui:
-- memória só nasce de ação explícita do usuário (decisão de privacidade).
--
-- Pareamento de celular: só o HASH do código de uso único é guardado,
-- com expiração em segundos Unix. Nenhum serviço de rede é exposto
-- nesta etapa; a tabela existe para o desenho seguro de docs/CELULAR.md
-- e para a UI mostrar o estado sem fingir pareamento ativo.

ALTER TABLE memories
    ADD COLUMN source_message_id INTEGER
    REFERENCES messages(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_memories_updated
    ON memories(updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_memories_origin
    ON memories(origin);

CREATE TABLE pairing_codes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code_hash   TEXT NOT NULL UNIQUE,
    purpose     TEXT NOT NULL DEFAULT 'celular',
    scope       TEXT NOT NULL DEFAULT 'consulta',
    created_at  INTEGER NOT NULL,
    expires_at  INTEGER NOT NULL,
    used_at     INTEGER,
    revoked_at  INTEGER,
    CHECK (expires_at > created_at)
);
CREATE INDEX idx_pairing_codes_expires ON pairing_codes(expires_at);

-- Dispositivos pareados (futuro): token também só como hash, revogável.
-- Nenhuma linha é criada nesta etapa; a tabela só fixa o desenho.
CREATE TABLE paired_devices (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    token_hash   TEXT NOT NULL UNIQUE,
    scope        TEXT NOT NULL DEFAULT 'consulta',
    created_at   INTEGER NOT NULL,
    last_seen_at INTEGER,
    revoked_at   INTEGER
);

-- Padrões das Fases 6/7. INSERT OR IGNORE: nunca sobrescreve o usuário.
-- Clima nasce DESLIGADO e sem coordenadas: localização é digitada
-- manualmente pelo usuário, nunca geolocalização silenciosa.
INSERT OR IGNORE INTO settings (key, value) VALUES
    ('memories_injection_enabled', '1'),
    ('accent_color',               'ciano'),
    ('assistant_display_name',     'Sexta-Feira'),
    ('discreet_mode',              '0'),
    ('weather_enabled',            '0'),
    ('weather_latitude',           ''),
    ('weather_longitude',          ''),
    ('weather_label',              ''),
    ('backup_folder',              '');
