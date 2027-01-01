# Changelog

## 0.16.0-python — 01/01/2027

Saudação, resumo do dia e cartões — conceitos aproveitados da auditoria
do Kobi (assistente comercial estilo JARVIS), no desenho dela: custo
zero e nenhuma fonte inventada. Câmera/rosto, voz de personagem e
conectar contas sem autorização ficaram de fora, recusados.

- **Saudação por horário** com o nome configurado, ao abrir e ao
  acordar pelo nome — visível na alma e falada se a voz estiver ligada.
- **Resumo do dia narrado** em sequência pelo Piper, com botão
  "Parar resumo" e comando falado/digitado ("para o resumo").
  Liga/desliga na gaveta Config; nasce ligado só com dados locais.
- **Cartões deslizantes** na alma (‹ › ou Alt+←/→): agenda de hoje
  (tarefas e lembretes do banco local), clima, manchetes e mercado.
- Clima via Open-Meteo (sem chave), só se ligado e com coordenadas
  digitadas pelo usuário — sem geolocalização silenciosa. Manchetes
  só com feed RSS/Atom configurado por ele. Mercado nasce "não
  ligado": sem fonte pública sem chave no padrão do código, ela não
  inventa cotação. Cartão sem fonte diz honestamente que não está
  ligado e não entra na narração.
- Migração 0011 (`daily_summary_enabled`, `news_feed_url`); campos de
  clima/manchetes na gaveta Config.
- 18/18 testes verdes (5 novos: saudação por faixa, resumo sem fontes
  sem tocar a rede, resumo com dados locais, clima/manchetes com fonte
  falsa e fora do ar, comando de parar). Foto real da alma com cartões
  em 1366×768 conferida. Narração falada e acordar pelo nome seguem
  dependendo da prova no Windows do dono.

## 0.15.0-python — 30/12/2026

A Sexta-Feira vira Python e passa a viver no Windows.

- Reescrita completa em Python 3.12 + PySide6 (única dependência);
  todo o resto é biblioteca padrão.
- Alma em canvas Qt (QPainter): reator animado, partículas, estados
  por cor, reação ao nível da voz. Sem navegador embutido.
- Gaveta escondida (Conversa, Voz, Tarefas, Memória, Config),
  indicador permanente de microfone, bandeja do sistema.
- Cérebro: Ollama local + OpenAI, Anthropic, Gemini e compatível;
  ela decide provedor/modelo com motivo visível.
- Ferramentas com níveis 0–3, validação rígida, acesso total desligado
  por padrão, anúncio exato e autorização por voz reconhecida.
- Voz local: whisper.cpp (ouvido) e Piper (boca) com autodetecção em
  `%USERPROFILE%\sexta-feira\modelos`; wake word por transcrição local;
  responder apenas ao dono (embeddings MFCC, sem gravação bruta);
  onboarding por voz na primeira abertura.
- SQLite com as migrações 0001–0010 reaproveitadas da versão Rust,
  WAL, chaves estrangeiras e backup antes de migrar.
- Windows: lixeira de verdade, abrir aplicativos/arquivos, processos,
  autostart opcional, PyInstaller em pasta única via GitHub Actions
  com Release e checksum.
- Erro nunca silencioso: aparece na alma em texto claro.

### Histórico anterior (versão Rust/Tauri, arquivada como referência)

- 0.14.2 — cadeia voz→resposta corrigida (ganho, TTS nasce ligado,
  resposta e erro visíveis na alma).
- 0.14.1 — fechamento com revisão do Antigravity; par Tauri travado.
- 0.14.0 — onboarding por voz com autodetecção.
- 0.13.0 — acesso total com autorização por voz reconhecida.
- 0.12.x — responder apenas ao dono; só a alma na tela; ela decide o
  provedor.
- 0.11.0 — chamar pelo nome (wake word por transcrição local).
- 0.10.0 — falar e ela executar (tool calling).
- 0.9.0 — memória transparente, widgets, backup, modo discreto.
- 0.7.0 — voz push-to-talk e registro de ferramentas.
- 0.5.0 — reator 3D e multimodelo.
- 0.3.0 — fundação Tauri + SQLite.
