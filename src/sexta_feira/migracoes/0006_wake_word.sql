-- Sexta-Feira — migração 0006 (chamada pelo nome / wake word)
--
-- Escuta contínua opt-in por transcrição local: o frontend segmenta a
-- fala com VAD, o whisper.cpp transcreve cada segmento só para checar
-- a frase de ativação e o resto é descartado sem persistir. Esta
-- migração só semeia os padrões das novas configurações;
-- voice_wake_word_enabled (0003) continua sendo o interruptor e nasce
-- desligado. INSERT OR IGNORE: nunca sobrescreve escolha do usuário.
--
-- - voice_wake_phrase: frase que acorda (comparação normalizada).
-- - voice_wake_sensitivity: estrita | normal | tolerante.
-- - voice_wake_ack_enabled: aceno sonoro curto ao acordar.
-- - voice_wake_command_timeout_ms: janela para falar o comando após
--   chamar só pelo nome (o código limita a 3000–30000).

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('voice_wake_phrase',             'sexta-feira'),
    ('voice_wake_sensitivity',        'normal'),
    ('voice_wake_ack_enabled',        '1'),
    ('voice_wake_command_timeout_ms', '8000');
