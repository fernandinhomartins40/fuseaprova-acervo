"""FGV Conhecimento — conhecimento.fgv.br/concursos (robots.txt libera; sem captcha).

Lido em 13/12/2026: /concursos?page=0..13 lista os certames (2022 a 2026, mais novos primeiro) em
/concursos/<id>. Cada página traz os PDFs em /sites/default/files/concursos/. Só parte dos certames
publica o caderno ("Prova Objetiva – <grupo/cargo>", arquivo ...-tipo-1.pdf) e o gabarito
("Gabarito Oficial Definitivo da Prova Objetiva", PDF único com todos os cargos). Os certames sem
caderno + gabarito ficam fora do catálogo. Provas discursivas e comunicados são ignorados.

Configuração (bancas.json, campo `coleta`): max_paginas (padrão 14), max_certames (padrão 40).
"""
import re

import acervo
from bancas import generico
from rede import ErroColeta
from texto import chave, limpar_espacos

LISTA = 'https://conhecimento.fgv.br/concursos?page={}'
PADRAO = r'^/concursos/([a-z0-9.-]+)$'
_CADERNO = re.compile(r'^PROVA (OBJETIVA|ESCRITA OBJETIVA)\b')
_NAO = re.compile(r'DISCURSIV|CUMPRIMENTO|SESSAO|\bLIMINARES?\b|COMUNICADO|LOCAL|RESULTADO|CONVOCA')


def certame_fgv(html: str, url: str, ident: str) -> dict:
    c = generico.certame_da_pagina(html, url, ident)
    docs = []
    for d in c['documentos']:
        k = chave(d['titulo'])
        if d['tipo'] in ('caderno', 'outro', 'edital') and _CADERNO.match(k) and not _NAO.search(k):
            cargo = limpar_espacos(re.split(r'\s+[–-]\s+', d['titulo'], maxsplit=1)[-1])
            docs.append({**d, 'tipo': 'caderno', 'cargo': cargo})
        elif d['tipo'] in ('gabarito_definitivo', 'gabarito_preliminar') and re.match(r'GABARITO OFICIAL', k) \
                and 'PROVA OBJETIVA' in k and not _NAO.search(k):
            docs.append(d)
    c['documentos'] = docs if any(d['tipo'] == 'caderno' for d in docs) and \
        any(d['tipo'].startswith('gabarito') for d in docs) else []
    c['bancaNome'] = 'FGV'
    m = re.search(r'(\d{2})$', ident) or re.search(r'(20\d\d)', ident)
    if not c.get('ano') and m:
        c['ano'] = int(m.group(1)) + (2000 if len(m.group(1)) == 2 else 0)
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    cfg = banca.get('coleta') or {}
    maximo = int(cfg.get('max_certames', 40))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    certames, vistos = [], set()
    for pag in range(int(cfg.get('max_paginas', 14))):
        try:
            r = cliente.obter_texto(LISTA.format(pag))
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            continue
        achados = generico.links_de_certame(r.texto, r.url, PADRAO, {'conhecimento.fgv.br'})
        log(f'fgv: página {pag}, {len(achados)} certames')
        for ident, u in achados:
            if ident in vistos or ident in prontas or ident == 'nosso-portfolio':
                continue
            vistos.add(ident)
            if len(certames) >= maximo:
                return certames
            try:
                rp = cliente.obter_texto(u)
            except ErroColeta as e:
                if getattr(e, 'bloqueante', False):
                    raise
                continue
            c = certame_fgv(rp.texto, rp.url, ident)
            if c['documentos']:
                certames.append(c)
    return certames
