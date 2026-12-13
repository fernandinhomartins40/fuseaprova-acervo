"""NC-UFPR, Núcleo de Concursos da UFPR (servicos.nc.ufpr.br/PortalNC). Lido em 13/12/2026: robots libera.
/ConcursosAndamento?ano=AAAA lista os concursos do ano; a página do certame (Concurso?concurso=ID) aponta
para ".../documentos/<id>/provas/definitivo/<id>_provas_definitivo.html" ("Provas e Gabaritos Definitivos"),
uma tabela cargo -> PDF. O PDF definitivo traz o gabarito marcado na própria prova (►b)), então o mesmo
arquivo entra como caderno e como gabarito_definitivo do cargo. Sem página definitiva, vale a provisória
(só caderno). Processos seletivos de vestibular (/ProcessosRealizados) ficam de fora.

Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021).
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import ano_do_texto, limpar_espacos, slug

BASE = 'https://servicos.nc.ufpr.br/PortalNC/'


def anos_da_lista(html: str) -> list:
    return sorted({int(m) for m in re.findall(r'ConcursosAndamento\?ano=(\d{4})', html)}, reverse=True)


def concursos_do_ano(html: str) -> list:
    """[(id, nome)] dos cartões do ano ("CADETE CBMPR - 2024 Edital n.º 01...")."""
    sopa = BeautifulSoup(html, 'html.parser')
    achados = {}
    for a in sopa.find_all('a', href=re.compile(r'^Concurso\?concurso=')):
        ident = a['href'].split('=', 1)[1]
        if ident.upper().startswith('REVALIDA') or ident in achados:
            continue
        cartao = a.find_parent(class_='mu-latest-course-single')
        nome = limpar_espacos(cartao.get_text(' ')) if cartao else ident
        achados[ident] = re.sub(r'\s+(Encerrado|Em andamento|Inscri\w+ abertas)\s*$', '', nome, flags=re.I)
    return list(achados.items())


def provas_da_pagina(html: str, url: str) -> list:
    """Linhas (cargo, edital, url do pdf) da tabela de provas."""
    sopa = BeautifulSoup(html, 'html.parser')
    linhas = []
    for tr in sopa.select('tr'):
        a = tr.find('a', href=re.compile(r'\.pdf$', re.I))
        tds = tr.find_all('td')
        if a and len(tds) >= 2:
            linhas.append((limpar_espacos(tds[0].get_text(' ')), limpar_espacos(tds[1].get_text(' ')), urljoin(url, a['href'])))
    return linhas


def pagina_de_provas(html: str, url: str):
    """(url, definitivo?) da página de provas do certame; a definitiva tem preferência."""
    achados = {}
    for m in re.finditer(r'href="([^"]*/provas/(definitivo|provisorio)/[^"]*\.html)"', html, re.I):
        achados.setdefault(m.group(2).lower(), urljoin(url, m.group(1)))
    if 'definitivo' in achados:
        return achados['definitivo'], True
    return (achados['provisorio'], False) if 'provisorio' in achados else (None, False)


def certame(ident: str, nome: str, url: str, url_provas: str, definitivo: bool, linhas: list) -> dict:
    orgao, uf, ano = generico.orgao_do_titulo(nome)
    docs = []
    for cargo, edital, u in linhas:
        docs.append({'tipo': 'caderno', 'titulo': f'Prova {"e gabarito definitivo" if definitivo else "provisória"} - {cargo} (Edital {edital})',
                     'url': u, 'cargo': cargo})
        if definitivo:  # o gabarito vem marcado dentro do PDF definitivo
            docs.append({'tipo': 'gabarito_definitivo', 'titulo': f'Gabarito definitivo (marcado na prova) - {cargo}', 'url': u, 'cargo': cargo})
    return {'id': f'ncufpr-{slug(ident)}', 'nome': nome, 'orgao': orgao, 'uf': uf or 'PR', 'ano': ano or ano_do_texto(ident),
            'urlPagina': url, 'documentos': docs}


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta') or {}
    maximo, ano_minimo = int(config.get('max_certames', 40)), int(config.get('ano_minimo', 2021))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    anos = anos_da_lista(cliente.obter_texto(BASE + 'ConcursosRealizados').texto)
    certames = []
    for ano in (a for a in anos if a >= ano_minimo):
        for ident, nome in concursos_do_ano(cliente.obter_texto(f'{BASE}ConcursosAndamento?ano={ano}').texto):
            if len(certames) >= maximo:
                return certames
            if f'ncufpr-{slug(ident)}' in prontas:
                continue
            try:
                url = f'{BASE}Concurso?concurso={ident}'
                rp = cliente.obter_texto(url)
                url_provas, definitivo = pagina_de_provas(rp.texto, rp.url)
                if not url_provas:
                    continue
                linhas = provas_da_pagina(cliente.obter_texto(url_provas).texto, url_provas)
            except ErroColeta as e:
                if getattr(e, 'bloqueante', False):
                    raise
                log(f'ncufpr: {ident} falhou ({e})')
                continue
            if linhas:
                certames.append(certame(ident, nome, rp.url, url_provas, definitivo, linhas))
    log(f'ncufpr: {len(certames)} certames com caderno')
    return certames
