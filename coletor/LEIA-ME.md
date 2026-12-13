# Coletor de provas (Python)

Lê os sites públicos das bancas, guarda o catálogo de certames, baixa cadernos e gabaritos definitivos
para um cache **fora do Git**, extrai as questões e grava lotes em `trabalho/<banca>/` para o Resolvedor.
A especificação completa está em `ESPECIFICACAO.md`.

## Regras que o código garante

- Só páginas públicas: respeita o `robots.txt` (cache por domínio) e espera 2 s entre requisições ao mesmo
  domínio. User-Agent `FuseAprovaColetor/1.0`.
- Captcha, login, desafio anti-robô, HTTP 401/403 ou `robots.txt` que proíbe: a banca vira `bloqueada` em
  `bancas.json`, com `motivo_bloqueio`, e a execução sai com código 3. Nada é contornado.
- Erro de rede do próprio ambiente (proxy, DNS, conexão recusada) **não** marca a banca: sai com código 1.
- QConcursos, TEC, Gran e Estratégia não têm adaptador e não entram. Do PCI só se lê o catálogo, sem baixar PDF.
- Só entra prova com gabarito **definitivo**. Só com preliminar: item `descoberto`, motivo `sem definitivo`.
- O texto das questões nunca é reescrito (só se juntam linhas quebradas pelo PDF). PDFs ficam só no cache.

## Instalar e rodar no computador

```
pip install -r coletor/requirements.txt
python -X utf8 coletor/coletor.py tudo --banca institutomais --limite 5
```

Para OCR de provas escaneadas, instale também o `tesseract` com o idioma `por`.

Comandos (todos com `--banca <slug>` de `bancas.json`):

| Comando | O que faz |
|---|---|
| `catalogar` | lê as páginas da banca, grava `catalogo/<banca>.json` e põe os cadernos novos na `FILA.json` |
| `baixar` | baixa caderno e gabarito definitivo dos itens `descoberto`; confere que o gabarito é mesmo definitivo |
| `extrair` | extrai, valida, pareia com o gabarito, recorta figuras e grava os lotes; item vira `extraido` ou `revisao` |
| `tudo` | as três acima, em ordem, e uma linha no `CUSTO.md` |
| `pci` | catálogo da banca no PCI Concursos (`catalogo/pci/<banca>.json`), para saber que provas existem |

Opções: `--limite N` (cadernos por execução), `--minutos M` (tempo máximo, padrão 45 ou `COLETOR_MINUTOS`),
`--paginas N` (só `pci`), `--raiz` (pasta do acervo; padrão: a pasta acima de `coletor/`).
Cache dos PDFs: `COLETOR_CACHE_DIR`, ou `cache-pdfs/` na raiz (está no `.gitignore`).

Códigos de saída: `0` terminou (itens com problema ficam em `revisao` com o motivo), `1` erro de rede do
ambiente ou erro inesperado, `2` uso errado ou banca inexistente, `3` banca bloqueada.
Toda execução termina com uma linha `Resumo <banca>: …`.

Rodar de novo é seguro: o catálogo e a fila são mesclados por id, o PDF já baixado vem do cache pelo
sha256, e uma questão que já está em algum lote só ganha mais uma ocorrência.

## Como rodar no Actions

O workflow `.github/workflows/coleta.yml` deste repositório (mantido por outra sessão) já faz tudo.
Ele só liga quando existem `coletor/LEIA-ME.md`, `coletor/coletor.py` e `coletor/requirements.txt`.

O que ele roda, em `ubuntu-latest`, com Python 3.12:

```
sudo apt-get update -q && sudo apt-get install -y -q tesseract-ocr tesseract-ocr-por
pip install -r coletor/requirements.txt
export COLETOR_CACHE_DIR="$GITHUB_WORKSPACE/../cache-pdfs"
python -X utf8 coletor/coletor.py tudo --banca <slug>
```

Depois faz commit de `catalogo/`, `FILA.json`, `trabalho/`, `figuras/`, `CUSTO.md` e `bancas.json` na `main`.
Os PDFs ficam só no cache do Actions (`actions/cache`), nunca no Git.

Agendado (todo dia às 3h de Brasília), ele roda só as bancas com `verificado: true` e sem `bloqueada`.
**Para ligar uma banca nova, rode uma vez à mão:** em Actions › "Coleta de provas" › *Run workflow*,
preencha `banca` com o slug (por exemplo `institutomais`). Se o site abrir, o próprio coletor grava
`verificado: true`, `robots_permite`, `publica_caderno` e `publica_gabarito_definitivo`, e a banca passa a
entrar na coleta diária. Se bloquear, ela fica `bloqueada` com o motivo.

Notas para o dono criadas no Actions vão também para `catalogo/_para-o-dono.md`, porque o workflow não
faz commit do `PARA-O-DONO.md`.

## Arquivos

| Arquivo | Papel |
|---|---|
| `coletor.py` | CLI e as etapas (catalogar, baixar, extrair) |
| `rede.py` | cliente HTTP: robots.txt, 2 s por domínio, detecção de bloqueio, nova tentativa com espera |
| `bancas/<slug>.py` | adaptador de uma banca; sem arquivo próprio, usa `bancas/generico.py` com o campo `coleta` |
| `pci.py` | catálogo do PCI (sem baixar PDF) |
| `classificar.py` | tipo do documento pelo título do link (edital, caderno, gabarito preliminar/definitivo, recursos) |
| `pdf.py` | texto do PDF (ordem de leitura, layout para gabarito) e OCR |
| `extrair.py` | caderno → questões, e a validação |
| `gabarito.py` | gabarito → respostas por cargo (anuladas e alteradas) |
| `parear.py` | escolhe o bloco do gabarito do caderno e compara com o preliminar |
| `figuras.py` | recorta as imagens das questões em `figuras/<banca>/` |
| `lotes.py` | grava `trabalho/<banca>/lote-NNN.json` sem duplicar |
| `acervo.py` | leitura e gravação de `bancas.json`, catálogo, `FILA.json`, `PARA-O-DONO.md` e `CUSTO.md` |

## Saídas

- `catalogo/<banca>.json`: `{"banca", "certames": [{id, nome, orgao, uf, ano, urlPagina, documentos[{tipo, titulo, url, cargo}]}]}`.
- `FILA.json`: um item por caderno (`id, banca, certame, orgao, cargo, ano, urlCaderno, urlGabarito, estado,
  sha256Caderno, sha256Gabarito, motivo, atualizadoEm`), estados `descoberto → baixado → extraido`, ou
  `revisao`/`descartado` com o motivo.
- `trabalho/<banca>/lote-NNN.json`: até 40 questões, no formato da tabela "Layout" de
  `ferramentas/COMO-RESOLVER.md`: `provas{url:{cargo,ano,orgao}}` e `questoes[]` com `numero` (posição no
  lote, o `n` do enriquecido), `chave` (hash usado na deduplicação), `cargos`, `textoApoio`, `enunciado`,
  `alternativas[{letra,texto}]`, `gabaritoOficial` (`null` se anulada), `anulada`, `conflito` (a mesma questão
  com gabaritos diferentes em provas diferentes), `avisos`, `ocorrencias[{url,numero,gabarito,anulada,cargo,certame}]`
  e, quando houve recorte, `figuras`.

Um caderno que falha na validação (alternativas fora de 4 a 5, número de questões diferente do gabarito,
enunciado vazio, alternativa repetida, letra do gabarito fora das alternativas, pareamento duvidoso,
definitivo que contradiz o preliminar sem retificação publicada) vai para `revisao` com o motivo e não gera
lote. Prova de certo/errado (estilo Cebraspe) também vai para `revisao`: ainda não há extrator para ela.

## Como criar um adaptador novo

1. Se o site tem uma página com a lista de certames e uma página por certame com os PDFs, nem precisa de
   código: em `bancas.json`, ponha na banca
   ```json
   "coleta": {"listas": ["https://site/concursos/encerrados"], "padrao_certame": "/concurso/(\\d+)"}
   ```
   (`padrao_certame` é uma regex aplicada ao caminho do link; o 1º grupo vira o id do certame).
   Opcionais: `hosts` e `max_certames`.
2. Se o site precisa de regra própria, crie `bancas/<slug>.py` com
   `catalogar(cliente, banca, log=print, raiz=None) -> list[certame]`. Use sempre o `cliente` recebido
   (ele cuida de robots, espera e bloqueio). Veja `bancas/institutomais.py`.
3. Provas que a banca não publica mais (etapa 5): achada a página pública do concurso no site da prefeitura,
   da câmara ou no diário oficial, acrescente em `coleta.paginas_extras`
   `[{"url": "https://...", "certame": "<id do certame no catálogo>"}]`. Os PDFs dessa página entram no
   certame (o caderno, por exemplo, pareia com o gabarito definitivo publicado pela banca). Vale para
   qualquer banca, com ou sem adaptador próprio.
4. Escreva um teste em `testes/` com a página salva como fixture. Quando a lista ou o certame vem sem
   nada, o coletor guarda até 3 páginas reais em `catalogo/_amostras/<banca>/` para virar fixture.
5. `python -m pytest -q coletor/testes`.
