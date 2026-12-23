# PROJECT_STATUS

Etapa atual: Etapa 2 concluída (aguardando Etapa 3).
Concluídas: Etapa 1 (docs/SOURCES.md), Etapa 2 (estrutura, .venv, Git, janela PySide6 e teste).
Pendências: Etapas 3 a 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Ponto de entrada compatível com os scripts de build: src/app/main.py (PySide6).
- Dependências em requirements.txt (runtime) e requirements-dev.txt (pytest); ambiente em .venv.
- ANVISA: usar TA_CONSULTA_MEDICAMENTOS.CSV (ISO-8859-1, ';', tem DS_REFERENCIA e ETag/Last-Modified).
- Testes: rodar '.venv/bin/python -m pytest' (Linux) ou '.venv\Scripts\python -m pytest' (Windows).
