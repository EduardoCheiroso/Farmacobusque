# PROJECT_STATUS

Etapa atual: Etapa 9 concluída (aguardando Etapa 10 ou 11).
Concluídas: Etapas 1–9 (fontes, estrutura, 5 DBs, importador, atualização, UI, FTS5, bulas, literatura PubMed/SciELO).
Pendências: Etapas 10 (opcional), 11 e 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Pipeline de literatura (build-time) em src/pipeline/literatura/: PubMed (3 req/s sem chave, 10 req/s com PUBMED_API_KEY, tool/email via env, máx. 20/PA priorizando revisões, sem abstracts, cache em cache/literatura/).
- Coletor modular opcional SciELO ArticleMeta por lista de PIDs (sem scraping de search.scielo.org).
- MainWindow exibe seção 'Literatura' de conteudo.db com selo 'Estudado na literatura', aviso obrigatório e links clicáveis.
- Testes: '.venv/bin/python -m pytest -v' → 27 passed (100% offline).
