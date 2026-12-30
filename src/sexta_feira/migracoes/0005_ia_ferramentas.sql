-- Sexta-Feira — migração 0005 (IA chamando ferramentas no chat)
--
-- Frente "falar e ela executar": no chat, o modelo pode chamar as
-- ferramentas tipadas da Fase 5, sempre pela mesma política de
-- permissão (níveis 0–3) e com confirmação interativa quando a
-- política exigir. Esta migração só prepara a auditoria e os padrões:
--
-- - `action_log` ganha a origem da ação ('manual' = interface,
--   'ia' = chamada pelo modelo no chat) e o vínculo opcional com a
--   conversa/mensagem que originou a chamada, para a transparência
--   ser rastreável depois. Linhas antigas nascem 'manual' pelo
--   DEFAULT; apagar a conversa/mensagem só desfaz o vínculo
--   (ON DELETE SET NULL), nunca apaga o registro de auditoria.
-- - Padrões: ferramentas da IA LIGADAS e teto de 5 chamadas por
--   turno (o código limita o teto a 1–10). INSERT OR IGNORE: nunca
--   sobrescreve escolha já feita pelo usuário.

ALTER TABLE action_log
    ADD COLUMN origin TEXT NOT NULL DEFAULT 'manual';
ALTER TABLE action_log
    ADD COLUMN conversation_id INTEGER
    REFERENCES conversations(id) ON DELETE SET NULL;
ALTER TABLE action_log
    ADD COLUMN message_id INTEGER
    REFERENCES messages(id) ON DELETE SET NULL;

-- Auditoria por conversa (o que a IA fez neste papo).
CREATE INDEX IF NOT EXISTS idx_action_log_conversation
    ON action_log(conversation_id);

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('ai_tools_enabled',   '1'),
    ('ai_tools_max_steps', '5');
