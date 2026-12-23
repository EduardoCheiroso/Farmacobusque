# PROJECT_STATUS

Etapa atual: Etapa 5 concluída (aguardando Etapa 6).
Concluídas: Etapas 1 (fontes), 2 (estrutura), 3 (schemas 5 DBs), 4 (importador ANVISA), 5 (atualização incremental).
Pendências: Etapas 6 a 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Serviço desacoplado da UI em src/db/regulatorio_updater.py (exportado em src/db/__init__.py).
- Cópia em pasta do usuário com substituição+backup se data/regulatorio.db for mais novo (ensure_user_regulatorio_db).
- Atualização via ETag/Last-Modified, timeout curto/silencioso offline, validação prévia de colunas, backup SQLite, diff sem apagar registros, rótulo 'Dados da ANVISA de DD/MM/AAAA'.
- Testes: '.venv/bin/python -m pytest -v' → 13 passed (100% offline).
