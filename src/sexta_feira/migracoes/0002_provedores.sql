-- Sexta-Feira — migração 0002 (provedores de IA e padrões da Fase 3)
--
-- Semeia os provedores conhecidos e as configurações padrão.
-- INSERT OR IGNORE: reexecutar (ou já existir linha do usuário com o
-- mesmo slug/chave) nunca sobrescreve o que já está no banco.
--
-- Segredos: secret_ref guarda só a REFERÊNCIA ("env:NOME"), nunca a
-- chave. Nesta etapa a referência é resolvida de variável de ambiente
-- pelo núcleo Rust (transitório); a etapa seguinte é o Secret
-- Service/KWallet do sistema. Ollama local não usa chave (NULL).
-- O provedor "openai_compatible" nasce sem base_url: o endereço do
-- servidor compatível (LM Studio, vLLM, outro) é definido depois.

INSERT OR IGNORE INTO providers (slug, display_name, kind, base_url, secret_ref, enabled) VALUES
    ('ollama',            'Ollama (local)',       'local',             'http://127.0.0.1:11434',              NULL,                             1),
    ('openai',            'OpenAI',               'cloud',             'https://api.openai.com/v1',           'env:OPENAI_API_KEY',             1),
    ('anthropic',         'Anthropic (Claude)',   'cloud',             'https://api.anthropic.com',           'env:ANTHROPIC_API_KEY',          1),
    ('gemini',            'Google Gemini',        'cloud',             'https://generativelanguage.googleapis.com', 'env:GEMINI_API_KEY',       1),
    ('openai_compatible', 'Compatível com OpenAI','openai_compatible', NULL,                                  'env:OPENAI_COMPATIBLE_API_KEY',  1);

-- Padrões da interface e do roteador (Fases 2 e 3).
-- default_model NÃO é semeado: modelo válido depende do que estiver
-- instalado/contratado; a interface pede para testar o provedor e
-- escolher. router_mode manual = nada troca de provedor sem o usuário.
INSERT OR IGNORE INTO settings (key, value) VALUES
    ('graphics_profile', 'equilibrado'),
    ('ui_mode',          'completo'),
    ('router_mode',      'manual'),
    ('default_provider', 'ollama');

-- Índices para as consultas novas do chat (lista de conversas por
-- atividade recente, modelos por provedor, uso por data).
CREATE INDEX IF NOT EXISTS idx_conversations_updated ON conversations(updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_models_provider ON models(provider_id);
CREATE INDEX IF NOT EXISTS idx_usage_log_created ON usage_log(created_at);
