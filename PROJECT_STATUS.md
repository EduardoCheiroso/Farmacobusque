# PROJECT_STATUS

Etapa atual: Etapa 4 concluída (aguardando Etapa 5).
Concluídas: Etapas 1 (fontes), 2 (estrutura/PySide6), 3 (schemas 5 DBs), 4 (importador ANVISA + carga completa).
Pendências: Etapas 5 a 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Importador ANVISA em src/pipeline/anvisa/ (independente da UI, cache em cache/anvisa/ ignorado no Git).
- Carga completa em data/regulatorio.db: 224.505 produtos, 209.092 registros, 4.225 princípios ativos, 106.361 relações (similares=nao_confirmada), 6.152 rejeitadas (N?O DECLARADO); integrity/FK ok.
- Fixture real offline em tests/fixtures/anvisa_sample.csv (46 linhas).
- Testes: '.venv/bin/python -m pytest -v' → 9 passed.
