# Arquitetura — Sexta-Feira em Python

Decisão de 30/12/2026: a máquina do autor virou Windows 11 e ele
decidiu transformar a Sexta-Feira para Python, com repositório público
compilando o programa no GitHub Actions. A versão Rust/Tauri (v0.14.2)
fica arquivada como referência e rollback.

## Escolhas e por quê

- **PySide6, única dependência.** Interface, microfone, alto-falante e
  bandeja num pacote só. Todo o resto — HTTP dos provedores, SQLite,
  MFCC do locutor, WAV — é biblioteca padrão.
- **Alma em canvas Qt (QPainter), não QWebEngine.** Um navegador
  embutido custaria centenas de MB e RAM em idle num assistente que
  fica sempre aberto. Anéis, halo, partículas e pulso pela voz ficam
  fluidos em 2D desenhado à mão.
- **QtMultimedia para áudio**, em vez de sounddevice/numpy: uma
  dependência a menos e nenhuma DLL extra para o PyInstaller coletar.
  Se a troca de dispositivo (fone Bluetooth) virar problema real no
  Windows, reavaliar com prova.
- **whisper.cpp e Piper como subprocessos**: se travarem, morrem sem
  congelar a janela. Modelos fora do instalador, baixados uma vez para
  `%USERPROFILE%\sexta-feira\modelos`, com autodetecção.
- **PyInstaller em pasta única (onedir)**, não onefile: abre mais
  rápido e o antivírus estranha menos. Zip + checksum na Release.
- **Zero I/O na thread da interface**: conversa, transcrição e síntese
  rodam em trabalhadores; a alma nunca congela esperando rede ou disco.
- **Chaves só por variável de ambiente.** Cofre do Windows (Credential
  Manager) é o próximo passo natural, sem mudar o desenho.

## O que veio da versão Rust

Esquema SQLite e migrações 0001–0010, registro de ferramentas e níveis
0–3, guardas do acesso total, roteador "ela decide", wake word por
transcrição com sensibilidade, cadastro de voz por embeddings,
onboarding por voz, visual "só a alma" e a regra de ouro: erro nunca
silencioso.

## Riscos conhecidos

- Executável sem assinatura: SmartScreen vai estranhar na primeira
  abertura (avisado no README). Assinatura gratuita para open source
  (ex.: SignPath) é caminho futuro.
- Reconhecimento de voz MFCC é experimental, sem prova de vida.
- Wake word por transcrição custa CPU a cada segmento de fala; modelo
  tiny/base recomendado. Detector dedicado é evolução futura.
- Modelo local pequeno (3B) chama ferramenta de forma irregular; o
  protocolo JSON de reserva e a recusa nomeada cobrem a falha.
