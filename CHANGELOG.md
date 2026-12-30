# Changelog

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
