# Farmacobusque

Enciclopédia desktop 100% offline-first de medicamentos registrados no Brasil, com foco em privacidade, transparência de fontes e consulta rápida. Reúne dados regulatórios públicos da ANVISA, ficha clínica estruturada, busca por condições clínicas, referências bibliográficas científicas e biblioteca pessoal local (favoritos, coleções, notas e correções) — sem contas, cadastro, login, rastreamento ou telemetria. **O aplicativo é apenas uma ferramenta para simplificar a busca e a organização desses dados; recomenda-se sempre consultar a bula oficial (e um profissional de saúde) em vez de confiar cegamente nas informações exibidas aqui.**

---

## Aviso Legal

- **Sem posologia:** o Farmacobusque **não** exibe, sugere nem calcula doses, posologias ou esquemas terapêuticos.
- **Uso informativo e acadêmico:** o conteúdo tem finalidade exclusivamente de consulta e estudo e **não substitui** avaliação médica, orientação farmacêutica nem a bula oficial vigente do medicamento.
  
## Transparência: Desenvolvimento e Origem dos Dados

- **Código do aplicativo:** O código-fonte do Farmacobusque foi escrito com auxílio de ferramentas de **Inteligência Artificial**, sob **direção criativa, técnica, clínica e decisória humana** — todas as decisões de arquitetura, escopo, regras de segurança e design foram definidas pelo criador.
- **Base de dados (zero conteúdo gerado por IA):** Os dados de medicamentos, registros regulatórios e referências científicas **não são gerados nem inventados por IA**. Toda a base é extraída e organizada diretamente de **fontes públicas e oficiais** (Dados Abertos da ANVISA, Bulário Eletrônico da ANVISA, NCBI/PubMed e SciELO), preservando a rastreabilidade de origem.

---

## Recursos Principais

- **Busca rápida offline (SQLite FTS5):** pesquisa por nome comercial, princípio ativo, número de registro ANVISA, fabricante ou condição clínica, com tolerância a acentos e pequenos erros de digitação.
- **Ficha clínica estruturada:** apresenta princípio ativo, forma farmacêutica, via de administração, concentrações registradas, público, classe terapêutica, fabricantes, apresentações, relações (referência/genérico/similar) e as 4 seções clínicas estruturadas (indicações, contraindicações, interações medicamentosas e reações adversas), além de referências científicas e atalho direto para o Bulário Eletrônico da ANVISA.
- **Privacidade e biblioteca pessoal 100% local:** favoritos, coleções, notas e correções ficam em bancos SQLite separados dos dados do programa (`~/.local/share/EnciclopediaMedicamentos` no Linux; `%APPDATA%\EnciclopediaMedicamentos` no Windows), preservados automaticamente ao atualizar o aplicativo ou a base regulatória.
- **Backup e compartilhamento seguro (`.json`):** backup/restauração manual em Configurações e exportação/importação de correções ou coleções em `.json` (favoritos, notas e arquivos `.db` nunca são compartilhados).
- **Atualizações sob demanda (nunca automáticas):**
  - **Base de medicamentos ANVISA:** botão **Atualizar** no rodapé (atualiza apenas a cópia local de `regulatorio.db`).
  - **Versão do aplicativo:** botão **Verificar atualizações do aplicativo** na aba **Configurações** (consulta manualmente o GitHub Releases apenas quando acionado pelo usuário).

---

## Como Baixar e Executar

Os pacotes prontos para uso estão disponíveis na página oficial de [GitHub Releases](https://github.com/EduardoCheiroso/Farmacobusque/releases).

### Linux — AppImage (recomendado)

1. Baixe `Farmacobusque-1.0-x86_64.AppImage`.
2. Conceda permissão de execução e abra o aplicativo:

```bash
chmod +x Farmacobusque-1.0-x86_64.AppImage
./Farmacobusque-1.0-x86_64.AppImage
```

> **Dica:** em sistemas sem FUSE configurado, execute com `./Farmacobusque-1.0-x86_64.AppImage --appimage-extract-and-run`.
> Em distribuições Linux mínimas, pode ser necessário instalar bibliotecas do Qt/X11: `sudo apt install libxcb-cursor0 libegl1 libgl1 libxkbcommon-x11-0`.

### Linux — ZIP

1. Baixe e extraia `Farmacobusque-1.0-linux-x86_64.zip`.
2. Entre na pasta extraída e execute:

```bash
./EnciclopediaMedicamentos
```

### Windows — ZIP

1. Baixe e extraia `Farmacobusque-1.0-windows-x86_64.zip` (não há instalador).
2. Abra a pasta extraída (`EnciclopediaMedicamentos`) e dê dois cliques em `EnciclopediaMedicamentos.exe`.

> **Aviso do Windows SmartScreen:** como o executável não possui assinatura digital comercial, o Windows pode exibir *"O Windows protegeu seu PC"*. Clique em **Mais informações** e depois em **Executar assim mesmo**.

> **Preservação de dados ao atualizar:** ao baixar uma versão mais nova do Farmacobusque, seus dados pessoais (`biblioteca.db`, `notas.db` e `correcoes.db`) permanecem intactos na pasta de dados do usuário.

---

## Como Rodar pelo Código-Fonte

Requisitos: **Python 3.11+** (Linux ou Windows).

### Linux

```bash
git clone https://github.com/EduardoCheiroso/Farmacobusque.git
cd Farmacobusque
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> Os bancos `data/regulatorio.db` e `data/conteudo.db` não são versionados no Git devido ao tamanho. Você pode obtê-los de um pacote da página de [Releases](https://github.com/EduardoCheiroso/Farmacobusque/releases) (copiando a pasta `data/` para a raiz do projeto) ou gerá-los pelos pipelines offline em `src/pipeline/`.

Para iniciar o aplicativo:

```bash
python -m src.app.main
```

### Windows (PowerShell / CMD)

```bat
git clone https://github.com/EduardoCheiroso/Farmacobusque.git
cd Farmacobusque
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m src.app.main
```

### Testes Automatizados (100% offline)

```bash
pip install -r requirements-dev.txt
pytest -v
```

### Empacotamento Local

- **Linux:** `./build_linux.sh`
- **Windows:** execute `build_windows.bat` na raiz do projeto (com Python 3.11+ no `PATH`).

---

## Estrutura do Projeto

- `src/app/` — Interface gráfica desktop em PySide6 (Qt 6), temas, versão centralizada, verificador manual de atualizações e repositórios de leitura.
- `src/db/` — Esquemas SQLite, migrações, busca FTS5, dados do usuário e atualizador regulatório da ANVISA.
- `src/pipeline/` — Pipelines offline de coleta e construção (`anvisa/`, `bulas/`, `literatura/`, `condicoes/`).
- `assets/icons/` — Ícones do aplicativo (`.png` e `.ico`).
- `tests/` — Suíte de testes unitários e de interface (100% offline).
- `docs/` — Documentação das fontes públicas (`SOURCES.md`) e registros de desenvolvimento (`agent_logs/`).

---

## Nota de Desenvolvimento e Autoria

O código-fonte deste aplicativo foi desenvolvido com o auxílio de ferramentas de programação por inteligência artificial. Contudo, **todas as decisões técnicas, arquiteturais, clínicas, de privacidade e criativas foram integralmente conduzidas, revisadas e definidas pelo criador do projeto**. O produto final é 100% determinístico e offline-first, sem uso de IA generativa dentro do aplicativo.

---

## Créditos e Fontes Utilizadas

### Fontes de Dados Públicas

- **ANVISA — Dados Abertos de Medicamentos:** registros de medicamentos, princípios ativos, empresas detentoras, apresentações e restrições — [dados.anvisa.gov.br/dados](https://dados.anvisa.gov.br/dados/)
- **ANVISA — Bulário Eletrônico:** consulta oficial de bulas vigentes para verificação direta pelo usuário — [consultas.anvisa.gov.br/#/bulario/q/](https://consultas.anvisa.gov.br/#/bulario/q/)
- **NCBI / PubMed (E-utilities):** metadados bibliográficos de artigos científicos (sem armazenamento de resumos/abstracts protegidos por direitos autorais; sujeito às políticas do NCBI) — [eutils.ncbi.nlm.nih.gov/entrez/eutils](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/) · [Políticas do NCBI](https://www.ncbi.nlm.nih.gov/home/about/policies/)
- **SciELO — ArticleMeta API:** metadados bibliográficos em acesso aberto (licença padrão CC-BY, com atribuição de fonte e link oficial) — [articlemeta.scielo.org/api/v1](https://articlemeta.scielo.org/api/v1/) · [scielo.br](https://www.scielo.br/)

Detalhes técnicos sobre colunas, formatos, cabeçalhos e termos de uso de cada fonte estão documentados em [docs/SOURCES.md](docs/SOURCES.md).

### Bibliotecas e Ferramentas Open-Source

- **Python** (biblioteca padrão: `sqlite3`, `urllib`, `pathlib`, `json`, entre outras) — [python.org](https://www.python.org/)
- **PySide6 / Qt for Python** — interface gráfica desktop multiplataforma (`requirements.txt`) — [doc.qt.io/qtforpython-6](https://doc.qt.io/qtforpython-6/)
- **SQLite & FTS5** — armazenamento local e busca textual rápida offline — [sqlite.org/fts5.html](https://www.sqlite.org/fts5.html)
- **pypdf** — extração de texto de PDFs exclusivamente nos pipelines offline de construção (`requirements-pipeline.txt`, nunca empacotada no aplicativo final) — [pypdf.readthedocs.io](https://pypdf.readthedocs.io/)
- **pytest** — suíte de testes automatizados offline (`requirements-dev.txt`) — [docs.pytest.org](https://docs.pytest.org/)
- **PyInstaller** — empacotamento dos executáveis standalone para Linux e Windows — [pyinstaller.org](https://pyinstaller.org/)
- **AppImageTool (AppImageKit)** — empacotamento portátil AppImage para Linux — [github.com/AppImage/appimagetool](https://github.com/AppImage/appimagetool)
