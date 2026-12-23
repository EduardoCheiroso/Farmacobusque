# PROJECT_STATUS

Etapa atual: Etapa 11 concluída (aguardando Etapa 12).
Concluídas: Etapas 1–11 (fontes, estrutura, 5 DBs, ANVISA, atualização, UI, FTS5, bulas, literatura, condições, dados pessoais/correções/JSON/backup).
Pendências: Etapa 12 (testes finais e build Windows/Linux); confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Camada de dados pessoais em src/db/user_data.py (biblioteca.db, notas.db, correcoes.db), sem contas/login/senha.
- Edição local com prioridade própria > importada > original, selos e aviso 'A fonte mudou desde a sua edição; confira'.
- Compartilhamento seguro em .json versionado (correções próprias sem favoritos/notas; coleções sem notas) e backup/restauração com cópia prévia.
- Testes: '.venv/bin/python -m pytest -v' → 35 passed (100% offline).
