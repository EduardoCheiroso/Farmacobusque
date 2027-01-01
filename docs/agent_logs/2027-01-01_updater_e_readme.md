# Log — Verificador Manual de Atualizações (GitHub Releases) e Novo README.md

- **Data:** 2027-01-01
- **Escopo:** Versionamento centralizado, verificador manual de atualizações via GitHub Releases (100% stdlib + PySide6), integração na aba Configurações da `MainWindow`, reescrita completa do `README.md`, testes offline e reconstrução dos pacotes em `RELEASE/`.

## 1. Implementação
- **`src/app/version.py`:** centraliza `APP_NAME`, `APP_VERSION = "1.0.0"`, `GITHUB_REPO = "EduardoCheiroso/Farmacobusque"`, `GITHUB_REPO_URL` e `GITHUB_RELEASES_API_URL`.
- **`src/app/updater.py`:** implementa `parse_version`, `compare_versions`, `is_newer_version`, `truncate_release_notes` e `check_for_app_update` usando apenas `urllib.request` com `User-Agent` próprio e timeout de 8s. Retorna `AppUpdateResult` estruturado (`update_available`, `up_to_date` ou `error` com mensagem amigável offline). Nunca roda automaticamente.
- **`src/app/main_window.py`:**
  - Exibe versão atual (`v1.0.0`) nas abas **Configurações** e **Ajuda**.
  - Adiciona seção **Atualizações do aplicativo** na aba **Configurações** com botão **"Verificar atualizações do aplicativo"** claramente separado do botão **"Atualizar"** (dados ANVISA) do rodapé.
  - Executa verificação em thread separada (`_AppUpdateWorker`) e abre `_AppUpdateDialog` quando há nova versão, com resumo das novidades, lembrete de preservação dos dados pessoais (`biblioteca.db`, `notas.db`, `correcoes.db`) e botão **"Baixar no GitHub"** (`QDesktopServices.openUrl`).
- **`README.md`:** reescrito com visão geral offline-first, aviso legal, instruções de download/execução (Linux AppImage, Linux ZIP, Windows ZIP com nota SmartScreen e código-fonte), **Nota de Desenvolvimento e Autoria** e **Créditos e Fontes Utilizadas** (ANVISA Dados Abertos, Bulário Eletrônico ANVISA, NCBI/PubMed E-utilities, SciELO ArticleMeta, Python, PySide6, SQLite FTS5, pypdf, pytest, PyInstaller e AppImageTool).

## 2. Testes, Empacotamento e Auditoria
- **`tests/test_app_updater.py`:** 19 novos testes unitários 100% offline cobrindo comparação semântica, atualização disponível com truncamento de notas, app já atualizado, falhas de rede/HTTP/JSON e fluxo offscreen da `MainWindow`.
- **Suíte completa:** `.venv/bin/python -m pytest -v` → **57 passed** (0 erros).
- **Pacotes `RELEASE/` atualizados:** `Farmacobusque-1.0-linux-x86_64.zip` (175,4 MiB), `Farmacobusque-1.0-x86_64.AppImage` (125,5 MiB) e `Farmacobusque-1.0-windows-gerar-exe.zip` (72,1 MiB), com smoke tests offscreen OK.
- **Auditoria de privacidade:** 0 caminhos locais, 0 segredos e 0 dados pessoais nos arquivos versionados.
