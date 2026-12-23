# PROJECT_SPEC — Enciclopédia de Medicamentos: Farmacobusque

Aplicativo desktop (Python, PySide6, SQLite com FTS5) de consulta a medicamentos registrados no Brasil, com informações organizadas, links de origem e data. Uso privado (autor e colegas), distribuição inicial para Windows.

NÃO é: prescrição, diagnóstico, orientação médica, nem chatbot. Nenhuma IA gera conteúdo para o usuário. Não mostra posologia.

## Funcionalidades
- Barra de busca única: princípio ativo, nome comercial, genérico, similar e (etapa 10) condição clínica.
- Fichas de princípio ativo e de produto: classe, mecanismo, indicações, contraindicações, advertências, interações, reações adversas (extraídos automaticamente da bula), com link e data.
- Relações: referência, genéricos, similares; intercambialidade só quando a fonte indicar.
- Literatura: lista de artigos (metadados e link) do PubMed e SciELO.
- Pesquisa por doença com rótulos separados: "Indicação em bula" e "Estudado na literatura".
- Biblioteca pessoal: favoritos, coleções, notas, exportar/importar.
- Edição local: o usuário corrige campos de texto só na própria máquina; o original é preservado.
- Aviso fixo no rodapé: informações automáticas, podem conter erros; conferir o original pelo link.

## Fontes
ANVISA (dados abertos e Bulário Eletrônico), PubMed, SciELO. Toda informação guarda url de origem e data.

## Dois momentos
- CONSTRUÇÃO (computador do desenvolvedor): pipelines leem bulas, PubMed e SciELO e geram conteudo.db. Nunca rodam no app do usuário.
- USO (computador do usuário): o app lê os bancos, busca e atualiza a camada ANVISA pela internet.

## Cinco bancos
- regulatorio.db (ANVISA, atualiza sozinho)
- conteudo.db (bulas extraídas e artigos; muda por novo pacote)
- biblioteca.db (favoritos, coleções, configurações), notas.db (notas) e correcoes.db (correções próprias e importadas): ficam na pasta do usuário e nunca são alterados por atualização

## Distribuição
Pasta gerada pelo PyInstaller (modo pasta), sem instalador. Windows: gerada no Windows pelo build_windows.bat e compactada em .zip. Linux: gerada no Linux pelo build_linux.sh, que cria um .tar.gz.

## Dados do usuário
Sem contas, login ou senha. Na primeira abertura o app cria biblioteca.db, notas.db e correcoes.db sozinho e os usa direto. Backup manual por botão em Configurações ou copiando os arquivos.

## Compartilhamento
O usuário pode exportar só as suas correções (arquivo .json) e importar as de colegas, sem enviar favoritos nem notas. Também pode exportar uma coleção (.json, sem notas).
