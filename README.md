<div align="center">

# 🔵 Sexta-Feira

**Você chama, ela acorda. A Sexta-Feira mora no seu computador,
ouve só a sua voz e executa o que você autorizar.**

![A alma da Sexta-Feira](assets/alma.svg)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/PySide6-Qt-41CD52?logo=qt&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-11-0078D6?logo=windows&logoColor=white)
![Versão](https://img.shields.io/badge/vers%C3%A3o-0.16.0--python-0ea5e9)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

</div>

---

## O que ela é

A Sexta-Feira é uma assistente pessoal que mora no seu computador.
A tela principal é só a **alma** dela — um reator animado que muda de
cor conforme o estado (ouvindo, pensando, falando, aguardando sua
autorização). Tudo o resto fica escondido numa gaveta.

- 🎙️ **Chame pelo nome** — "Sexta-Feira, que horas são?" e ela responde.
  A detecção é local (whisper.cpp): sem a frase, o áudio é descartado
  na hora, nada é gravado nem enviado.
- 🗣️ **Ela responde falando** — voz em português brasileiro pelo Piper,
  100% local.
- 👤 **Só responde a você** — cadastre sua voz com cinco frases; outra
  pessoa chamando recebe silêncio. Só a assinatura da voz fica guardada,
  nunca a gravação.
- 🧠 **Ela escolhe o cérebro** — Ollama local (`llama3.2:3b`) para o
  simples e privado; OpenAI, Anthropic ou Gemini para o complexo, se
  você configurar uma chave. O motivo da escolha fica visível.
- 🛠️ **Ela executa** — tarefas, notas, abrir aplicativos e, com o
  **acesso total** ligado por você, comandos e arquivos. Antes de
  qualquer ação sensível, ela anuncia exatamente o que vai fazer e só
  executa com a sua autorização — na sua voz reconhecida ou na tela.
- 🌅 **Ela acorda saudando e resumindo o dia** — "Boa tarde, Gustavo"
  com tarefas e lembretes narrados em sequência (botão e comando para
  parar) e cartões deslizantes na alma: agenda, clima, manchetes e
  mercado. Clima (Open-Meteo, sem chave) e manchetes (feed RSS) só
  entram se você configurar; sem fonte, o cartão diz que não está
  ligado — ela não inventa dado.
- 💾 **Memória transparente** — tudo fica num SQLite local seu,
  consultável, editável e excluível. Nenhuma memória nasce em silêncio.

## Baixar o programa pronto (Windows)

1. Vá em **[Releases](../../releases)** e baixe `Sexta-Feira-windows.zip`.
2. Extraia e abra `Sexta-Feira.exe`. Não precisa instalar Python.
3. Na primeira abertura, ela se configura **conversando com você**.

> ⚠️ O programa ainda não tem assinatura digital paga, então o Windows
> pode mostrar "O Windows protegeu o seu PC". É o SmartScreen estranhando
> um executável novo, não um vírus: clique em **Mais informações →
> Executar assim mesmo**. Confira o `checksums.sha256` da Release se
> quiser validar o download: `Get-FileHash Sexta-Feira-windows.zip -Algorithm SHA256`.

### Para ela ouvir e falar

Ela precisa de dois programas locais gratuitos (whisper.cpp e Piper) e
dos modelos de voz. O script baixa os modelos e indica as fontes
oficiais dos programas:

```powershell
powershell -ExecutionPolicy Bypass -File .\baixar-modelos.ps1  # vem dentro do zip da Release
```

E para o cérebro local, instale o [Ollama](https://ollama.com) e rode
`ollama pull llama3.2:3b`. Sem Ollama, ela usa a nuvem se houver chave
definida (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY` ou `GEMINI_API_KEY` —
só por variável de ambiente, nunca em arquivo do projeto).

## Rodar do código

```powershell
git clone https://github.com/gustaf360/sexta-feira.git
cd sexta-feira
python -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python -m sexta_feira
```

Testes: `python -m pytest -q`

## Como ela é por dentro

```
src/sexta_feira/
├── alma.py          o reator animado (canvas Qt, sem navegador embutido)
├── app.py           janela, gaveta, confirmação, onboarding, bandeja
├── agente.py        turno de conversa + política de ferramentas
├── ferramentas.py   registro com níveis de permissão 0–3 e guardas
├── provedores.py    Ollama · OpenAI · Anthropic · Gemini (só stdlib)
├── roteador.py      ela decide provedor/modelo, com motivo visível
├── voz.py           whisper.cpp + Piper, wake word, autorização falada
├── locutor.py       reconhecimento da sua voz (embeddings, sem gravação)
├── onboarding.py    primeira conversa de configuração
├── resumo.py        saudação, resumo do dia e cartões deslizantes
├── audio.py         microfone e alto-falante (QtMultimedia)
├── db.py            SQLite local com migrações e backup
└── migracoes/       esquema 0001–0011, reaproveitado da versão Rust
```

A única dependência Python é o **PySide6**. Todo o resto é biblioteca padrão
do Python — inclusive os adaptadores de IA e o reconhecimento de voz.

## Segurança e privacidade

- **Acesso total nasce desligado.** Ligar é uma decisão sua, na gaveta.
- Ação sensível (nível 2+) **sempre** pede autorização, com anúncio
  exato do que será feito. Confiança não dispensa.
- Autorização por voz só vale com **a sua voz reconhecida**; "cancela"
  vence "autorizo"; silêncio não executa nada.
- Ela **nunca pede nem guarda senha**: elevação de privilégio é recusada.
- Excluir manda para a **lixeira**, nunca apaga de vez em silêncio.
- **Segredo não entra no banco nem no repositório**: chaves só por
  variável de ambiente. Banco, modelos e dados pessoais estão no
  `.gitignore` desde o primeiro arquivo.
- Indicador de microfone **permanente** na tela. Sem gravação escondida.
- Limitação honesta: o reconhecimento de voz é experimental e não tem
  prova de vida — uma gravação da sua voz pode enganar. Trate como
  conveniência forte, não como cofre.

## Estado real (sem promessa falsa)

| Capacidade | Estado |
|---|---|
| Alma, gaveta, conversa, memória, tarefas | ✅ construído e testado |
| Saudação, resumo do dia narrado e cartões | ✅ construído e testado; narração falada prova no Windows |
| Cérebro local (Ollama) + nuvem | ✅ construído; provado na versão anterior |
| Ferramentas com níveis e autorização | ✅ construído e testado |
| Voz: ouvir (whisper) e falar (Piper) | 🔶 construído; prova é no seu Windows |
| Chamar pelo nome / só a sua voz | 🔶 construído; calibração no seu ambiente |
| Programa `.exe` pela Release | 🔶 primeira compilação no GitHub Actions |
| Ler a tela, controlar apps, mídia, modo aula | 🗺️ roteiro, depois da voz provada |

Esta é a **v0.16.0-python**: a Sexta-Feira nasceu em Rust/Tauri
(v0.14.2) e foi transformada para Python por decisão do autor, para
viver no Windows dele. A versão Rust fica arquivada como referência.

## Roteiro

1. **Voz provada no Windows** — transcrever certo, responder falando,
   executar o simples.
2. **Ler a tela antes de agir** — só sob comando, com indicador visível.
3. **Controlar aplicativos por voz** e **buscar/abrir mídia**
   (filmes, séries, YouTube) por comando.
4. **Modo aula ao vivo** — ela conduz a tela explicando, no seu ritmo.
5. Aprender sozinha: pesquisar com fontes, guardar na memória local e
   se atualizar **com a sua autorização** — nunca em silêncio.

## Compilação automática

Cada tag `v*` compila o programa numa máquina Windows do GitHub Actions
(`windows-latest`, PyInstaller em pasta única) e publica o zip na
Release com checksum. Repositório público = minutos de Actions
gratuitos. Nenhum segredo é usado na compilação.

---

<div align="center">

Projeto pessoal de **Gustavo da Costa Ferreira** (Manaus, Brasil).
Identidade própria, sem afiliação com a Marvel — o nome é uma homenagem
de fã, e o código é todo original.

Licença: **MIT** — ver [LICENSE](LICENSE). Uso, cópia e modificação livres,
mantendo o aviso de copyright.

</div>
