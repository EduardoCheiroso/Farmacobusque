# PROJECT_STATUS

Etapa atual: Etapa 3 concluída (aguardando Etapa 4).
Concluídas: Etapa 1 (fontes), Etapa 2 (estrutura/PySide6), Etapa 3 (schemas SQLite dos 5 bancos + migrações + testes).
Pendências: Etapas 4 a 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Schemas e migrações v1 em src/db/ (regulatorio.db, conteudo.db, biblioteca.db, notas.db, correcoes.db).
- Caminhos compatíveis Windows/Linux/PyInstaller em src/db/paths.py; ensure_user_databases() chamado em src/app/main.py.
- Todo dado externo exige fonte_id; secao_bula bloqueia 'posologia' (Regra 12).
- Testes: '.venv/bin/python -m pytest -v' → 6 passed (inclui 20 registros fictícios + integrity/FK checks).
