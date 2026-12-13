"""Cebraspe — API JSON pública que o próprio site (cebraspe.org.br/concursos, app React) consome.

Lido em 13/12/2026 (sem login, sem token; o www.cebraspe.org.br tem robots.txt "Disallow:" vazio e o
host da API não tem robots.txt, 404 = liberado):
    GET https://apis.cebraspe.org.br/cebraspe/eventos/tipo/concursos
        -> [{faseEvento, eventos: [{eventoURL, eventoNomeAbreviado, eventoAno, ...}]}]  (fases Novos, Inscrições
           Abertas, Em Andamento e Encerrados; 501 eventos, 2014-2026). Concursos grandes como PF 2025 e TCU 2025
           ainda estão em "Em Andamento", por isso a lista completa e não só /fase/encerrado.
    GET https://apis.cebraspe.org.br/cebraspe/eventos/<eventoURL>
        -> arquivosGabarito[{nomeArquivo, descricaoArquivo, isGuid, tipoExtensaoArquivo}]
O arquivo está em https://cdn.cebraspe.org.br/concursos/<eventoURL>/arquivos/<nomeArquivo>
(se isGuid: https://cdn.cebraspe.org.br/<nomeArquivo>). Em arquivosGabarito vêm, por bloco
("Conhecimentos básicos", "Específicos – Cargo N"), "PROVA OBJETIVA – ..." e "GABARITO DEFINITIVO – ...".
Itens "PROVA E GABARITO DEFINITIVO" (um PDF só com os dois) e discursivas são ignorados.

Configuração (`coleta`): max_certames (padrão 400; os mais recentes primeiro), ano_minimo (padrão 2021).
"""
import json
import re

import acervo
from rede import ErroColeta
from texto import chave, limpar_espacos

API = 'https://apis.cebraspe.org.br/cebraspe/eventos'
CDN = 'https://cdn.cebraspe.org.br/'
_BLOCO = re.compile(r'^(PROVA OBJETIVA|GABARITO DEFINITIVO|GABARITO FINAL)\b[\s\-–:]*(.*)$')


def eventos_encerrados(texto: str) -> list:
    """Eventos de todas as fases da resposta, sem repetir o eventoURL, os de ano maior primeiro."""
    grupos = json.loads(texto)
    evs = {e['eventoURL']: e for g in grupos for e in g.get('eventos', []) if e.get('eventoURL')}
    return sorted(evs.values(), key=lambda e: (-(e.get('eventoAno') or 0), e['eventoURL']))


def url_do_arquivo(evento: str, a: dict) -> str:
    nome = a['nomeArquivo']
    return CDN + nome if a.get('isGuid') else f'{CDN}concursos/{evento}/arquivos/{nome}'


def certame_do_evento(ev: dict, detalhe: dict) -> dict:
    docs = []
    for a in detalhe.get('arquivosGabarito') or []:
        if 'pdf' not in (a.get('tipoExtensaoArquivo') or '').lower() and not a['nomeArquivo'].lower().endswith('.pdf'):
            continue
        desc = limpar_espacos(a.get('descricaoArquivo') or '')
        k = chave(desc)
        if 'DISCURSIV' in k or k.startswith('PROVA E GABARITO'):
            continue
        m = _BLOCO.match(k)
        if not m:
            continue
        # cargo = o bloco da descrição ("CONHECIMENTOS BÁSICOS PARA O CARGO 1"), igual no caderno e no gabarito
        cargo = limpar_espacos(re.sub(r'^(PROVA OBJETIVA|GABARITO (DEFINITIVO|FINAL))\s*[\-–:]*\s*', '', desc, flags=re.I))
        tipo = 'caderno' if m.group(1) == 'PROVA OBJETIVA' else 'gabarito_definitivo'
        docs.append({'tipo': tipo, 'titulo': desc, 'url': url_do_arquivo(ev['eventoURL'], a), 'cargo': cargo or None})
    nome = limpar_espacos(ev.get('eventoNomeCompleto') or ev.get('eventoNomeAbreviado') or ev['eventoURL'])
    return {'id': ev['eventoURL'].lower(), 'nome': nome, 'orgao': nome, 'uf': None, 'ano': ev.get('eventoAno'),
            'urlPagina': f"https://www.cebraspe.org.br/concursos/{ev['eventoURL']}", 'documentos': docs,
            'bancaNome': 'Cebraspe'}


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    cfg = banca.get('coleta') or {}
    maximo, ano_min = int(cfg.get('max_certames', 400)), int(cfg.get('ano_minimo', 2021))
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}
    lista = cliente.obter_texto(f'{API}/tipo/concursos', permitir_bloqueio=True)
    evs = [e for e in eventos_encerrados(lista.texto) if (e.get('eventoAno') or 0) >= ano_min]
    log(f'cebraspe: {len(evs)} eventos desde {ano_min}')
    certames = []
    for ev in evs:
        if ev['eventoURL'].lower() in prontas:
            continue
        if len(certames) >= maximo:
            break
        try:
            det = json.loads(cliente.obter_texto(f"{API}/{ev['eventoURL']}", permitir_bloqueio=True).texto)
        except (ErroColeta, ValueError) as e:
            if getattr(e, 'bloqueante', False):
                raise
            continue
        c = certame_do_evento(ev, det)
        if any(d['tipo'] == 'caderno' for d in c['documentos']) and any(d['tipo'] != 'caderno' for d in c['documentos']):
            certames.append(c)
    return certames
