-- Sexta-Feira — migração 0011 (saudação, resumo do dia e cartões, v0.16.0)
--
-- Conceitos aproveitados da auditoria do Kobi (01/01/2027), no desenho
-- dela: custo zero e nenhuma fonte inventada.
-- - `daily_summary_enabled` nasce '1': o resumo ao abrir/acordar usa só
--   dados locais (tarefas e lembretes) enquanto nenhuma fonte externa
--   estiver configurada pelo usuário.
-- - `news_feed_url` nasce vazio: manchetes só com feed RSS/Atom que o
--   usuário configurar. Clima continua nascendo desligado (0004), com
--   coordenadas digitadas por ele — sem geolocalização silenciosa.
-- INSERT OR IGNORE nunca sobrescreve escolha já feita.

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('daily_summary_enabled', '1'),
    ('news_feed_url',         '');
