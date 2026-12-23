# PROJECT_STATUS

Etapa atual: Etapa 6 concluída (aguardando Etapa 7).
Concluídas: Etapas 1 (fontes), 2 (estrutura), 3 (schemas 5 DBs), 4 (importador ANVISA), 5 (atualização), 6 (interface básica).
Pendências: Etapas 7 a 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Temas centralizados em src/app/themes.py (Claro, Escuro, Automático); consulta LIKE (máx. 50) em src/app/regulatorio_repo.py.
- Janela em src/app/main_window.py com Ctrl+K, ficha com selo 'Registro ANVISA', botão Bulário, rodapé fixo com aviso legal, data ANVISA e botão Atualizar assíncrono.
- RAM ao abrir com regulatorio.db completo (224.505 produtos): VmRSS 78,0 MiB.
- Testes: '.venv/bin/python -m pytest -v' → 16 passed (100% offline).
