# PROJECT_STATUS

Etapa atual: Etapa 7 concluída (aguardando Etapa 8).
Concluídas: Etapas 1–7 (fontes, estrutura, schemas 5 DBs, importador, atualização, UI básica, busca FTS5).
Pendências: Etapas 8 a 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- regulatorio.db agora está na migração v2 (tabela virtual produto_fts com unicode61 remove_diacritics 2).
- Motor FTS5 em src/db/search.py (ranking exato > prefixo > parcial > bm25, detecção de ambiguidade, fallback fuzzy leve) integrado na MainWindow, importador e atualizador.
- Benchmark real em 224.505 produtos: sertralina 17,5 ms, cloridrato de sertralina 69,4 ms, Zoloft 3,9 ms, captopril 20,7 ms, zolof 3,4 ms (< 200 ms).
- Testes: '.venv/bin/python -m pytest -v' → 20 passed (100% offline).
