# Agent Log — Revisão visual, limpeza de dados e atualização de release

- **Data:** 2026-12-23
- **Escopo:** Elevação visual da interface (tela inicial limpa, botão cápsula de tema, correção de contraste e cursor), limpeza/enriquecimento dos dados da ANVISA, agrupamento de resultados sem repetições, ocultação de blocos vazios e atualização dos pacotes em `release/`.

## Principais alterações
- **Interface e temas (`src/app/themes.py`, `src/app/main_window.py`):**
  - Tela inicial limpa (`landing_view`) centralizada com ícone, título e barra de busca `"Pesquise o que quiser"`, sem carregar lista automaticamente; clicar em **"Busca"** reseta a pesquisa e volta à tela inicial.
  - Removido `QComboBox` de tema e substituído pelo botão cápsula `#ThemeToggleButton` (`Tema: Claro` / `Tema: Escuro` / `Tema: Automático`) com texto `#FFFFFF`.
  - Corrigida especificidade QSS de `#SourceBadge` (`Registro ANVISA`), garantindo texto `#FFFFFF` sobre `#BD0000` (claro) e `#E61F93` (escuro), bordas uniformes e rolagem suave (`ScrollPerPixel`, `ArrowCursor`).
  - Bulário ANVISA abre `https://consultas.anvisa.gov.br/#/bulario/q/?nomeProduto=<NOME>` e copia o nome com aviso `"Nome copiado! Se o site pedir, cole na busca com Ctrl+V."`.
  - Blocos vazios de **"Informações da Bula"** e **"Literatura"** ocultados quando não há dados em `conteudo.db`; quando há, exibe chips de **Palavras-chave / Condições associadas**, **Contraindicações** e **Reações adversas**.
- **Limpeza, enriquecimento e agrupamento (`src/pipeline/anvisa/normalize.py`, `importer.py`, `src/db/regulatorio_updater.py`, `src/db/search.py`, `src/app/regulatorio_repo.py`, `src/app/conteudo_repo.py`):**
  - `html.unescape()` aplicado na normalização e leitura (corrige `&#193;gua` → `Água`).
  - Filtrados `BAIXO RISCO`, `DINAMIZADO`, `Gases Medicinais` e produtos sem princípio ativo (`32.854` linhas filtradas na reimportação; `197.803` medicamentos válidos gravados; `integrity=ok`, `fk=0`).
  - Enriquecimento via `TA_RESTRICAO_MEDICAMENTO.csv` e `TA_PRECOS_MEDICAMENTOS.csv` para exibir **Forma farmacêutica / Via** e **Concentrações registradas** (sem posologia).
  - Busca FTS5 agrupada por `(nome, princípio ativo, categoria)` eliminando repetições (`COMOV` → 1 item único em 3,1 ms; `Zoloft` → 1 item único em 4,6 ms com 4 fabricantes agrupados na seção **Fabricantes**).

## Verificações finais
- `.venv/bin/python -m pytest -v` → **37 passed** (100% offline).
- `release/linux/EnciclopediaMedicamentos` (`418 MiB`): smoke test offscreen/offline OK (`exit code 124`), criou os 3 bancos do usuário e a cópia de `regulatorio.db`.
- `release/windows/EnciclopediaMedicamentos` (`244 MiB`): pacote limpo atualizado com `build_windows.bat` e nova base `regulatorio.db`.
- Auditoria de privacidade limpa (`PRIVACIDADE_LIMPA`).
