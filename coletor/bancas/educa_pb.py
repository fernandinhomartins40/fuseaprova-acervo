"""EDUCA-PB (educapb.com.br, Paraíba). Lido em 16/12/2026: cada concurso é uma página do WordPress (lista aberta em
/wp-json/wp/v2/pages) com 1 PDF por cargo ("Prova – Motorista", "Prova Enfermeiro") e o "Edital nº 09 – Gabarito Oficial"
(definitivo). Configuração (`coleta`): ano_minimo (padrão 2022), pela data da página.
"""
import json
import re

from bs4 import BeautifulSoup

import acervo
from bancas import generico
from rede import ErroColeta
from texto import limpar_espacos

API = 'https://educapb.com.br/wp-json/wp/v2/pages?per_page=100&_fields=slug,date,link,title'


def cargo_da_prova(titulo: str):
    """'Prova – Agente Comunitário.docx – Agente Comunitário' -> 'Agente Comunitário'; None se não é caderno."""
    m = re.match(r'Prova\b\s*[-–:]?\s*(.+)$', limpar_espacos(titulo), re.I)
    if not m or re.match(r'(de )?(t[íi]tulos?|pr[áa]tica)\b', m.group(1), re.I):
        return None
    return re.split(r'\.docx', m.group(1), flags=re.I)[0].strip(' -–')


def certame_da_pagina(html: str, pagina: dict) -> dict:
    docs = []
    for d in generico.documentos_da_pagina(html, pagina['link']):
        cargo = cargo_da_prova(d['titulo'])
        if cargo:
            docs.append({**d, 'tipo': 'caderno', 'cargo': cargo})
        elif d['tipo'] in ('gabarito_definitivo', 'gabarito_preliminar') and not re.search(r'JULGAMENTO|RECURSO', d['titulo'], re.I):
            docs.append({**d, 'cargo': None})
    nome = BeautifulSoup(pagina['title']['rendered'], 'html.parser').get_text()
    return {'id': f'educa-pb-{pagina["slug"]}', 'nome': nome, 'orgao': re.sub(r'^(?:Concurso|Processo Seletivo)\s*[-–]?\s*(?:d[ae]\s+)?', '', nome, flags=re.I),
            'uf': 'PB', 'ano': int(pagina['date'][:4]), 'urlPagina': pagina['link'], 'documentos': docs}


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    ano_minimo = int((banca.get('coleta') or {}).get('ano_minimo', 2022))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])
               if any(d['tipo'] == 'gabarito_definitivo' for d in c['documentos'])}
    certames = []
    for p in json.loads(cliente.obter_texto(API).texto):
        if int(p['date'][:4]) < ano_minimo or f'educa-pb-{p["slug"]}' in prontas:
            continue
        try:
            c = certame_da_pagina(cliente.obter_texto(p['link']).texto, p)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'educa-pb: {p["slug"]} falhou ({e})')
            continue
        if any(d['tipo'] == 'caderno' for d in c['documentos']):
            certames.append(c)
    log(f'educa-pb: {len(certames)} certames com caderno')
    return certames
