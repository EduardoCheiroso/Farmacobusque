# DEVELOPMENT_RULES

1. Faça somente a etapa pedida. Nenhuma funcionalidade extra sem autorização.
2. Não mude decisões de arquitetura em silêncio; proponha e espere aprovação.
3. Todo dado externo é gravado com url de origem e data. Sem fonte, não grave.
4. Dado não encontrado = "não encontrado". Nunca invente ou complete.
5. Nunca use IA generativa dentro do produto final.
6. Separe regulatorio.db e conteudo.db dos dados do usuário (biblioteca.db, notas.db, correcoes.db). Nenhuma atualização altera os dados do usuário.
7. Pipelines (bulas, PubMed, SciELO) rodam só na construção, nunca no app.
8. Responda com diffs ou arquivos alterados; não reescreva o que não mudou.
9. Sem testes passando, a etapa não está concluída.
10. Ao final: atualize PROJECT_STATUS.md (máx. 10 linhas) e registre em docs/agent_logs/.
11. Dados fictícios só se marcados claramente como fictícios.
12. Não inclua posologia.
13. Os dados do usuário ficam em arquivos separados (biblioteca.db = favoritos e coleções; notas.db = notas; correcoes.db = correções) na pasta de dados do usuário (Windows: %APPDATA%\EnciclopediaMedicamentos; Linux: ~/.local/share/EnciclopediaMedicamentos), nunca ao lado do programa.
14. Projeto privado: sem GitHub, sem integração contínua, sem instalador. Git apenas local.
15. Mantenha o código compatível com Windows e Linux (use pathlib, sem caminhos fixos).
16. Sem contas, cadastro, login nem senha. Na primeira abertura o app cria biblioteca.db, notas.db e correcoes.db sozinho na pasta de dados do usuário e usa direto. Backup manual: botões "Fazer backup", "Restaurar backup" e "Abrir pasta de dados" em Configurações.
17. Arquivos incluídos no programa (pasta data/) são lidos por uma função auxiliar que funciona tanto no código-fonte quanto empacotado pelo PyInstaller (sys._MEIPASS).
18. regulatorio.db atualizável: na primeira abertura, copiar data/regulatorio.db para a pasta de dados do usuário e atualizar a cópia (a pasta do programa pode ser somente leitura). Se o banco empacotado for mais novo que a cópia, substituir a cópia depois de fazer backup.
19. Compartilhamento: o que o usuário envia a outras pessoas são apenas pacotes .json (correções próprias; coleção escolhida), nunca os arquivos .db. Favoritos e notas nunca entram no pacote de correções. A importação só lê texto, valida o formato e nunca executa nada do arquivo. Correção própria vale mais que importada, e importada mais que o texto original. Importar nunca apaga dados existentes.
