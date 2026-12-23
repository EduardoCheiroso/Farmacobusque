# PROJECT_STATUS

Etapa atual: Etapa 8 concluída (aguardando Etapa 9).
Concluídas: Etapas 1–8 (fontes, estrutura, 5 DBs, importador, atualização, UI, FTS5, pipeline de bulas + exibição).
Pendências: Etapas 9 a 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Pipeline de bulas (build-time) em src/pipeline/bulas/ (extrator determinístico RDC 47/2009 sem posologia, manifesto relativo em cache/bulas/, relatório de cobertura em conteudo.db).
- Dependência pypdf isolada em requirements-pipeline.txt (requirements.txt do app segue só com PySide6).
- MainWindow lê conteudo.db via src/app/conteudo_repo.py com selo 'Extraído automaticamente da bula' e fallback limpo quando ausente.
- Testes: '.venv/bin/python -m pytest -v' → 23 passed (100% offline).
