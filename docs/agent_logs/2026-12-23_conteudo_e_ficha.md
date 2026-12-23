# Agent Log — Ficha clínica estruturada, geração de data/conteudo.db e atualização de release/

- **Data:** 2026-12-23
- **Escopo:** Separação de "Forma farmacêutica" e "Via de administração", exibição permanente das 4 seções clínicas estruturadas na ficha, geração real de `data/conteudo.db` (PubMed para os 32 princípios ativos prioritários + 60 condições clínicas) e atualização dos pacotes em `release/`.

## Alterações principais
- `src/app/regulatorio_repo.py`: adicionada derivação determinística `derive_administration_routes` (Oral, Nasal, Oftálmica, Otológica, Tópica / Dermatológica, Injetável, Retal, Vaginal, Inalatória, ou fallback `"Não informada na base — conferir na bula"`), filtragem de concentrações com unidade válida, e exposição de `classe_terapeutica` e `publico_uso` (`DS_RESTRICAO_USO`).
- `src/pipeline/anvisa/importer.py`: enriquecimento de `produto.classe_terapeutica` a partir de `DS_CATEGORIA_PRODUTO` em `TA_RESTRICAO_MEDICAMENTO.csv` (`108.367` produtos atualizados em `data/regulatorio.db`).
- `src/app/main_window.py`: ficha exibe **Forma farmacêutica** e **Via de administração** separados e mantém sempre visíveis as 4 seções clínicas (**1. Para quê / Para quem é utilizado?**, **2. Contraindicações**, **3. Interações medicamentosas**, **4. Reações adversas / Efeitos adversos**), exibindo a mensagem honesta `"Ainda não extraído da bula — consulte pelo botão Abrir no Bulário ANVISA."` quando não houver bula extraída.
- `tests/test_main_window.py` e `tests/test_bulas_pipeline.py`: adicionados testes offline para `derive_administration_routes` e para a exibição das 4 seções clínicas.

## Geração de `data/conteudo.db` e integridade
- **PubMed (32 princípios ativos prioritários → 50 IDs incluindo sais):** `1.000` artigos gravados (metadados bibliográficos apenas, `0` abstracts), `64` chamadas de rede + `36` cache hits em `cache/literatura/pubmed/`.
- **60 condições clínicas controladas:** `60` carregadas, `33` com associações reais, `304` associações `'Estudado na literatura'` (ex.: Depressão: 48, Insônia: 32, TDAH: 20, Dor neuropática: 16, SOP: 16, Osteoporose: 14, Hipotireoidismo: 14).
- **Integridade:** `data/regulatorio.db` (`integrity=['ok']`, `fk_errors=0`) e `data/conteudo.db` (`integrity=['ok']`, `fk_errors=0`).

## Testes e release
- `.venv/bin/python -m pytest -v` → **38 passed** (3.60s), 100% offline.
- `release/linux/EnciclopediaMedicamentos/` (`424 MiB`): inclui `_internal/data/regulatorio.db` e `_internal/data/conteudo.db`; smoke test offscreen/offline OK (`exit code 124`).
- `release/windows/EnciclopediaMedicamentos/` (`251 MiB`): inclui `data/regulatorio.db` e `data/conteudo.db` junto ao `build_windows.bat`.
- Auditoria de privacidade limpa (`PRIVACIDADE_LIMPA`).
