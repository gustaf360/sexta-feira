# Baixa o ouvido (whisper.cpp + modelo) e a voz (Piper + pt_BR-faber)
# para %USERPROFILE%\sexta-feira\modelos — onde ela procura sozinha.
# Fontes oficiais apenas. Rode uma vez no PowerShell.
$ErrorActionPreference = "Stop"
$modelos = Join-Path $env:USERPROFILE "sexta-feira\modelos"
New-Item -ItemType Directory -Force $modelos | Out-Null

Write-Host "Baixando modelo de transcrição (ggml-base, ~140 MB)..."
Invoke-WebRequest "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin" `
  -OutFile (Join-Path $modelos "ggml-base.bin")

Write-Host "Baixando a voz em português (Piper)..."
$base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium"
Invoke-WebRequest "$base/pt_BR-faber-medium.onnx" `
  -OutFile (Join-Path $modelos "pt_BR-faber-medium.onnx")
Invoke-WebRequest "$base/pt_BR-faber-medium.onnx.json" `
  -OutFile (Join-Path $modelos "pt_BR-faber-medium.onnx.json")

Write-Host ""
Write-Host "Faltam os programas whisper-cli.exe e piper.exe (Windows):"
Write-Host "  whisper.cpp: https://github.com/ggml-org/whisper.cpp/releases (zip Windows x64)"
Write-Host "  Piper:       https://github.com/rhasspy/piper/releases (piper_windows_amd64.zip)"
Write-Host "Extraia os dois dentro de $modelos e abra a Sexta-Feira:"
Write-Host "ela encontra tudo sozinha e diz o que faltar, se faltar."
