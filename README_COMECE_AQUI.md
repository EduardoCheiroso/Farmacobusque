# Como usar estes arquivos

## 1. Preparar a pasta (uma vez)
1. Crie a pasta do projeto, por exemplo `~/farmaco-app`.
2. Extraia este zip dentro dela. Os arquivos .md e o `build_windows.bat` ficam na raiz.
3. No terminal, dentro da pasta: `git init` (Git só local, sem GitHub).
4. Abra a pasta no Antigravity (e, se quiser, no PyCharm).

## 2. Fluxo de cada etapa
1. Abra `PROMPTS.md` e copie o prompt da etapa (já inclui o cabeçalho).
2. Cole no agente indicado (Gemini ou DeepSeek).
3. Quando terminar, rode os testes que ele indicar e confira o resultado.
4. Só então: `git add -A && git commit -m "etapa N"`.
5. Marque a etapa em `TASKS.md`. Passe para a próxima.

Se a IA estragar algo: `git checkout .` volta ao último commit.

## 3. Backup (no lugar do GitHub)
Copie a pasta inteira (sem `.venv`) para um pendrive ou nuvem após cada etapa concluída.

## 4. Gerar o .exe para Windows
O PyInstaller só gera programa de Windows dentro do Windows. Os bancos (`data/*.db`) são gerados no Linux e copiados.
1. Copie a pasta do projeto (sem `.venv`) para um computador com Windows e Python 3.11+ instalado (marque "Add Python to PATH").
2. Dê dois cliques em `build_windows.bat`.
3. O programa sai em `dist\EnciclopediaMedicamentos\`. Teste lá mesmo.
4. Compacte essa pasta em .zip e envie aos colegas. Eles extraem e abrem o .exe. Sem instalador.

Aviso aos colegas: como o .exe não é assinado, o Windows pode mostrar "O Windows protegeu seu PC". Clique em "Mais informações" e depois "Executar assim mesmo". Alguns antivírus reclamam de programas feitos com PyInstaller sem motivo real.

## 5. Atualizar depois
- Dados da ANVISA: o próprio programa atualiza pelo botão "Atualizar".
- Conteúdo novo (bulas, artigos): gere um `conteudo.db` novo no Linux e envie o arquivo (ou um zip novo).
- Os dados dos colegas (biblioteca.db, notas.db, correcoes.db) ficam em `%APPDATA%\EnciclopediaMedicamentos`, fora da pasta do programa, então trocar a pasta não apaga nada.

## 6. Backup dos dados de cada pessoa
O programa não tem conta, login nem senha. Na primeira abertura ele cria sozinho os arquivos `biblioteca.db`, `notas.db` e `correcoes.db` e já funciona. Para backup: Configurações, "Fazer backup" (ou copie os arquivos `.db` da pasta `%APPDATA%\EnciclopediaMedicamentos`). Para voltar: "Restaurar backup".

## 7. Gerar a versão para Linux
No Linux (Debian/Ubuntu ou derivados), na pasta do projeto, depois de instalar as bibliotecas do Qt (`sudo apt install libxcb-cursor0 libegl1 libgl1 libxkbcommon-x11-0`): `./build_linux.sh`. Saem `dist/EnciclopediaMedicamentos` e `EnciclopediaMedicamentos-linux.tar.gz`.

Quem usa Linux extrai o .tar.gz, abre a pasta e executa `EnciclopediaMedicamentos`. Pode precisar de `sudo apt install libxcb-cursor0`.

Importante: o executável só roda em Linux com a mesma versão da biblioteca base (glibc) ou mais nova que a do computador onde foi gerado. Por isso, gere no Linux mais antigo que você pretende atender.

## 8. Compartilhar correções com colegas
Os dados de cada pessoa ficam em arquivos separados: `biblioteca.db` (favoritos e coleções), `notas.db` (notas) e `correcoes.db` (correções). Para ajudar um colega, use "Exportar correções" em Configurações: sai um arquivo .json só com as suas correções, sem favoritos nem notas. O colega usa "Importar correções", vê a lista e aceita tudo, escolhe uma a uma ou ignora. Nunca envie os arquivos .db. Uma coleção também pode ser exportada à parte (.json, sem notas).
