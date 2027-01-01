# Log — Preparação Farmacobusque 1.0V para GitHub e Pacotes RELEASE/

- **Data:** 2027-01-01
- **Escopo:** Auditoria de privacidade/segurança, atualização de `.gitignore` e `README.md`, criação da pasta `RELEASE/` com Linux ZIP, Linux AppImage e Plano B Windows (GitHub Actions + pacote `build_windows.bat`).

## 1. Auditoria de Privacidade e Limpeza
- Varredura completa em todos os arquivos rastreados (`git ls-files`) e novos arquivos buscando caminhos absolutos (`/home/...`, `/Users/...`, `C:\Users\...`), usuário do SO, hostname, e-mails pessoais, `PUBMED_API_KEY`, tokens, senhas e binários pesados.
- Resultado: **0 ocorrências** de caminhos locais, segredos ou dados pessoais.
- Removida referência local específica da distribuição em `README_COMECE_AQUI.md`.
- `.gitignore` atualizado para cobrir `RELEASE/`, `release/`, `dist/`, `build/`, `cache/`, `.venv/`, `.venv-build/`, `.wine-build/`, `*.db`, `*.AppImage`, `*.zip`, `*.tar.gz`, `.env`, `.env.*` e `__pycache__/`.
- Criado `README.md` na raiz com descrição do projeto, aviso legal (sem posologia, fontes públicas ANVISA e NCBI/PubMed), instruções de download/execução no Linux (AppImage e ZIP) e Windows (ZIP com aviso SmartScreen) e execução via código-fonte.

## 2. Empacotamento em `RELEASE/` (ignorado pelo Git)
- **Linux ZIP (`RELEASE/Farmacobusque-1.0-linux-x86_64.zip`):** empacotado a partir do build PyInstaller `--onedir` validado com `data/regulatorio.db`, `data/conteudo.db`, `assets/icons/` e `LEIA-ME.txt`. Smoke test offscreen (`QT_QPA_PLATFORM=offscreen`) OK.
- **Linux AppImage (`RELEASE/Farmacobusque-1.0-x86_64.AppImage`):** montado com estrutura `AppDir` válida (`AppRun`, `farmacobusque.desktop`, `icone-farmaco.png` na raiz e em `usr/share/icons/hicolor/256x256/apps/`, bundle em `usr/bin/`) e gerado com `appimagetool-x86_64.AppImage` + `runtime-x86_64` baixados em `/tmp/`. Smoke test offscreen (`--appimage-extract-and-run`) validado.
- **Windows (Plano B automático):** Wine não estava instalado no ambiente e não havia permissão `sudo` para instalação de pacotes do sistema. Conforme especificado, não foi gerado `.exe` quebrado/simulado; foi criado o workflow `.github/workflows/build-windows.yml` (rodando em `windows-latest` no GitHub Actions) e gerado `RELEASE/Farmacobusque-1.0-windows-gerar-exe.zip` com `build_windows.bat`, bancos atualizados e instruções.

## 3. Validação
- Suíte automatizada: `.venv/bin/python -m pytest -v` → **38 passed** (100% offline).
- `git status` verificado: nenhum arquivo `.db`, `.zip`, `.AppImage` ou pasta `RELEASE/` será enviado no `git push`.
