# PROJECT_STATUS

Etapa atual: Etapa 12 concluída — Projeto finalizado (Etapas 1 a 12).
Concluídas: Todas as 12 etapas (fontes, estrutura, 5 DBs, ANVISA, atualização, UI, FTS5, bulas, literatura, condições, dados pessoais/JSON/backup, build Linux/Windows).
Pendências: gerar o executável .exe executando build_windows.bat em um computador Windows.
Observações:
- Ícone em assets/icons/icone-farmaco.png (256x256) e icone-farmaco.ico (multi-resolução) carregado via sys._MEIPASS.
- Build Linux validado: dist/EnciclopediaMedicamentos e EnciclopediaMedicamentos-linux.tar.gz (130 MiB); binário testado offscreen/offline.
- Desempenho com base completa (224.505 produtos): VmRSS 82,8 MiB; busca FTS5 média 24,01 ms (< 200 ms).
- Testes: '.venv/bin/python -m pytest -v' → 36 passed (100% offline); auditoria de privacidade limpa.
