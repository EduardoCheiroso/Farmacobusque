# ARCHITECTURE

- Linguagem/UI: Python + PySide6. Banco: SQLite (FTS5 para busca). Empacotamento: PyInstaller em modo pasta, gerado no Windows.
- Estrutura: src/app (interface), src/pipeline (coleta e construção de dados), src/db (schema e migrações), tests, docs.
- Dados: data/regulatorio.db e data/conteudo.db acompanham o programa; biblioteca.db, notas.db e correcoes.db na pasta de dados do usuário.
- Pipelines só na construção; o app só lê os bancos e atualiza a camada ANVISA (ETag/Last-Modified, diff, backup antes de aplicar, validação de colunas).
- Rótulos de origem: "Registro ANVISA", "Extraído automaticamente da bula", "Estudado na literatura".
- Edição local: tabela correcao (correcoes.db) sobreposta ao original; botão restaurar; aviso se a fonte mudou.
- Decisões em aberto: confirmadas na etapa 1 (docs/SOURCES.md).
- Versões finais: .exe (Windows, gerado no Windows) e executável Linux (gerado no Linux, de preferência no sistema mais antigo a atender, por causa da glibc). Recursos em data/ são lidos por função auxiliar compatível com PyInstaller. regulatorio.db atualizável fica numa cópia na pasta de dados do usuário.
- Compartilhamento por pacotes .json (correções próprias; coleção). Importação valida o formato e nunca executa conteúdo. Prioridade: correção própria > importada > original; hash do valor original detecta fonte alterada.
