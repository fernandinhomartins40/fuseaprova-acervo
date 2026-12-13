# Prompt para o Duet: coletor de provas em Python

Cole o texto abaixo no Duet. Ele é independente desta conversa.

---

Você vai construir e rodar, no seu próprio computador, um **coletor de provas de concursos em Python**. Ele alimenta o acervo do Fuse Aprova. Escreva tudo em português do Brasil. Trabalhe sozinho e registre as decisões por escrito.

## Repositórios (os dois são públicos)

- `https://github.com/fernandinhomartins40/fuseaprova-acervo`: aqui ficam o coletor e os dados. Crie o coletor em `coletor/`.
- `https://github.com/fernandinhomartins40/fuseaprova`: só para consulta. Leia `docs/PLANO-EXPANSAO.md` (seção 3.1, com as ondas de bancas) e `packages/crawler/src/` (o coletor da FAU em TypeScript, que é o modelo).

Antes de começar, leia no acervo: `README.md`, `bancas.json`, `FILA.json`, `ferramentas/COMO-RESOLVER.md` (formato de saída) e `PARA-O-DONO.md`.

## O que já foi testado (12/12/2026)

| Fonte | Situação | Como usar |
|---|---|---|
| **PCI Concursos** | As páginas de listagem estão liberadas. O robots.txt proíbe `/*.pdf`, e o download exige um captcha (Cloudflare Turnstile) | Use **só como catálogo**: banca, órgão, cargo e ano de cada prova. **Não** baixe PDF do PCI |
| **Instituto Mais** (institutomais.org.br) | Aberto, sem bloqueio. Os PDFs ficam em `/ckfinder/userfiles/files/...` e há "Gabarito Final e Definitivo" | Bom candidato para o primeiro adaptador |
| **Objetiva** (concursos.objetivas.com.br) | O site carrega e há páginas `/informacoes/<id>/`. Os links de PDF podem depender de JavaScript | Testar com `requests`. Se não achar os links, usar `playwright`, que só renderiza a página e não resolve captcha |
| **Vunesp** | Responde 403 até ao robots.txt | Fora por enquanto. Procurar as provas nos sites das prefeituras |
| **Fundatec** | Responde 202 sem conteúdo, provavelmente um desafio anti-robô | Fora por enquanto, igual à Vunesp |
| **FAU** | Já está feita | Não refaça |

Como funcionou na FAU:
- O catálogo saiu do site da banca (`concursosfau.com.br/novo/concurso/<slug>`).
- Os PDFs saíram de links diretos.
- Cada caderno foi pareado com o gabarito por órgão, número da prova e cargo.

## Regras que não se negociam

1. **Só conteúdo público.**
   - Nada de contornar captcha, login, paywall ou Cloudflare.
   - Respeite o robots.txt, com um cache por domínio.
   - No máximo 1 requisição a cada 2 segundos por domínio.
   - Use um User-Agent identificado: `FuseAprovaColetor/1.0`.
   - Se aparecer um bloqueio, marque a banca como `bloqueada`, com o motivo, em `bancas.json`, e siga para a próxima.
2. **QConcursos, TEC, Gran e Estratégia ficam fora.**
3. **Só entra prova com gabarito DEFINITIVO.** Prova que só tem gabarito preliminar fica `descoberto`, com o motivo `sem definitivo`.
4. **Nunca altere** enunciado, alternativas nem gabarito, e nunca invente questão.
5. **PDFs não vão para o Git.** Guarde-os numa pasta local de cache e grave no repositório só a URL e o sha256.
6. **Nada de segredo** no repositório, porque ele é público.

## O que construir em `coletor/`

```
coletor/
  coletor.py            CLI: catalogar | baixar | extrair | tudo  [--banca X] [--limite N]
  rede.py               cliente HTTP: robots.txt, limite por domínio, detecção de bloqueio, retry com espera
  bancas/<slug>.py      um adaptador por banca: catalogar() devolve certames e documentos
  pci.py                catálogo do PCI, para descobrir provas e cruzar banca com órgão
  extrair.py            PDF para questões (pymupdf/pdfplumber; OCR com tesseract-por se a prova for escaneada)
  gabarito.py           lê o gabarito definitivo (tabela número → letra, anuladas)
  parear.py             junta caderno e gabarito por órgão, cargo e número da prova
  figuras.py            recorta as imagens das questões em PNG (figuras/<banca>/<id>.png)
  testes/               pytest, com páginas e PDFs pequenos salvos como fixture
  requirements.txt
  LEIA-ME.md            como rodar e como criar um adaptador novo
```

### O formato de saída tem que ser exatamente este, porque o Resolvedor depende dele

- `catalogo/<banca>.json`: lista de certames. Cada um tem `id`, `nome`, `orgao`, `uf`, `ano`, `urlPagina` e `documentos[]`. Cada documento tem `tipo`, `titulo`, `url` e `cargo`. O `tipo` é um destes: `edital`, `caderno`, `gabarito_preliminar`, `gabarito_definitivo`, `recursos` ou `outro`.
- `FILA.json`: um item por caderno. Os campos são `id`, `banca`, `certame`, `orgao`, `cargo`, `ano`, `urlCaderno`, `urlGabarito`, `estado`, `sha256Caderno`, `sha256Gabarito`, `motivo` e `atualizadoEm`.
  - O `estado` segue `descoberto → baixado → extraido`, ou vai para `revisao` ou `descartado` com o `motivo`.
  - Isso é o mesmo tipo `ItemFila` de `fuseaprova/packages/crawler/src/bancas/tipos.ts`.
- `trabalho/<banca>/lote-NNN.json`: até 40 questões por lote, no formato da tabela "Layout" de `ferramentas/COMO-RESOLVER.md`. Isso inclui `provas{url:{cargo,ano,orgao}}`, e cada questão traz `numero`, `textoApoio`, `enunciado`, `alternativas[{letra,texto}]`, `gabaritoOficial`, `anulada`, `conflito`, `avisos` e `ocorrencias`.
- **Deduplicação:** gere um hash do enunciado mais as alternativas, normalizados (minúsculas, sem acento, sem espaços extras). Se a questão já existe, acrescente em `ocorrencias` em vez de duplicar.

### Validação da extração (sem ela, o lote não sai)

- Cada questão tem de 4 a 5 alternativas (Cebraspe usa certo/errado: trate à parte).
- O número de questões extraídas é igual ao número de questões no gabarito.
- Nenhum enunciado vazio, e nenhuma alternativa repetida.
- Questão que depende de figura e não teve a figura recortada leva um aviso em `avisos`.
- Se o caderno falhar na validação, ele vai para `revisao` com o motivo, e não gera lote.

## Ordem de trabalho

1. Faça `rede.py` e `pci.py` e rode o catálogo do PCI para as bancas das ondas 1 e 2 do plano. Com isso você descobre quais provas existem e de qual órgão.
2. Para cada banca de `bancas.json` com `prioridade` 1, teste o site:
   - Se abre e publica cadernos e gabaritos, faça o adaptador e atualize `bancas.json` com `verificado:true`, `url_encerrados`, `robots_permite` e `publica_gabarito_definitivo`.
   - Se está bloqueada, marque como `bloqueada` e siga.
3. Comece pelo **Instituto Mais**, que está comprovadamente aberto. Leve um certame inteiro até `extraido` e confira 3 questões à mão contra o PDF.
4. Depois disso, rode em lote: `python coletor/coletor.py tudo --banca <slug>`, uma banca por vez, seguindo as ondas.
5. Para provas que a banca não publica mais, procure no site da prefeitura ou da câmara (página do concurso) e no diário oficial do município.
6. Ao fim de cada banca:
   - faça commit no acervo, no estilo `feat(coletor): banca X — N cadernos, M questões extraídas`, e dê push;
   - acrescente uma linha em `CUSTO.md` com data, banca, cadernos e questões.

## Quando parar e perguntar

Anote em `PARA-O-DONO.md` e siga para o próximo item, sem travar, quando aparecer:
- banca que exige login;
- PDF protegido;
- dúvida jurídica;
- gabarito definitivo que contradiz o preliminar sem uma retificação publicada.
