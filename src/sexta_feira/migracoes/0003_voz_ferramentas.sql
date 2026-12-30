-- Sexta-Feira — migração 0003 (voz Fase 4 + ferramentas/KDE Fase 5)
--
-- Semeia o registro de ferramentas (mesmos nomes, descrições, níveis
-- e schemas das definições em src/tools.rs — um teste confere que as
-- duas listas não divergem) e os padrões de voz/ferramentas.
-- INSERT OR IGNORE: nunca sobrescreve escolha já feita pelo usuário.
--
-- Níveis: 0 consulta · 1 reversível (confiança configurável) ·
-- 2 sensível (confirmação sempre) · 3 crítico (nenhuma ferramenta
-- nesta etapa; política e interface já prontas).
--
-- Caminhos de binário/modelo de voz (voice_whisper_path,
-- voice_whisper_model, voice_piper_path, voice_piper_model) NÃO são
-- semeados: ausente = não configurado, e o diagnóstico de voz diz
-- exatamente o que falta instalar/configurar.

INSERT OR IGNORE INTO tool_registry (name, description, risk_level, params_schema, enabled) VALUES
    ('hora_atual',           'Informa a data e a hora atuais do sistema.', 0,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('estado_sistema',       'Resume carga, memória, bateria e disco do sistema.', 0,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('listar_tarefas',       'Lista as tarefas cadastradas (pendentes primeiro).', 0,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('listar_notas',         'Lista as notas cadastradas (mais recentes primeiro).', 0,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('estado_midia',         'Informa o que está tocando no reprodutor de mídia (MPRIS via playerctl).', 0,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('abrir_aplicativo',     'Abre um aplicativo da lista permitida (tools_allowed_apps), sem argumentos.', 1,
     '{"type":"object","properties":{"app":{"type":"string","description":"Nome do aplicativo permitido, sem caminho"}},"required":["app"],"additionalProperties":false}', 1),
    ('midia_pausar_retomar', 'Pausa ou retoma a reprodução de mídia atual.', 1,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('midia_proxima',        'Avança para a próxima faixa de mídia.', 1,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('midia_anterior',       'Volta para a faixa de mídia anterior.', 1,
     '{"type":"object","properties":{},"additionalProperties":false}', 1),
    ('definir_volume',       'Define o volume de saída de áudio (0 a 100).', 1,
     '{"type":"object","properties":{"volume":{"type":"integer","minimum":0,"maximum":100}},"required":["volume"],"additionalProperties":false}', 1),
    ('iniciar_temporizador', 'Inicia um temporizador com notificação ao final.', 1,
     '{"type":"object","properties":{"segundos":{"type":"integer","minimum":5,"maximum":86400},"rotulo":{"type":"string","maxLength":100}},"required":["segundos"],"additionalProperties":false}', 1),
    ('criar_tarefa',         'Cria uma tarefa na lista da Sexta-Feira.', 1,
     '{"type":"object","properties":{"titulo":{"type":"string","maxLength":200}},"required":["titulo"],"additionalProperties":false}', 1),
    ('criar_nota',           'Cria uma nota na Sexta-Feira.', 1,
     '{"type":"object","properties":{"texto":{"type":"string","maxLength":10000}},"required":["texto"],"additionalProperties":false}', 1),
    ('criar_arquivo_texto',  'Cria um arquivo de texto dentro de uma pasta permitida (tools_allowed_folders).', 2,
     '{"type":"object","properties":{"pasta":{"type":"string"},"nome":{"type":"string"},"conteudo":{"type":"string","maxLength":100000},"sobrescrever":{"type":"boolean"}},"required":["pasta","nome","conteudo"],"additionalProperties":false}', 1),
    ('enviar_notificacao',   'Envia uma notificação para a área de trabalho (notify-send).', 2,
     '{"type":"object","properties":{"titulo":{"type":"string","maxLength":100},"mensagem":{"type":"string","maxLength":500}},"required":["titulo","mensagem"],"additionalProperties":false}', 1);

-- Padrões de voz: TTS desligado até o Piper estar instalado e
-- configurado; VAD do push-to-talk no frontend; wake word desligada
-- (detecção local ainda não plugada — status declara isso).
-- Ferramentas: aplicativos KDE comuns pré-permitidos (só nome, sem
-- argumentos); nenhuma pasta permitida até o usuário configurar.
INSERT OR IGNORE INTO settings (key, value) VALUES
    ('voice_tts_enabled',       '0'),
    ('voice_tts_engine',        'piper'),
    ('voice_vad_threshold',     '0.02'),
    ('voice_vad_silence_ms',    '900'),
    ('voice_wake_word_enabled', '0'),
    ('tools_allowed_apps',      'kcalc,dolphin,konsole,firefox'),
    ('tools_allowed_folders',   '');

-- Auditoria por ferramenta e data (painel de ações).
CREATE INDEX IF NOT EXISTS idx_action_log_tool_created
    ON action_log(tool_name, created_at);
