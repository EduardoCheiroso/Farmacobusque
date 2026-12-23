# PROJECT_STATUS

Etapa atual: Etapa 10 concluída (aguardando Etapa 11).
Concluídas: Etapas 1–10 (fontes, estrutura, 5 DBs, ANVISA, atualização, UI, FTS5, bulas, literatura, condições).
Pendências: Etapas 11 e 12; confirmar deep-link do Bulário e intercambialidade formal de similares.
Observações para o próximo agente:
- Lista controlada de 60 condições em src/pipeline/condicoes/lista_condicoes.json e construtor em src/pipeline/condicoes/builder.py (build-time).
- Associações em conteudo.db estritamente separadas em 'Indicação em bula' e 'Estudado na literatura' (sem classificação off-label).
- MainWindow reconhece condições (nome/sigla/sinônimo) na barra única e exibe os dois blocos separados com aviso de precisão limitada.
- Testes: '.venv/bin/python -m pytest -v' → 30 passed (100% offline).
