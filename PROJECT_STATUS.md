# PROJECT_STATUS

Etapa atual: Ficha clínica estruturada, data/conteudo.db real e pacotes release/ atualizados.
Concluídas: Etapas 1–12 + revisão visual + Forma/Via separadas + 4 seções clínicas + data/conteudo.db (PubMed + 60 Condições).
Pendências: executar build_windows.bat em um PC Windows a partir de release/windows/EnciclopediaMedicamentos/.
Observações:
- Ficha exibe Forma farmacêutica e Via de administração (derivação determinística), Público, Classe terapêutica e sempre as 4 seções clínicas estruturadas (com mensagem honesta quando sem bula extraída).
- data/conteudo.db real (544 KiB): 1.000 artigos do PubMed (32 PAs prioritários / 50 sais, sem abstracts) + 60 condições (33 associadas, 304 vínculos); integrity=ok, fk=0 em regulatorio.db e conteudo.db.
- Release validado com regulatorio.db + conteudo.db: release/linux (424 MiB, smoke test OK) e release/windows (251 MiB); privacidade limpa.
- Testes: '.venv/bin/python -m pytest -v' → 38 passed (100% offline).
