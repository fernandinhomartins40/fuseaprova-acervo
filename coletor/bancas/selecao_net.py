"""Plataforma selecao.net.br (usada pela Selecon). Lido em 13/12/2026: cada banca tem um subdomínio
(<banca>.selecao.net.br) com /index/1/ (em andamento) e /index/3/ (finalizado), paginados por `pg`;
cada certame é /informacoes/<n>/ e traz os PDFs (caderno, gabarito preliminar e DEFINITIVO) em
anexos*.selecao.net.br. O robots.txt libera. Aqui fica só a leitura; `selecon.py` liga a banca.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import ano_do_texto, limpar_espacos


def certames_da_lista(html: str, url_base: str) -> list:
    """[(numero, url, nome)] dos cartões da lista, na ordem da página. Há dois modelos de cartão: o nome
    fica em `.texto_cliente` ou em <strong> dentro do link; "Mais informações" não serve de nome."""
    sopa = BeautifulSoup(html, 'html.parser')
    achados = {}
    for a in sopa.find_all('a', href=True):
        m = re.search(r'/informacoes/(\d+)', a['href'])
        if not m:
            continue
        el = a.select_one('.texto_cliente, strong') or a
        nome = limpar_espacos(el.get_text(' '))
        antigo = achados.get(m.group(1), (None, ''))[1]
        if len(nome) > len(antigo) and not re.search(r'Informa|Quantidade de Vagas', nome, re.I):
            achados[m.group(1)] = (urljoin(url_base, a['href']), nome)
        elif m.group(1) not in achados:
            achados[m.group(1)] = (urljoin(url_base, a['href']), '')
    return [(n, u, nome) for n, (u, nome) in achados.items()]


def certame_da_pagina(html: str, url: str, id_certame: str, nome: str) -> dict:
    c = generico.certame_da_pagina(html, url, id_certame)
    orgao, uf, ano = generico.orgao_do_titulo(nome)
    c.update(nome=nome, orgao=orgao, uf=uf or c['uf'])
    # "Caderno Especial" é encarte do concurso, não prova.
    docs = [d for d in c['documentos'] if d['tipo'] in generico.TIPOS_UTEIS and not re.search(r'Caderno Especial', d['titulo'], re.I)]
    for d in docs:
        # "21/07/2023 - Clique aqui e acesse o Caderno de Questões das Provas Objetivas"
        d['titulo'] = limpar_espacos(re.sub(r'^\d\d/\d\d/\d{4}\s*-\s*Clique aqui e acesse\s+(o|a|os|as)\s+', '', d['titulo'], flags=re.I))
        cargo = d['cargo'] if d['cargo'] and not re.search(r'Clique aqui|\d\d/\d\d/\d{4}', d['cargo']) else None
        d['cargo'] = (cargo or nome) if d['tipo'] == 'caderno' else None
    c['documentos'] = docs
    if not ano:  # sem ano no nome: o do primeiro PDF datado
        datas = [m for d in c['documentos'] if (m := ano_do_texto(d['titulo']))]
        ano = datas[0] if datas else None
    c['ano'] = ano
    return c


def cargo_da_prova(titulo: str):
    """Cargo de "PROVA OBJETIVA - MÉDICO - TIPO 1 - BRANCA 30/11/2026"; None se não é prova ou é tipo 2 em diante."""
    m = re.match(r'PROVA(?:S)? OBJETIVA(?:S)?\s*(?:PARA O CARGO DE|[-–:])\s*(.+?)\s*(?:\d\d/\d\d/\d{4})?$', titulo, re.I)
    if not m:
        return None
    cargo, _, tipo = re.sub(r'\s*[-–]\s*TIPO\s*(\d).*$', r'|\1', m.group(1), flags=re.I).partition('|')
    return cargo if tipo in ('', '1') else None


def montar_prova_objetiva(cliente, html: str, url: str, ident: str, nome: str, log=print) -> dict:
    """Certame com 1 PDF por cargo, de título "PROVA OBJETIVA ..." (Access e GAMA)."""
    c = certame_da_pagina(html, url, ident, nome)
    docs = [d for d in c['documentos'] if d['tipo'] != 'caderno' and not re.search(r'RECURSO', d['titulo'], re.I)]
    for a in BeautifulSoup(html, 'html.parser').find_all('a', href=True):
        titulo, pdf = limpar_espacos(a.get_text(' ')), urljoin(url, a['href'])
        cargo = cargo_da_prova(titulo)
        if cargo and pdf.lower().endswith('.pdf') and 'anexos.cdn.' not in pdf:
            docs.append({'tipo': 'caderno', 'titulo': titulo, 'url': pdf, 'cargo': cargo})
    c['documentos'] = docs
    return c


def catalogar_plataforma(cliente, banca: dict, hosts: list, prefixo: str, log=print, raiz=None, montar=None) -> list:
    config = banca.get('coleta') or {}
    maximo, ano_minimo = int(config.get('max_certames', 40)), int(config.get('ano_minimo', 2021))
    # Deste ano e sem o definitivo: relê, porque ele sai semanas depois da prova.
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])
               if (c.get('ano') or 0) < int(acervo.hoje()[:4]) or any(d['tipo'] == 'gabarito_definitivo' for d in c['documentos'])}
    fila = {}
    for host in hosts:
        for situacao in (1, 2, 3):  # em andamento, homologado, finalizado
            for pg in range(1, 15):
                try:
                    r = cliente.obter_texto(f'https://{host}/index/{situacao}/?&ord=&dir=&pg={pg}&q=&pp=10')
                except ErroColeta as e:
                    if getattr(e, 'bloqueante', False):
                        raise
                    break  # nem todo subdomínio tem as 3 situações
                novos = [t for t in certames_da_lista(r.texto, r.url) if f'{host.split(".")[0]}-{t[0]}' not in fila]
                if not novos:
                    break
                for n, u, nome in novos:
                    fila[f'{host.split(".")[0]}-{n}'] = (u, nome)
    certames = []
    for ident, (u, nome) in sorted(fila.items(), key=lambda kv: -int(kv[0].rsplit('-', 1)[1])):
        if len(certames) >= maximo:
            break
        if ident in prontas:
            continue
        try:
            rp = cliente.obter_texto(u)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'{prefixo}: {ident} falhou ({e})')
            continue
        c = montar(cliente, rp.texto, rp.url, ident, nome, log) if montar else certame_da_pagina(rp.texto, rp.url, ident, nome)
        if any(d['tipo'] == 'caderno' for d in c['documentos']) and not (c['ano'] and c['ano'] < ano_minimo):
            certames.append(c)
    log(f'{prefixo}: {len(certames)} certames com caderno')
    return certames
