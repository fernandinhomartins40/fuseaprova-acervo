"""IADES (iades.com.br/inscricao). Lido em 13/12/2026: robots libera; /inscricao/?v=encerrado e ?v=andamento
listam ~330 processos (ProcessoSeletivo.aspx?id=...); a página de cada um traz os PDFs em
/inscricao/upload/<n>/. Só alguns publicam o caderno ("Prova objetiva aplicada em 17/05."); a maioria
publica só o gabarito, e esses certames ficam de fora (sem caderno não há o que catalogar).

Configuração (`coleta`): max_certames (padrão 20, páginas lidas por execução), ano_minimo (padrão 2021).
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import limpar_espacos

BASE = 'https://iades.com.br/inscricao/'
_RESIDENCIA = re.compile(r'Resid[eê]ncia|Curso de Forma[cç][aã]o', re.I)


def processos_da_lista(html: str) -> list:
    """[(id, nome, ano)] com o ano do fim das inscrições; o mais novo primeiro."""
    sopa = BeautifulSoup(html, 'html.parser')
    achados = {}
    for a in sopa.select('a.anet[href*="ProcessoSeletivo.aspx"]'):
        ident = a['href'].split('id=')[-1]
        h2 = a.find('h2')
        forte = limpar_espacos(a.find('strong').get_text(' ')) if a.find('strong') else ''
        tipo = limpar_espacos(forte.split('Inscri')[0])
        anos = re.findall(r'/(20\d\d)', forte)
        if h2 and ident not in achados:
            achados[ident] = (limpar_espacos(f'{h2.get_text(" ")} - {tipo}' if tipo else h2.get_text(' ')), int(anos[-1]) if anos else None)
    return sorted(((i, n, y) for i, (n, y) in achados.items()), key=lambda t: -(t[2] or 0))


def certame_da_pagina(html: str, url: str, ident: str, nome: str, ano) -> dict:
    c = generico.certame_da_pagina(html, url, f'iades-{ident}')
    orgao, uf, _ = generico.orgao_do_titulo(nome)
    c.update(nome=nome, orgao=orgao, uf=uf, ano=ano)
    docs = []
    for d in c['documentos']:
        if d['tipo'] not in generico.TIPOS_UTEIS:
            continue
        d['titulo'] = limpar_espacos(re.sub(r'^\d\d/\d\d/\d{4}\s*-\s*', '', d['titulo']))
        if d['tipo'] == 'caderno' and not re.match(r'(Provas?|Cadernos?)\b', d['titulo'], re.I):
            continue  # "Comunicado ... da Prova", "Edital ... Prova para registro" não são o caderno
        # "Prova objetiva aplicada em 5/10/2025 - 1ª Série Ensino Médio." -> cargo = o que vem depois do " - ".
        m = re.search(r'\d\s+-\s+(.+?)\.?$', d['titulo'])
        d['cargo'] = ((m.group(1) if m else None) or nome) if d['tipo'] == 'caderno' else None
        docs.append(d)
    c['documentos'] = docs
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta') or {}
    maximo, ano_minimo = int(config.get('max_certames', 20)), int(config.get('ano_minimo', 2021))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    fila = {}
    for v in ('andamento', 'encerrado'):
        for ident, nome, ano in processos_da_lista(cliente.obter_texto(f'{BASE}?v={v}').texto):
            fila.setdefault(ident, (nome, ano))
    certames = []
    for ident, (nome, ano) in fila.items():
        if len(certames) >= maximo:
            break
        if f'iades-{ident}' in prontas or _RESIDENCIA.search(nome) or (ano and ano < ano_minimo):
            continue
        try:
            rp = cliente.obter_texto(f'{BASE}ProcessoSeletivo.aspx?id={ident}')
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'iades: {ident} falhou ({e})')
            continue
        c = certame_da_pagina(rp.texto, rp.url, ident, nome, ano)
        if any(d['tipo'] == 'caderno' for d in c['documentos']):
            certames.append(c)
    log(f'iades: {len(certames)} certames com caderno')
    return certames
