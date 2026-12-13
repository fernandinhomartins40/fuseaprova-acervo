"""Catálogo do PCI Concursos: quais provas existem, de que órgão, cargo e ano.

Só lê as páginas de listagem (`/provas/<organizadora>[/N]`). NUNCA baixa PDF do PCI: o robots.txt
proíbe `/*.pdf` e o download passa por captcha (Cloudflare Turnstile). Saída:
`catalogo/pci/<banca>.json` = {banca, pciSlug, atualizadoEm, paginas, provas[]}.
"""
from __future__ import annotations

import pathlib
import re
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

import acervo
from texto import chave, limpar_espacos, separar_uf, similaridade

BASE = 'https://www.pciconcursos.com.br'
URL_INDICE = BASE + '/provas/'
URL_DOWNLOAD = BASE + '/provas/download/'


def url_da_pagina(pci_slug: str, n: int) -> str:
    if n < 1:
        raise ValueError(f'Página inválida: {n}.')
    base = f'{BASE}/provas/{pci_slug}'
    return base if n == 1 else f'{base}/{n}'


def id_da_url(url: str) -> str:
    m = re.search(r'/provas/download/([^/?#]+)', url or '')
    return unquote(m.group(1)) if m else ''


def parse_lista(html: str) -> dict:
    """Tabela `#lista_provas` (uma linha por prova) e o rodapé "Mostrando página X de Y"."""
    sopa = BeautifulSoup(html, 'html.parser')
    provas, vistos = [], set()
    for tr in sopa.select('#lista_provas tbody tr, table tr.lk_link'):
        tds = tr.find_all('td')
        if len(tds) < 3:
            continue
        link = tds[0].find('a', href=True)
        url = (tr.get('data-url') or (link['href'] if link else '')).strip()
        pid = id_da_url(url)
        if not pid or pid in vistos:
            continue
        vistos.add(pid)
        ano_txt = limpar_espacos(tds[1].get_text())
        orgao_pci = limpar_espacos(tds[2].get_text())
        orgao, uf = separar_uf(orgao_pci)
        provas.append({
            'id': pid,
            'cargo': limpar_espacos((link or tds[0]).get_text()),
            'ano': int(ano_txt) if ano_txt.isdigit() and int(ano_txt) > 1900 else None,
            'orgao': orgao_pci, 'orgaoNome': orgao, 'uf': uf,
            'organizadora': limpar_espacos(tds[3].get_text()) if len(tds) > 3 else '',
            'url': URL_DOWNLOAD + pid,
        })
    info = sopa.select('.provas-info-pagina strong')
    atual = int(info[0].get_text()) if len(info) > 0 and info[0].get_text().strip().isdigit() else None
    total = int(info[1].get_text()) if len(info) > 1 and info[1].get_text().strip().isdigit() else None
    if total is None:
        m = re.search(r'p[áa]gina\s*(\d+)\s*de\s*(\d+)', sopa.get_text(' '), re.I)
        if m:
            atual, total = int(m.group(1)), int(m.group(2))
    return {'provas': provas, 'paginaAtual': atual, 'totalPaginas': total}


def parse_organizadoras(html: str) -> list:
    """Links `/provas/<slug>` (um segmento só) com o nome da organizadora, de qualquer página do PCI."""
    sopa = BeautifulSoup(html, 'html.parser')
    saida, vistos = [], set()
    for a in sopa.find_all('a', href=True):
        caminho = urlsplit(urljoin(BASE, a['href'])).path.rstrip('/')
        m = re.fullmatch(r'/provas/([a-z0-9][a-z0-9-]*)', caminho)
        if not m or m.group(1) in ('download', 'busca', 'cargo', 'orgao') or m.group(1) in vistos:
            continue
        nome = limpar_espacos(a.get('title') or a.get_text())
        nome = re.sub(r'^Provas\s+', '', nome, flags=re.I)
        if not nome:
            continue
        vistos.add(m.group(1))
        saida.append({'slug': m.group(1), 'nome': nome})
    return saida


def achar_slug(banca: dict, organizadoras: list) -> str | None:
    """Slug do PCI para a banca: pelo slug igual, ou pelo nome mais parecido (≥ 0,5)."""
    alvo = {banca['slug'], banca['slug'].replace('instituto', 'instituto-')}
    for o in organizadoras:
        if o['slug'] in alvo:
            return o['slug']
    nomes = [banca['nome'], banca['nome'].split('–')[0], banca['nome'].split('-')[0], banca['slug']]
    melhor, nota = None, 0.0
    for o in organizadoras:
        n = max(similaridade(o['nome'], x) for x in nomes)
        n = max(n, similaridade(o['slug'].replace('-', ' '), banca['slug']))
        if n > nota:
            melhor, nota = o['slug'], n
    return melhor if nota >= 0.5 else None


def caminho_catalogo(raiz, slug: str) -> pathlib.Path:
    return pathlib.Path(raiz) / 'catalogo' / 'pci' / f'{slug}.json'


def catalogar(cliente, raiz, b: dict, max_paginas: int = 30, log=print, organizadoras: list | None = None) -> dict:
    """Lê as páginas da organizadora no PCI e junta ao catálogo salvo.

    Incremental: para quando uma página inteira só traz provas já conhecidas (a lista do PCI vem da
    mais nova para a mais antiga) ou ao chegar em `max_paginas`.
    """
    pci_slug = b.get('pci_slug')
    if not pci_slug:
        if organizadoras is None:
            organizadoras = parse_organizadoras(cliente.obter_texto(URL_INDICE).texto)
        pci_slug = achar_slug(b, organizadoras)
        if not pci_slug:
            raise LookupError(f'Não achei a organizadora "{b["nome"]}" na lista do PCI. Ponha "pci_slug" em bancas.json.')
        acervo.atualizar_banca(raiz, b['slug'], pci_slug=pci_slug)
        log(f'PCI: {b["slug"]} é "{pci_slug}"')
    arq = caminho_catalogo(raiz, b['slug'])
    salvo = acervo.ler_json(arq, {'provas': []})
    conhecidas = {p['id'] for p in salvo['provas']}
    novas, total, lidas = [], None, 0
    for n in range(1, max_paginas + 1):
        if total is not None and n > total:
            break
        pagina = parse_lista(cliente.obter_texto(url_da_pagina(pci_slug, n)).texto)
        lidas += 1
        total = pagina['totalPaginas'] or total
        ineditas = [p for p in pagina['provas'] if p['id'] not in conhecidas]
        for p in ineditas:
            conhecidas.add(p['id'])
            novas.append(p)
        log(f'PCI {pci_slug} página {n}{"/" + str(total) if total else ""}: {len(pagina["provas"])} provas, {len(ineditas)} novas')
        if not pagina['provas'] or (salvo['provas'] and not ineditas):
            break
    provas = novas + salvo['provas']
    acervo.gravar_json(arq, {'banca': b['slug'], 'pciSlug': pci_slug, 'atualizadoEm': acervo.agora(),
                             'totalPaginas': total, 'provas': provas})
    return {'pciSlug': pci_slug, 'paginasLidas': lidas, 'novas': len(novas), 'total': len(provas)}


def orgaos_da_banca(raiz, slug: str) -> list:
    """Órgãos (com UF e anos) em que a banca aplicou provas, pelo catálogo do PCI. Serve para a
    etapa 5 (procurar o caderno no site da prefeitura/câmara)."""
    dados = acervo.ler_json(caminho_catalogo(raiz, slug), {'provas': []})
    por_orgao: dict[str, dict] = {}
    for p in dados['provas']:
        k = chave(p['orgao'])
        o = por_orgao.setdefault(k, {'orgao': p['orgao'], 'uf': p.get('uf'), 'anos': set(), 'provas': 0})
        o['provas'] += 1
        if p.get('ano'):
            o['anos'].add(p['ano'])
    return sorted(({**o, 'anos': sorted(o['anos'])} for o in por_orgao.values()), key=lambda o: -o['provas'])
