-- Sexta-Feira — migração 0009 (acesso total + autorização por voz)
--
-- - Ferramentas de nível 3 (acesso total): shell do usuário, arquivos
--   em qualquer caminho, lixeira, abrir qualquer alvo, processos do
--   usuário e informações completas do sistema. As linhas nascem
--   habilitadas no registro, mas a POLÍTICA só as oferece/executa com
--   `acesso_total` ligado — e, ligado, nível 3 confirma SEMPRE
--   (confiança não basta e não pode ser concedida).
-- - `acesso_total` nasce DESLIGADO ('0'), inclusive em instalação
--   existente: ligar é escolha explícita do usuário nas
--   configurações. INSERT OR IGNORE nunca sobrescreve escolha feita.
-- - Autorização por voz da confirmação: palavra padrão 'autorizo'
--   (sanitizada no backend; inválida cai no padrão) e janela padrão
--   de 15000 ms (o código limita a leitura a 5000–30000). A voz só
--   autoriza com 'responder apenas a Gustavo' ligado e cadastro de
--   voz válido; sem isso, a confirmação é só na tela.
-- - `action_log.authorization_method`: como a ação foi autorizada ou
--   cancelada — 'voz_reconhecida' | 'tela' (aprovado),
--   'cancelado_voz' | 'cancelado_tela' | 'timeout' (não executada).
--   NULL = sem confirmação envolvida (nível 0, nível 1 confiável,
--   recusa de validação/política) ou linha anterior a esta migração.
--   O CHECK fecha o domínio: método fora da lista não entra no log.

ALTER TABLE action_log
    ADD COLUMN authorization_method TEXT
    CHECK (authorization_method IS NULL OR authorization_method IN
        ('voz_reconhecida', 'tela', 'cancelado_voz', 'cancelado_tela', 'timeout'));

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('acesso_total',                    '0'),
    ('voice_authorization_word',        'autorizo'),
    ('voice_authorization_timeout_ms',  '15000');

-- Mesmo nome/descrição/nível/schema das definições em src/tools.rs
-- (um teste confere que código e registro não divergem).
INSERT OR IGNORE INTO tool_registry (name, description, risk_level, params_schema, enabled) VALUES
    ('executar_comando', 'Acesso total (nível 3, confirmação sempre): executa um comando no shell do usuário (sh -c), sem pedir nem guardar senha.', 3,
     '{"type":"object","properties":{"comando":{"type":"string","minLength":1,"maxLength":2000},"diretorio_trabalho":{"type":"string","maxLength":4096},"timeout_segundos":{"type":"integer","minimum":1,"maximum":300}},"required":["comando"],"additionalProperties":false}', 1),
    ('listar_arquivos', 'Acesso total (nível 3, confirmação sempre): lista os arquivos de uma pasta qualquer do computador.', 3,
     '{"type":"object","properties":{"caminho":{"type":"string","minLength":1,"maxLength":4096},"limite":{"type":"integer","minimum":1,"maximum":1000}},"required":["caminho"],"additionalProperties":false}', 1),
    ('ler_arquivo', 'Acesso total (nível 3, confirmação sempre): lê um arquivo de texto qualquer (binário é recusado).', 3,
     '{"type":"object","properties":{"caminho":{"type":"string","minLength":1,"maxLength":4096},"limite_bytes":{"type":"integer","minimum":1,"maximum":1048576}},"required":["caminho"],"additionalProperties":false}', 1),
    ('escrever_arquivo', 'Acesso total (nível 3, confirmação sempre): escreve um arquivo de texto em qualquer caminho, sem sobrescrever silenciosamente.', 3,
     '{"type":"object","properties":{"caminho":{"type":"string","minLength":1,"maxLength":4096},"conteudo":{"type":"string","maxLength":100000},"sobrescrever":{"type":"boolean"}},"required":["caminho","conteudo"],"additionalProperties":false}', 1),
    ('mover_arquivo', 'Acesso total (nível 3, confirmação sempre): move arquivo ou pasta para outro caminho, sem sobrescrever silenciosamente.', 3,
     '{"type":"object","properties":{"origem":{"type":"string","minLength":1,"maxLength":4096},"destino":{"type":"string","minLength":1,"maxLength":4096},"sobrescrever":{"type":"boolean"}},"required":["origem","destino"],"additionalProperties":false}', 1),
    ('copiar_arquivo', 'Acesso total (nível 3, confirmação sempre): copia arquivo ou pasta para outro caminho, sem sobrescrever silenciosamente.', 3,
     '{"type":"object","properties":{"origem":{"type":"string","minLength":1,"maxLength":4096},"destino":{"type":"string","minLength":1,"maxLength":4096},"sobrescrever":{"type":"boolean"}},"required":["origem","destino"],"additionalProperties":false}', 1),
    ('excluir_arquivo', 'Acesso total (nível 3, confirmação sempre): move arquivo ou pasta para a lixeira do sistema (nunca apaga permanentemente).', 3,
     '{"type":"object","properties":{"caminho":{"type":"string","minLength":1,"maxLength":4096}},"required":["caminho"],"additionalProperties":false}', 1),
    ('abrir_qualquer', 'Acesso total (nível 3, confirmação sempre): abre aplicativo, arquivo, pasta ou URL pelo mecanismo padrão do sistema.', 3,
     '{"type":"object","properties":{"alvo":{"type":"string","minLength":1,"maxLength":4096}},"required":["alvo"],"additionalProperties":false}', 1),
    ('listar_processos', 'Acesso total (nível 3, confirmação sempre): lista os processos do usuário atual.', 3,
     '{"type":"object","properties":{"limite":{"type":"integer","minimum":1,"maximum":500}},"additionalProperties":false}', 1),
    ('encerrar_processo', 'Acesso total (nível 3, confirmação sempre): envia um sinal a um processo do usuário atual (nunca ao PID 1 nem à própria Sexta-Feira).', 3,
     '{"type":"object","properties":{"pid":{"type":"integer","minimum":2,"maximum":4194304},"sinal":{"type":"string","enum":["TERM","KILL","INT","HUP"]}},"required":["pid"],"additionalProperties":false}', 1),
    ('informacoes_sistema_completas', 'Acesso total (nível 3, confirmação sempre): consulta informações completas do sistema (hardware, memória, discos, sessão).', 3,
     '{"type":"object","properties":{},"additionalProperties":false}', 1);
