"""Adaptador genérico: lê páginas de lista, segue os links de certame e classifica os PDFs.

Configuração (em bancas.json, campo `coleta`, ou passada por um adaptador próprio):
    listas          URLs das páginas que listam os certames (encerrados e em andamento)
    padrao_certame  regex aplicada ao caminho do link; o 1º grupo (se houver) vira o id do certame
    hosts           hosts aceitos para as páginas de certame (padrão: os das listas)
    max_certames    limite de páginas de certame por execução (padrão 300)

Só segue links do mesmo site e só lê páginas públicas, sempre pelo `rede.Cliente`.
"""
from __future__ import annotations

import pathlib
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from classificar import cargo_do_titulo, classificar
from rede import nome_do_arquivo
from texto import ano_do_texto, chave, limpar_espacos, separar_uf, slug

TIPOS_UTEIS = ('caderno', 'gabarito_definitivo', 'gabarito_preliminar')
_PALAVRAS_TIPO = re.compile(r'GABARIT|PROVA|CADERNO|EDITAL|RECURSO|RESULTADO|CONVOCA|RETIFICA|COMUNICADO|ANEXO|HOMOLOGA')
_CABECALHOS = 'h1, h2, h3, h4, h5, h6, th, legend, .titulo, .title, .card-header, .panel-heading, strong, b'


def eh_documento(url: str) -> bool:
    p = urlsplit(url)
    return bool(re.search(r'\.pdf$', p.path, re.I) or re.search(r'/(download|arquivo|baixar)s?/', p.path, re.I))


def _contexto(a) -> str:
    """Texto do cabeçalho mais próximo antes do link (seção "Provas", "Gabaritos"…)."""
    for anterior in a.find_all_previous(re.compile(r'^(h[1-6]|th|legend|strong|b)$'), limit=1):
        return limpar_espacos(anterior.get_text(' '))[:150]
    return ''


def documentos_da_pagina(html: str, url_base: str) -> list:
    """PDFs da página, classificados (tipo, título, url, cargo)."""
    sopa = BeautifulSoup(html, 'html.parser')
    docs, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        href = a['href'].strip()
        if not href or href.startswith(('javascript:', 'mailto:', '#')):
            continue
        url = urljoin(url_base, href)
        if not eh_documento(url) or url in vistos:
            continue
        vistos.add(url)
        titulo = limpar_espacos(a.get('title') or a.get_text(' ')) or nome_do_arquivo(url)
        tipo = classificar(titulo, url)
        cargo = cargo_do_titulo(titulo)
        if tipo == 'outro' and not _PALAVRAS_TIPO.search(chave(titulo)):
            ctx = _contexto(a)
            tipo_ctx = classificar(ctx) if ctx else 'outro'
            if tipo_ctx in TIPOS_UTEIS:
                tipo = tipo_ctx
                cargo = cargo or re.sub(r'\.pdf$', '', titulo, flags=re.I).strip() or None
                titulo = f'{ctx} – {titulo}'
        docs.append({'tipo': tipo, 'titulo': titulo, 'url': url, 'cargo': cargo})
    # O gabarito definitivo mais novo primeiro (retificação depois de recurso costuma ter "retificad").
    docs.sort(key=lambda d: (d['tipo'] != 'gabarito_definitivo', 'RETIFIC' not in chave(d['titulo'])))
    return docs


def titulo_da_pagina(html: str) -> str:
    sopa = BeautifulSoup(html, 'html.parser')
    for sel in ('h1', 'h2', '.titulo-concurso', 'title'):
        el = sopa.select_one(sel)
        if el and limpar_espacos(el.get_text(' ')):
            return limpar_espacos(el.get_text(' '))
    return ''


_ORGAO = re.compile(r'(Prefeitura|Pref\.|C[âa]mara|Munic[íi]pio|Cons[óo]rcio|Instituto|Funda[çc][ãa]o|Autarquia|'
                    r'Servi[çc]o|SAAE|Hospital|Santa Casa|Universidade|Conselho|Companhia|Secretaria|Tribunal|Ag[êe]ncia)', re.I)


def orgao_do_titulo(titulo: str) -> tuple:
    """"Prefeitura Municipal de Itapeva / SP - Concurso Público - Edital nº 01/2026"
    -> ("Prefeitura Municipal de Itapeva", "SP", 2026)."""
    t = limpar_espacos(titulo)
    ano = None
    m = re.search(r'n[º°o.]*\s*\d{1,3}\s*/\s*(20\d\d)', t, re.I)
    ano = int(m.group(1)) if m else ano_do_texto(t)
    partes = [p.strip() for p in re.split(r'\s+[-–]\s+', t) if p.strip()]
    i = next((k for k, p in enumerate(partes) if _ORGAO.search(p)), 0)
    orgao, uf = separar_uf(partes[i] if partes else t)
    if not uf and i + 1 < len(partes) and re.fullmatch(r'[A-Z]{2}', partes[i + 1]):
        uf = partes[i + 1]
    return orgao, uf, ano


def certame_da_pagina(html: str, url: str, id_certame: str) -> dict:
    nome = titulo_da_pagina(html)
    orgao, uf, ano = orgao_do_titulo(nome)
    return {'id': id_certame, 'nome': nome, 'orgao': orgao, 'uf': uf, 'ano': ano, 'urlPagina': url,
            'documentos': documentos_da_pagina(html, url)}


def links_de_certame(html: str, url_base: str, padrao: str, hosts: set) -> list:
    """[(id, url)] dos links que casam com o padrão, na ordem da página, sem repetir."""
    sopa = BeautifulSoup(html, 'html.parser')
    re_padrao = re.compile(padrao, re.I)
    saida, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        url = urljoin(url_base, a['href'].strip()).split('#')[0]
        p = urlsplit(url)
        if p.scheme not in ('http', 'https') or (hosts and p.netloc.lower() not in hosts):
            continue
        m = re_padrao.search(p.path)
        if not m:
            continue
        ident = slug(m.group(1) if m.groups() and m.group(1) else p.path)
        if ident in vistos:
            continue
        vistos.add(ident)
        saida.append((ident, url))
    return saida


def salvar_amostra(raiz, banca: str, nome: str, html: str, maximo: int = 3):
    """Guarda até `maximo` páginas reais em catalogo/_amostras/<banca>/ para criar fixtures."""
    if raiz is None:
        return
    pasta = pathlib.Path(raiz) / 'catalogo' / '_amostras' / banca
    if pasta.exists() and len(list(pasta.glob('*.html'))) >= maximo:
        return
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f'{slug(nome)[:60]}.html').write_text(html[:300_000], encoding='utf-8')


def catalogar_config(cliente, banca: dict, config: dict, log=print, raiz=None, montar=certame_da_pagina) -> list:
    listas = config['listas']
    hosts = set(h.lower() for h in config.get('hosts') or [urlsplit(u).netloc for u in listas])
    maximo = int(config.get('max_certames', 300))
    links, vistos = [], set()
    for url in listas:
        r = cliente.obter_texto(url)
        achados = links_de_certame(r.texto, r.url, config['padrao_certame'], hosts)
        log(f'{banca["slug"]}: {len(achados)} certames em {url}')
        if not achados:
            salvar_amostra(raiz, banca['slug'], 'lista-' + url, r.texto)
        for ident, u in achados:
            if ident not in vistos:
                vistos.add(ident)
                links.append((ident, u))
    certames = []
    for ident, u in links[:maximo]:
        r = cliente.obter_texto(u)
        c = montar(r.texto, r.url, ident)
        if not c['documentos']:
            salvar_amostra(raiz, banca['slug'], 'certame-' + ident, r.texto)
        certames.append(c)
    return paginas_extras(cliente, banca, certames, log)


def paginas_extras(cliente, banca: dict, certames: list, log=print) -> list:
    """Etapa 5: provas que a banca não publica mais, achadas no site do órgão ou no diário oficial.

    Em bancas.json, `coleta.paginas_extras`: [{"url": página pública do concurso, "certame": id (opcional)}].
    Os PDFs da página entram no certame de mesmo id (ou num certame novo, com o id da URL). Só páginas
    públicas e sempre pelo mesmo cliente (robots.txt e 2 s por domínio valem também aqui).
    """
    extras = (banca.get('coleta') or {}).get('paginas_extras') or []
    por_id = {c['id']: c for c in certames}
    for e in extras:
        r = cliente.obter_texto(e['url'])
        docs = documentos_da_pagina(r.texto, r.url)
        ident = slug(e.get('certame') or urlsplit(r.url).netloc + urlsplit(r.url).path)
        alvo = por_id.get(ident)
        if alvo is None:
            alvo = certame_da_pagina(r.texto, r.url, ident)
            por_id[ident] = alvo
            certames.append(alvo)
        else:
            urls = {d['url'] for d in alvo['documentos']}
            alvo['documentos'] += [d for d in docs if d['url'] not in urls]
        log(f'{banca["slug"]}: {len(docs)} documentos na página extra {e["url"]}')
    return certames


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta')
    if config and config.get('paginas_extras') and not config.get('listas'):
        return paginas_extras(cliente, banca, [], log)
    if not config or not config.get('listas') or not config.get('padrao_certame'):
        raise LookupError(f'A banca {banca["slug"]} não tem adaptador nem configuração "coleta" em bancas.json.')
    return catalogar_config(cliente, banca, config, log, raiz)
