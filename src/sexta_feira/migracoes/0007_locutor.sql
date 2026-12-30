-- Sexta-Feira — migração 0007 (responder apenas a Gustavo)
--
-- Verificação de locutor: a wake word reconhece a FRASE; esta camada
-- reconhece a VOZ. O motor desta etapa é um extrator MFCC local
-- embutido no frontend (experimental, plugável para ECAPA/WeSpeaker
-- via ONNX depois). O backend recebe e guarda SOMENTE embeddings
-- numéricos (o centroide das amostras de cadastro) — nenhuma coluna
-- de áudio, nenhuma transcrição de terceiros.
--
-- Limites honestos: sem prova de vida (uma gravação da voz pode
-- enganar), voz muda com gripe/cansaço/microfone. Não é autenticação.
--
-- - speaker_enrollment: linha única (id = 1) com o centroide
--   normalizado em JSON. Recadastrar substitui a linha.
-- - speaker_rejections: só o tipo do evento recusado e a data —
--   sem áudio, sem transcrição, sem score de terceiros.
-- - O backup exportado NÃO leva estas tabelas (backup.rs apaga as
--   linhas da cópia): ao restaurar, a voz precisa ser recadastrada.
--
-- Padrões nascem desligados/seguros. INSERT OR IGNORE: nunca
-- sobrescreve escolha já feita pelo usuário.
-- - voice_speaker_only_enabled: interruptor do modo (só liga com
--   cadastro válido; a trava fica em speaker.rs/lib.rs).
-- - voice_speaker_threshold: limiar de similaridade (o código
--   limita a leitura a 0.50–0.95; zona cinzenta = limiar − 0.07).
-- - voice_speaker_model_path: '' = motor MFCC embutido; caminho
--   .onnx futuro é só diagnóstico até a inferência ser plugada.
-- - voice_speaker_apply_push_to_talk: aplicar também ao
--   push-to-talk (padrão: só chamada pelo nome/comando).

CREATE TABLE speaker_enrollment (
    id            INTEGER PRIMARY KEY CHECK (id = 1),
    centroid_json TEXT NOT NULL,
    embedding_dim INTEGER NOT NULL CHECK (embedding_dim BETWEEN 8 AND 512),
    sample_count  INTEGER NOT NULL CHECK (sample_count BETWEEN 3 AND 10),
    model_version TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE speaker_rejections (
    id         INTEGER PRIMARY KEY,
    kind       TEXT NOT NULL CHECK (kind IN ('wake', 'command', 'push')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_speaker_rejections_created
    ON speaker_rejections(created_at);

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('voice_speaker_only_enabled',       '0'),
    ('voice_speaker_threshold',          '0.78'),
    ('voice_speaker_model_path',         ''),
    ('voice_speaker_apply_push_to_talk', '0');
