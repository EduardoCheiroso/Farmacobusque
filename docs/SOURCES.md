# SOURCES — Investigação das Fontes (Etapa 1)

**Data da verificação:** 2026-12-23  
**Escopo:** Pesquisa empírica das fontes oficiais (ANVISA, PubMed e SciELO), verificação de cabeçalhos HTTP, amostragem real de colunas/campos, limites de uso e termos/direitos autorais. Itens não comprovados diretamente estão marcados como **NÃO CONFIRMADO**.

---

## (a) ANVISA — Dados Abertos de Medicamentos

### Repositório oficial
- **Índice principal:** `https://dados.anvisa.gov.br/dados/` (verificado em 2026-12-23, HTTP 200)
- **Subdiretório de consultas de produtos:** `https://dados.anvisa.gov.br/dados/CONSULTAS/PRODUTOS/` (verificado em 2026-12-23, HTTP 200)
- **Subdiretório de documentos/bulas:** `https://dados.anvisa.gov.br/dados/CONSULTAS/DOCUMENTOS/` (verificado em 2026-12-23, HTTP 200)
- **Portal federal agregador:** `https://dados.gov.br` (metadados institucionais; os arquivos CSV são servidos diretamente de `dados.anvisa.gov.br`).
- **Dicionário de dados disponível no repositório:** `https://dados.anvisa.gov.br/dados/Documentacao_e_Dicionario_de_Dados_MEDICAMENTOS.pdf` (listado no índice em 2026-12-23; conteúdo interno não auditado nesta etapa — detalhes além dos cabeçalhos CSV: **NÃO CONFIRMADO**).

### Arquivos CSV verificados, cabeçalhos HTTP e frequência

Todos os arquivos testados em `dados.anvisa.gov.br` suportam `HTTP/2 200`, `ETag`, `Last-Modified` e `Accept-Ranges: bytes`, viabilizando checagem condicional de atualização (`If-None-Match` / `If-Modified-Since`) no aplicativo.

| Arquivo | URL direta | Tamanho (`Content-Length`) | `Last-Modified` observado | `ETag` observado | Formato / Delimitador / Codificação | Frequência formal |
| :--- | :--- | ---: | :--- | :--- | :--- | :--- |
| Medicamentos (resumo) | `https://dados.anvisa.gov.br/dados/DADOS_ABERTOS_MEDICAMENTOS.csv` | 46.288.205 B (~44,1 MiB) | `Wed, 23 Dec 2026 10:01:35 GMT` | `"2c24d4d-6634a2d132885"` | CSV `;` / ISO-8859-1 | Aparentemente diária (carga observada no próprio dia); SLA formal: **NÃO CONFIRMADO** |
| Consulta de Medicamentos (completo) | `https://dados.anvisa.gov.br/dados/CONSULTAS/PRODUTOS/TA_CONSULTA_MEDICAMENTOS.CSV` | 115.567.030 B (~110,2 MiB) | `Wed, 23 Dec 2026 10:01:39 GMT` | `"6e369b6-6634a2d5150d6"` | CSV `;` / ISO-8859-1 | `DT_CARGA_ETL` = `23/12/2026 07:01:48` (carga diária aparente); SLA formal: **NÃO CONFIRMADO** |
| Bulas por Produto | `https://dados.anvisa.gov.br/dados/CONSULTAS/DOCUMENTOS/TA_CONSULTA_BULA_PRODUTO.CSV` | 1.672.494 B (~1,6 MiB) | `Wed, 23 Dec 2026 10:01:12 GMT` | `"19852e-6634a2bb64d4a"` | CSV `;` / ISO-8859-1 (**sem linha de cabeçalho**) | Carga diária aparente; SLA formal: **NÃO CONFIRMADO** |
| Bulas por Documento | `https://dados.anvisa.gov.br/dados/CONSULTAS/DOCUMENTOS/TA_CONSULTA_BULA_DOCUMENTO.CSV` | 14.630.608 B (~14,0 MiB) | `Wed, 23 Dec 2026 10:01:09 GMT` | `"df3ed0-6634a2b863380"` | CSV `;` / ISO-8859-1 (**sem linha de cabeçalho**) | Carga diária aparente; SLA formal: **NÃO CONFIRMADO** |
| Restrição de Medicamentos | `https://dados.anvisa.gov.br/dados/TA_RESTRICAO_MEDICAMENTO.csv` | 1.892.351 B (~1,8 MiB) | `Wed, 23 Dec 2026 10:01:26 GMT` | `"1cdfff-6634a2c8cb801"` | CSV `;` / ISO-8859-1 | Carga diária aparente; SLA formal: **NÃO CONFIRMADO** |
| Preços CMED (tabela completa) | `https://dados.anvisa.gov.br/dados/TA_PRECO_MEDICAMENTO.csv` | 17.148.070 B (~16,4 MiB) | `Fri, 09 Oct 2026 15:43:03 GMT` | `"105a8a6-65d6a342ad836"` | CSV `;` / **UTF-8 com BOM** | Periodicidade irregular/mensal aparente; SLA formal: **NÃO CONFIRMADO** |
| Preços CMED (simplificado + CAS) | `https://dados.anvisa.gov.br/dados/TA_PRECOS_MEDICAMENTOS.csv` | 10.671.353 B (~10,2 MiB) | `Wed, 23 Dec 2026 10:01:09 GMT` | `"a2d4f9-6634a2b8495e4"` | CSV `;` / ISO-8859-1 | Carga diária aparente; SLA formal: **NÃO CONFIRMADO** |

### Amostras reais e colunas verificadas (ANVISA)

#### 1. `DADOS_ABERTOS_MEDICAMENTOS.csv` (11 colunas)
**Cabeçalho real:**
```text
TIPO_PRODUTO;NOME_PRODUTO;DATA_FINALIZACAO_PROCESSO;CATEGORIA_REGULATORIA;NUMERO_REGISTRO_PRODUTO;DATA_VENCIMENTO_REGISTRO;NUMERO_PROCESSO;CLASSE_TERAPEUTICA;EMPRESA_DETENTORA_REGISTRO;SITUACAO_REGISTRO;PRINCIPIO_ATIVO
```
**Amostra real (3 linhas, obtida em 2026-12-23):**
```csv
"MEDICAMENTO";"AFRIN";"15/12/2014";"Novo";100290190;"102019";"25351303204201430";"DESCONGESTIONANTES NASAIS TOPICOS";"45987013000134 - ORGANON FARMACÊUTICA LTDA.";"Inativo";"cloridrato de oximetazolina"
"MEDICAMENTO";"ALENDRONATO DE SÓDIO";"29/10/2018";"Genérico";104810144;"102028";"25351595445201843";"SUPRESSORES DA REABSORCAO OSSEA";"48113906000149 - 1FARMA INDUSTRIA FARMACEUTICA LTDA";"Ativo";"alendronato de sódio"
"MEDICAMENTO";"COMOV";"08/12/2025";"Similar";104971562;"122035";"25351006938202541";"ANTICONVULSIVANTES";"60665981000118 - UNIÃO QUÍMICA FARMACÊUTICA NACIONAL S/A";"Ativo";"pregabalina"
```

#### 2. `TA_CONSULTA_MEDICAMENTOS.CSV` (45 colunas)
**Cabeçalho real:**
```text
NU_PROCESSO;CO_TIPO_PRODUTO;NO_RAZAO_SOCIAL_EMPRESA;DT_VENCIMENTO_PRODUTO;VENCIMENTO_MES_ANO;NU_CNPJ_EMPRESA;NO_PRODUTO;VENCIMENTO;NU_REGISTRO_PRODUTO;CO_SEQ_PRODUTO;ST_ROTULO;CO_SITUACAO_ASSUNTO_DOC;TP_GRAU;ORDEM;DATA_PUBLICACAO;CO_SEQ_TIPO_CAT_REGULATORIA;DS_TIPO_CATEGORIA_REGULATORIA;DS_REFERENCIA;CO_SEQ_TIPO_PRIORIZACAO;NO_TIPO_PRIORIZACAO;DS_PRODUTO_NOTIFICADO;CO_CATEGORIA_PRODUTO;TIPO_AUTORIZACAO;CO_SEQ_NOTIFICACAO;SINONIMOS;INDICACOES;TP_SITUACAO_APRESENTACAO;DATA_CANCELAMENTO;DT_INICIO_ANALISE;CO_ATC;CO_SUBSTANCIA;CO_TIPO_CAT_REGULATORIA;CO_FORMA_FISICA;CO_RESTRICAO;CO_TARJA;CO_SEQ_APRESENTACAO_PRODUTO;ST_DISPENSA_FRACIONADA;COMPLEMENTO;AUTORIZACAO_MEDICAMENTO;SITUACAO_ASSUNTO;SUBSTANCIAS_MEDICAMENTOS;VALIDADE_SITUACAO;NUMERO_APRESENTACOES;DATA_ULTIMA_ATUALIZACAO;DT_CARGA_ETL
```
**Amostra real (2 linhas, obtida em 2026-12-23):**
```csv
"25351595445201843";1;"1FARMA INDUSTRIA FARMACEUTICA LTDA";;"102028";"48113906000149";"alendronato de sódio";"102028";"104810144";1285105;;29;;8039;"29/10/2018 00:00:00";5;"Genérico";"FOSAMAX";;;;"1104010";"REGISTRADO";;;;"DE";;"18/10/2018 11:32:55";;"23527";5;"79";"530, 536, 542, 543";"2";"1757068, 1757069, 1757070, 1757071, 2378107, 2378108, 2378109, 2378110";"N";;"1004810";;"alendronato de sódio";"Ativo";8;"23/12/2026 00:02:23";"23/12/2026 07:01:48"
"25351759801202088";1;"LABORATÓRIO TEUTO BRASILEIRO S/A";;"122032";"17159229000176";"cetoprofeno";"122032";"103700776";1827484;;29;;42775;"05/12/2022 00:00:00";5;"Genérico";"PROFENID IV";;;;"M01";"REGISTRADO";;;;"DE";;;"M01";"1929";5;"994";"530, 536, 543, 544";"2";"3693066, 3693067, 3693068, 3693069, 3693070";"N";;"1003707";;"cetoprofeno";"Ativo";5;"23/12/2026 00:02:23";"23/12/2026 07:01:48"
```
**Observação relevante:** Diferentemente de `DADOS_ABERTOS_MEDICAMENTOS.csv`, este arquivo traz `DS_REFERENCIA`, `CO_ATC`, `CO_TARJA`, `CO_RESTRICAO`, `CO_FORMA_FISICA`, `CO_SEQ_PRODUTO`, `SINONIMOS`, `INDICACOES` e `DT_CARGA_ETL`.

#### 3. `TA_RESTRICAO_MEDICAMENTO.csv` (9 colunas)
**Cabeçalho real:**
```text
NO_PRODUTO;DS_CATEGORIA_PRODUTO;NO_PRINICIPIO_ATIVO;DS_CONCENTRACAO;DS_DESTINACAO;DS_FORMA_FISICA;DS_RESTRICAO_PRESCRICAO;ST_RESTRITO_HOSPITAL;DS_RESTRICAO_USO
```
**Amostra real (2 linhas, obtida em 2026-12-23):**
```csv
AAS;ANALGESICOS NAO NARCOTICOS;ACIDO ACETILSALICILICO;100,000;;COMPRIMIDO SIMPLES;;Não;Pediátrico
AAS PROTECT;ANTIAGREGANTE PLAQUETARIO;ÁCIDO ACETILSALICÍLICO;112,778;;COMPRIMIDO REVESTIDO;;Não;Adulto
```
*(Nota: o cabeçalho oficial contém o erro de grafia `NO_PRINICIPIO_ATIVO`.)*

#### 4. `TA_PRECOS_MEDICAMENTOS.csv` (16 colunas — inclui número CAS)
**Cabeçalho real:**
```text
NU_CNPJ;NO_RAZAO_SOCIAL;NU_REGISTRO;CO_GGREM;CO_EAN;NO_PRODUTO;DS_APRESENTACAO;DS_CAS;DS_SUBSTANCIA;TP_PRODUTO;TP_LCCT;ST_REST_HOSP;ST_CAP;ST_CONFAZ87;NU_PF0_INTEIRO;NU_PF18_INTEIRO
```
**Amostra real (1 linha, obtida em 2026-12-23):**
```csv
60726692000181;MARJAN INDÚSTRIA E COMÉRCIO LTDA;1015501950021;524801802112410;7896226102634;OSTENAN;10 MG COMP REV CX COM 30;121268-17-5;ALENDRONATO DE SÓDIO TRI-HIDRATADO;4;N;N;N;N;;76,44
```

#### 5. `TA_PRECO_MEDICAMENTO.csv` (68 colunas — tabela CMED completa)
**Cabeçalho real (principais colunas iniciais e finais):**
`SUBSTÂNCIA;CNPJ;LABORATÓRIO;CÓDIGO GGREM;REGISTRO;EAN 1;EAN 2;EAN 3;PRODUTO;APRESENTAÇÃO;CLASSE TERAPÊUTICA;TIPO DE PRODUTO (STATUS DO PRODUTO);REGIME DE PREÇO;[colunas PF ... e PMC ...];RESTRIÇÃO HOSPITALAR;CAP;CONFAZ 87;ICMS 0%;ANÁLISE RECURSAL;LISTA DE CONCESSÃO DE CRÉDITO TRIBUTÁRIO (PIS/COFINS);COMERCIALIZAÇÃO 2025;TARJA;DESTINAÇÃO COMERCIAL`

---

## (b) Bulário Eletrônico — Links de Página/Bula e Data da Bula

### Acesso ao portal web e API de consultas
- **Interface web oficial (SPA):**
  - Portal de Consultas de Medicamentos: `https://consultas.anvisa.gov.br/#/medicamentos/`
  - Bulário Eletrônico: `https://consultas.anvisa.gov.br/#/bulario/q/`
- **Bloqueio de acesso automatizado observado em 2026-12-23:**
  - Requisições HTTP diretas via `curl` para `https://consultas.anvisa.gov.br/`, `https://consultas.anvisa.gov.br/api/consulta/bulario?...` e `https://consultas.anvisa.gov.br/api/consulta/medicamentos/produtos/...` retornaram **HTTP 403 Forbidden** servido pela **Cloudflare** (WAF / desafio anti-bot `Cf-Mitigated: challenge`).
- **Portal oficial de APIs da ANVISA:** `https://api.anvisa.gov.br/` (exige autenticação OAuth2 `Client Credentials` vinculada ao ecossistema Gov.br). Disponibilidade de credenciais para uso privado ou endpoints exatos de download de PDF da bula via API autenticada: **NÃO CONFIRMADO**.

### Montagem de link direto para página/bula de cada produto
- **Deep-link direto para o produto no Bulário Eletrônico** (ex.: passagem de `numeroRegistro`, `nomeProduto` ou `NU_PROCESSO` na rota `#/bulario/q/` ou `#/medicamentos/<NU_PROCESSO>/`): **NÃO CONFIRMADO** (não foi possível validar o comportamento da SPA sem navegador interativo devido ao bloqueio Cloudflare HTTP 403).
- **URL direta para download de PDF da bula** (ex.: via `idBulaPacienteProtegido` / `idBulaProfissionalProtegido`): **NÃO CONFIRMADO** (os CSVs abertos não contêm o hash/ID protegido do arquivo PDF, e o endpoint JSON do bulário retornou HTTP 403).
- **Link mínimo confirmadamente válido para o usuário abrir no navegador:** `https://consultas.anvisa.gov.br/#/bulario/q/` (busca manual pelo nome do produto ou número de registro exibidos no app).

### Disponibilidade da data da bula nos Dados Abertos
**SIM — há datas de publicação/aditamento de bulas nos arquivos abertos de `dados.anvisa.gov.br/dados/CONSULTAS/DOCUMENTOS/`**, porém **ambos os CSVs não possuem linha de cabeçalho** (nomes oficiais das colunas: **NÃO CONFIRMADO**).

#### Amostra real de `TA_CONSULTA_BULA_PRODUTO.CSV` (12 colunas posicionais, sem cabeçalho, 2026-12-23)
```csv
3404988;"DESCON";"178170944";8;"25351584872202100";"61082426000207";"COSMED INDUSTRIA DE COSMETICOS E MEDICAMENTOS S.A.";34865206;"0249742268";"03/13/2026 14:56:22";"3459732026";"12/22/2026 00:00:00"
3549103;"PRAALERGIA";"143810284";8;"25351285381202251";"02814497000107";"CIMED INDUSTRIA S.A";32934586;"1659359244";"12/04/2024 15:59:03";"13433712024";"12/22/2026 00:00:00"
```
Mapeamento observado por cruzamento de formato com `TA_CONSULTA_MEDICAMENTOS.CSV` (nomes oficiais: **NÃO CONFIRMADO**):
1. Código numérico do produto (compatível com `CO_SEQ_PRODUTO`)
2. Nome do produto (`"DESCON"`)
3. Número do registro (`"178170944"`)
4. Código numérico de categoria (ex.: `8`, `4`)
5. Número do processo (`"25351584872202100"`)
6. CNPJ da detentora (`"61082426000207"`)
7. Razão social da detentora
8. Identificador numérico (compatível com coluna 2 de `TA_CONSULTA_BULA_DOCUMENTO.CSV`)
9. Número de expediente (`"0249742268"`)
10. **Data/hora no formato `MM/DD/YYYY HH:MM:SS`** (ex.: `"03/13/2026 14:56:22"` — compatível com data de publicação/inclusão da bula; semântica exata: **NÃO CONFIRMADO**)
11. Identificador numérico/protocolo (ex.: `"3459732026"`)
12. Data de carga (`"12/22/2026 00:00:00"`)

#### Amostra real de `TA_CONSULTA_BULA_DOCUMENTO.CSV` (10 colunas posicionais, sem cabeçalho, 2026-12-23)
```csv
"25351411835201951";32886811;"1609722248";43;"Aditado ao processo";"11/25/2024 15:54:43";"12991872024";"11/25/2024 15:54:43";"11/25/2024 15:54:34";"12/22/2026 00:00:00"
"25351240590202276";32886861;"1609788249";43;"Aditado ao processo";"11/25/2024 16:00:25";"12992492024";"11/25/2024 16:00:25";"11/25/2024 16:00:16";"12/22/2026 00:00:00"
```
Observa-se número de processo (col. 1), identificador (col. 2), expediente (col. 3), situação (`"Aditado ao processo"`, col. 5), três timestamps em `MM/DD/YYYY HH:MM:SS` (cols. 6, 8, 9) e data de carga (col. 10). Nomes oficiais das colunas e distinção entre bula do paciente vs. profissional: **NÃO CONFIRMADO**.

---

## (c) Relação Referência / Genérico / Similar

1. **Em `DADOS_ABERTOS_MEDICAMENTOS.csv`:**
   - Indica a categoria na coluna `CATEGORIA_REGULATORIA` (valores observados na amostra: `"Novo"`, `"Genérico"`, `"Similar"`, além de registros vazios).
   - **NÃO indica** qual é o medicamento de referência vinculado a cada genérico ou similar.
2. **Em `TA_CONSULTA_MEDICAMENTOS.CSV` (verificado em amostra de 64 KB em 2026-12-23):**
   - Indica a categoria em `DS_TIPO_CATEGORIA_REGULATORIA` (valores observados na amostra: `Novo`, `Genérico`, `Similar`, `Biológico`, `Específico`, `Fitoterápico`, `DINAMIZADO`, `BAIXO RISCO`, vazio).
   - **INDICA o nome do medicamento de referência na coluna `DS_REFERENCIA`**, tanto para **Genéricos** quanto para **Similares**:
     - Exemplos reais de **Genéricos** na amostra: `alendronato de sódio` (`104810144`) → `DS_REFERENCIA = "FOSAMAX"`; `captopril` (`113430207`) → `DS_REFERENCIA = "CAPOTEN"`; `cetoprofeno` (`103700776`) → `DS_REFERENCIA = "PROFENID IV"`.
     - Exemplos reais de **Similares** na amostra: `COMOV` (`104971562`, pregabalina) → `DS_REFERENCIA = "LYRICA"`; `DOLO MOFF` (`104971399`, sulfato de morfina pentaidratado) → `DS_REFERENCIA = "DIMORF"`; `IMVECS` (`116370232`, mesilato de imatinibe) → `DS_REFERENCIA = "GLIVEC"`.
   - **Limitações importantes:**
     - `DS_REFERENCIA` traz o **nome textual** do produto de referência, não o número de registro (`NU_REGISTRO_PRODUTO`) nem o `CO_SEQ_PRODUTO` da referência — exigindo casamento por nome/princípio ativo na etapa de importação.
     - Não há coluna booleana explícita confirmada de "similar intercambiável" (RDC 58/2014). Se a presença de `DS_REFERENCIA` em um produto `Similar` garante intercambialidade legal ou apenas indica o comparador de registro: **NÃO CONFIRMADO** (pela regra do projeto, intercambialidade só deve ser exibida quando a fonte indicar explicitamente).
3. **Lista de Medicamentos de Referência (LMR):**
   - Publicada pela ANVISA em `https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/referencia/lista-de-medicamentos-de-referencia` (primariamente em PDF/tabelas institucionais; não há CSV isolado da LMR em `dados.anvisa.gov.br/dados/`).

---

## (d) PubMed (E-utilities) e SciELO

### 1. PubMed — NCBI E-utilities
- **URL base verificada (2026-12-23):** `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/`
- **Endpoints principais:**
  - `esearch.fcgi` (busca por termo, retorna lista de PMIDs em JSON ou XML)
  - `esummary.fcgi` (metadados resumidos em JSON ou XML)
  - `efetch.fcgi` (registro completo em XML, incluindo `<AbstractText>`, `<CopyrightInformation>`, `<AuthorList>`, `<ELocationID EIdType="doi">`, `<MeshHeadingList>`)
  - `epost.fcgi` (envio de lotes de IDs para o Entrez History Server)
- **Limites de taxa e chave de API (documentação oficial NCBI):**
  - **Sem chave de API:** máximo de **3 requisições/segundo** por IP (exceder retorna HTTP 429; abuso pode gerar bloqueio de IP).
  - **Com chave de API (`api_key`):** máximo de **10 requisições/segundo** (chave gratuita via conta My NCBI; limites maiores mediante solicitação ao suporte NCBI).
  - **Boas práticas obrigatórias:** enviar os parâmetros `tool` (nome da ferramenta, sem espaços) e `email` (e-mail de contato); executar cargas grandes fora do horário de pico (fins de semana ou entre 21h e 5h Eastern Time).
- **Observação HTTP:** `HEAD` em `esearch.fcgi` retornou `HTTP/2 405`; usar `GET` ou `POST`.

#### Amostras reais do PubMed (obtidas em 2026-12-23)
- **ESearch** (`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=paracetamol&retmax=3&retmode=json`):
  - Campos principais: `header.{type, version}`, `esearchresult.{count, retmax, retstart, idlist, translationset, querytranslation}`.
  - Resultado real: `count = "39390"`, `idlist = ["43229974", "43229114", "43228420"]`.
- **ESummary** (`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=43229974&retmode=json`):
  - Campos reais do registro `43229974`: `uid`, `pubdate` (`"2026 Dec"`), `epubdate` (`"2026 Dec 21"`), `source` (`"Cureus"`), `fulljournalname`, `title`, `authors` (`name`, `authtype`), `lastauthor`, `volume`, `issue`, `pages`, `lang` (`["eng"]`), `issn`, `essn`, `pubtype`, `articleids` (`pubmed`, `pmc`, `pmcid`, `doi`: `"10.7759/cureus.121551"`), `elocationid`, `attributes` (`["Has Abstract"]`), `sortpubdate`.
- **EFetch XML** (`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=43229974&retmode=xml`):
  - Elementos reais observados: `<PMID>`, `<DateCompleted>`, `<DateRevised>`, `<Journal>/<Title>`, `<ArticleTitle>`, `<ELocationID EIdType="doi">`, `<Abstract>/<AbstractText>`, `<Abstract>/<CopyrightInformation>` (`Copyright © 2026, Ko et al.`), `<AuthorList>/<Author>`.
- **Link público do artigo:** `https://pubmed.ncbi.nlm.nih.gov/<PMID>/` (ex.: `https://pubmed.ncbi.nlm.nih.gov/43229974/`).

### 2. SciELO — Formas de acesso verificadas
Foram testados 4 mecanismos em 2026-12-23:

1. **ArticleMeta API (`https://articlemeta.scielo.org/api/v1/`) — ATIVA (HTTP 200 OK, sem autenticação):**
   - Listagem de identificadores (com filtro por coleção e período):
     `https://articlemeta.scielo.org/api/v1/article/identifiers/?collection=scl&from=2026-01-01&limit=3`
   - Metadados completos de um artigo:
     `https://articlemeta.scielo.org/api/v1/article/?collection=scl&code=S1679-45082025000100414`
   - **Limites de taxa (rate limit):** **NÃO CONFIRMADO** (a resposta não retornou cabeçalhos de quota).
   - **Busca direta por palavra-chave na ArticleMeta API:** **NÃO CONFIRMADO** (os endpoints verificados listam por `collection`/`from`/`until` e recuperam por `code`; busca textual pode exigir indexação local dos metadados coletados ou outra interface).
2. **Busca web (`https://search.scielo.org/?q=paracetamol&format=json&count=2`) — BLOQUEADA (HTTP 403):**
   - Retornou **HTTP 403** com `server: BunnyCDN` e cookies `bunny_shield` (proteção anti-bot). Não utilizável diretamente por scripts HTTP simples.
3. **OAI-PMH (`https://www.scielo.br/oai/scielo-oai.php?verb=Identify`) — INDISPONÍVEL (HTTP 404):**
   - Endpoint clássico retornou **HTTP 404** (e `old.scielo.br` não respondeu). Endpoint OAI-PMH alternativo ativo para SciELO Brasil: **NÃO CONFIRMADO**.
4. **Dump em lote (`https://static.scielo.org/articlemeta/articles.json.zip`) — INATIVO / OBSOLETO:**
   - Retornou `Content-Type: text/html`, `Content-Length: 964`, `Last-Modified: Mon, 27 Jul 2020 16:56:15 GMT` (não é um arquivo ZIP ativo). URL de dump mensal vigente: **NÃO CONFIRMADO**.

#### Amostra real do SciELO ArticleMeta (obtida em 2026-12-23)
- **Endpoint de identificadores** (`collection=scl`, `from=2026-01-01`, `limit=3`):
  - `meta`: `limit`, `offset`, `filter.processing_date`, `total` (`24073` em 2026; `571466` total na coleção `scl`).
  - `objects[]`: `code` (ex.: `"S1679-45082025000100414"`), `collection` (`"scl"`), `processing_date` (`"2026-01-05"`), `doi` (`"10.31744/EINSTEIN_JOURNAL/2025RW1521"`).
- **Endpoint de artigo** (`code=S1679-45082025000100414`):
  - **Chaves de topo reais:** `applicable`, `article`, `citations`, `code`, `code_issue`, `code_title`, `collection`, `created_at`, `document_type`, `doi`, `fulltexts`, `issue`, `processing_date`, `publication_date`, `publication_year`, `sent_wos`, `title`, `updated_at`, `validated_scielo`, `validated_wos`, `version`.
  - **Campos principais (esquema legado ISIS/SciELO dentro de `article` e `title`):**
    - `publication_year`: `2025`, `document_type`: `"review-article"`
    - `fulltexts`: `{"html": {"en": "http://www.scielo.br/scielo.php?script=sci_arttext&pid=S1679-45082025000100414&tlng=en"}, "pdf": {"en": "http://www.scielo.br/pdf/eins/v23/2317-6385-eins-23-eRW1521.pdf"}}`
    - `article.v12` (título): `[{"l": "en", "_": "Optical coherence tomography angiography for the diagnosis of choroidal neovascularization in age-related macular degeneration: a systematic review"}]`
    - `article.v10` (autores + ORCID `k`): `[{"k": "0000-0001-9706-0111", "n": "Tarciana de Souza", "s": "Soares", ...}]`
    - `article.v30` (periódico): `[{"_": "einstein (São Paulo)"}]`
    - `article.v65` (data publicação): `[{"_": "20250000"}]`
    - `article.v237` (DOI): `[{"_": "10.31744/einstein_journal/2025rw1521"}]`
    - `article.v83` (resumo): lista de objetos `{l, a}` com o texto do abstract
    - `article.v85` (palavras-chave): lista de objetos `{k, l}`
    - `title.v541` (licença do periódico): `[{"_": "BY"}]` (CC-BY)

---

## (e) Termos de Uso e Direitos Autorais por Fonte

### 1. ANVISA — Dados Abertos (`dados.anvisa.gov.br`)
- **Base legal:** Lei de Acesso à Informação (Lei nº 12.527/2011) e Política de Dados Abertos do Poder Executivo Federal (Decreto nº 8.777/2016). Os registros administrativos públicos são disponibilizados em formato aberto para reutilização com atribuição de fonte e data.
- **Licença específica declarada arquivo a arquivo no servidor `dados.anvisa.gov.br`:** **NÃO CONFIRMADO** (o diretório `dados/` não exibe arquivo `LICENSE` junto aos CSVs).

### 2. ANVISA — Texto das Bulas (Bulário Eletrônico)
- **Regulação sanitária (RDC nº 47/2009):** A reprodução ou disponibilização de bulas exige fidelidade à última versão aprovada pela ANVISA, citação da fonte (empresa detentora do registro e ANVISA) e indicação da data da consulta.
- **Direitos autorais (Lei nº 9.610/1998):** Embora dados factuais/regulatórios não sejam monopolizáveis, a redação das bulas é de autoria dos laboratórios detentores do registro e pode envolver direitos autorais e de marca. O Decreto nº 8.777/2016 não transfere direitos autorais de terceiros privados.
- **Implicação para o Farmacobusque (uso privado):**
  - Registrar sempre a **URL de origem**, a **empresa detentora** e a **data da consulta/extração**.
  - Manter aviso explícito de que as informações são extraídas automaticamente e que o usuário deve conferir a bula oficial pelo link.
  - Evitar redistribuição pública/comercial do texto integral das bulas sem autorização dos detentores.

### 3. PubMed / NCBI (E-utilities)
- **Termos do NCBI:** O uso da API exige exibição do aviso legal e de direitos autorais do NCBI quando integrado em aplicativos (`https://www.ncbi.nlm.nih.gov/home/about/policies/`).
- **Metadados bibliográficos vs. Resumos (Abstracts):**
  - Metadados bibliográficos (título, autores, periódico, ano, PMID, DOI, link) são amplamente utilizáveis para indexação e referência.
  - **Resumos (`<AbstractText>`):** podem conter material protegido por direitos autorais nos EUA e no exterior pertencente às editoras originais (conforme observado na amostra real: `<CopyrightInformation>Copyright © 2026, Ko et al.</CopyrightInformation>`). O NCBI não concede direito de republicação de resumos protegidos.
- **Implicação para o Farmacobusque:** Armazenar e exibir prioritariamente **metadados bibliográficos + link direto para o PubMed/DOI** (conforme previsto em `PROJECT_SPEC.md`). Se resumos forem usados no pipeline de construção, não redistribuir publicamente texto protegido sem verificar a licença individual do artigo.

### 4. SciELO
- **Licença padrão:** O Programa SciELO adota como padrão o acesso aberto sob licença **Creative Commons Atribuição (CC-BY)** (verificado na amostra real em `title.v541 = "BY"`), que permite uso, reprodução e adaptação com atribuição aos autores e ao periódico.
- **Exceções:** Periódicos ou registros históricos podem adotar variantes (como CC-BY-NC ou outras). Recomenda-se ler e armazenar o campo de licença (`title.v541` ou equivalente nos metadados) junto a cada registro coletado e sempre exibir atribuição completa + link oficial (`fulltexts.html` / DOI).
