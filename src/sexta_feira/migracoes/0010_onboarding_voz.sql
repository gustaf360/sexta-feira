-- Sexta-Feira — migração 0010 (onboarding por voz, v0.14.0)
--
-- - `onboarding_completed` nasce '0': na primeira abertura (ou com
--   configuração essencial faltando) ela conduz a primeira conversa
--   por voz na tela da alma e só marca '1' ao concluir. Pular não
--   marca: pergunta de novo na próxima abertura, uma vez por sessão.
-- - `user_display_name`: como ela deve chamar o usuário (resposta da
--   primeira pergunta). Vazio = ainda não perguntado/respondido.
-- INSERT OR IGNORE nunca sobrescreve escolha já feita.

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('onboarding_completed', '0'),
    ('user_display_name',    '');
