"""Leitura e escrita do acervo: bancas.json, catalogo/<banca>.json, FILA.json, PARA-O-DONO.md, CUSTO.md.

Formato igual ao de packages/crawler/src/bancas (tipos.ts e acervo.ts) no fuseaprova.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
from zoneinfo import ZoneInfo

from texto import limpar_espacos, sem_acentos

FUSO = ZoneInfo('America/Sao_Paulo')
TIPOS_DOCUMENTO = ('edital', 'caderno', 'gabarito_preliminar', 'gabarito_definitivo', 'recursos', 'outro')
ESTADOS = ('descoberto', 'baixado', 'extraido', 'resolvido', 'conferido', 'publicado', 'revisao', 'descartado')
CAMPOS_FILA = ('id', 'banca', 'bancaNome', 'certame', 'orgao', 'cargo', 'ano', 'urlCaderno', 'urlGabarito', 'estado',
               'sha256Caderno', 'sha256Gabarito', 'motivo', 'questoesFora', 'atualizadoEm')


def agora() -> str:
    """Hora atual em São Paulo, ISO 8601 com fuso."""
    return dt.datetime.now(FUSO).replace(microsecond=0).isoformat()


def hoje() -> str:
    return dt.datetime.now(FUSO).date().isoformat()


def raiz_padrao() -> pathlib.Path:
    return pathlib.Path(os.environ.get('ACERVO_DIR') or pathlib.Path(__file__).resolve().parent.parent)


def ler_json(caminho, padrao=None):
    p = pathlib.Path(caminho)
    if not p.exists():
        return padrao
    return json.loads(p.read_text(encoding='utf-8'))


def gravar_json(caminho, dados, indent=2):
    """Grava de forma atômica (arquivo temporário + rename), com fim de linha."""
    p = pathlib.Path(caminho)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + '.tmp')
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=indent) + '\n', encoding='utf-8')
    tmp.replace(p)


# ----------------------------------------------------------------- bancas.json

def ler_bancas(raiz) -> dict:
    return ler_json(pathlib.Path(raiz) / 'bancas.json', {'bancas': []})


def banca(raiz, slug: str) -> dict | None:
    return next((b for b in ler_bancas(raiz)['bancas'] if b['slug'] == slug), None)


def atualizar_banca(raiz, slug: str, **campos):
    """Muda campos de uma banca em bancas.json (só os informados)."""
    p = pathlib.Path(raiz) / 'bancas.json'
    dados = ler_bancas(raiz)
    for b in dados['bancas']:
        if b['slug'] == slug:
            b.update(campos)
            break
    else:
        raise KeyError(f'Banca {slug} não está em bancas.json.')
    gravar_json(p, dados)


# ----------------------------------------------------------------- catálogo

def gravar_catalogo(raiz, slug: str, certames: list):
    gravar_json(pathlib.Path(raiz) / 'catalogo' / f'{slug}.json', {'banca': slug, 'certames': certames})


def ler_catalogo(raiz, slug: str) -> list:
    return ler_json(pathlib.Path(raiz) / 'catalogo' / f'{slug}.json', {'certames': []})['certames']


def mesclar_catalogo(antigos: list, novos: list) -> list:
    """Certames por id; o novo substitui o antigo, mas documentos que sumiram da página ficam."""
    por_id = {c['id']: c for c in antigos}
    for c in novos:
        velho = por_id.get(c['id'])
        if velho:
            urls = {d['url'] for d in c['documentos']}
            c = {**c, 'documentos': c['documentos'] + [d for d in velho['documentos'] if d['url'] not in urls]}
        por_id[c['id']] = c
    return list(por_id.values())


# ----------------------------------------------------------------- FILA.json

def _norm(s: str) -> str:
    return re.sub(r'^-|-$', '', re.sub(r'[^a-z0-9]+', '-', sem_acentos(s or '').lower()))


def chave_item(banca: str, certame: str, cargo: str, url_caderno: str) -> str:
    """Mesma chave do chaveItem() de acervo.ts."""
    sufixo = _norm(url_caderno.split('/')[-1])[-40:] if url_caderno else ''
    return ':'.join(p for p in (banca, _norm(certame), _norm(cargo or 'geral'), sufixo) if p)


def ler_fila(raiz) -> list:
    return ler_json(pathlib.Path(raiz) / 'FILA.json', [])


def gravar_fila(raiz, fila: list):
    gravar_json(pathlib.Path(raiz) / 'FILA.json', fila)


def itens_da_fila(banca: str, certames: list, quando: str) -> list:
    """Um item por caderno.

    Cadernos que só têm gabarito preliminar (ou nenhum) entram na fila
    como `descoberto` com o motivo `sem definitivo` (regra 3 da especificação), para serem revistos
    quando o definitivo sair.
    """
    itens = []
    for c in certames:
        definitivos = [d for d in c['documentos'] if d['tipo'] == 'gabarito_definitivo']
        cadernos = [d for d in c['documentos'] if d['tipo'] == 'caderno']
        for d in cadernos:
            g = escolher_documento_gabarito(d, definitivos)
            item = {
                'id': chave_item(banca, c['id'], d.get('cargo') or '', d['url']),
                'banca': banca, 'certame': c['id'], 'orgao': c.get('orgao') or '',
                'cargo': d.get('cargo') or '', 'ano': c.get('ano'),
                'urlCaderno': d['url'], 'urlGabarito': g['url'] if g else '',
                'estado': 'descoberto', 'atualizadoEm': quando,
            }
            if c.get('bancaNome'):
                item['bancaNome'] = c['bancaNome']
            if not g:
                item['motivo'] = 'sem definitivo'
            itens.append(item)
    return itens


def escolher_documento_gabarito(caderno: dict, definitivos: list) -> dict | None:
    """Gabarito definitivo do caderno: mesmo cargo; ou, se só há um sem cargo, esse (vale para todos)."""
    from texto import chave
    cargo = chave(caderno.get('cargo') or '')
    if cargo:
        mesmo = [g for g in definitivos if chave(g.get('cargo') or '') == cargo]
        if mesmo:
            return mesmo[-1]
    gerais = [g for g in definitivos if not g.get('cargo')]
    # Mais de um gabarito geral (ex.: retificação): o adaptador põe o mais novo primeiro.
    return gerais[0] if gerais else None


def mesclar_fila(atual: list, novos: list, quando: str) -> tuple[list, int]:
    """Junta itens novos sem mexer no estado dos existentes. Um item `descoberto` com motivo
    `sem definitivo` ganha o gabarito quando ele aparece no catálogo."""
    por_id = {i['id']: i for i in atual}
    # O mesmo caderno com outro id (o cargo do catálogo melhorou): é o mesmo item.
    por_url = {(i['banca'], i['urlCaderno']): i for i in atual}
    adicionados = 0
    for n in novos:
        velho = por_id.get(n['id']) or por_url.get((n['banca'], n['urlCaderno']))
        if velho is not None and velho['id'] != n['id'] and velho['estado'] == 'descoberto':
            velho.update({k: n[k] for k in ('cargo', 'orgao', 'ano', 'bancaNome') if n.get(k)})
        if velho is None:
            atual.append(n)
            por_id[n['id']] = n
            adicionados += 1
        elif velho['estado'] == 'descoberto' and velho.get('motivo') == 'sem definitivo' and n.get('urlGabarito'):
            velho['urlGabarito'] = n['urlGabarito']
            velho.pop('motivo', None)
            velho['atualizadoEm'] = quando
    return atual, adicionados


def mudar_estado(item: dict, estado: str, motivo: str | None = None, **campos):
    assert estado in ESTADOS, estado
    item['estado'] = estado
    if motivo:
        item['motivo'] = motivo
    else:
        item.pop('motivo', None)
    item.update(campos)
    item['atualizadoEm'] = agora()


# ----------------------------------------------------------------- PARA-O-DONO.md e CUSTO.md

def anotar_para_o_dono(raiz, titulo: str, texto: str) -> bool:
    """Acrescenta uma seção em PARA-O-DONO.md, sem repetir o mesmo título. Devolve True se escreveu."""
    p = pathlib.Path(raiz) / 'PARA-O-DONO.md'
    atual = p.read_text(encoding='utf-8') if p.exists() else '# Para o dono decidir\n'
    if f'— {titulo}\n' in atual:
        return False
    p.write_text(atual.rstrip('\n') + f'\n\n## {hoje()} — {titulo}\n{limpar_espacos(texto)}\n', encoding='utf-8')
    return True


def anotar_custo_coleta(raiz, banca: str, cadernos: int, questoes: int, obs: str = ''):
    """Linha na tabela "Coleta" do CUSTO.md (data, banca, cadernos e questões). A coleta não usa IA."""
    p = pathlib.Path(raiz) / 'CUSTO.md'
    atual = p.read_text(encoding='utf-8') if p.exists() else '# Custo\n'
    cab = '## Coleta (script, sem IA)\n\n| Data | Banca | Cadernos extraídos | Questões novas | Observação |\n|---|---|---|---|---|\n'
    if '## Coleta (script, sem IA)' not in atual:
        atual = atual.rstrip('\n') + '\n\n' + cab
    linha = f'| {hoje()} | {banca} | {cadernos} | {questoes} | {obs} |\n'
    p.write_text(atual.rstrip('\n') + '\n' + linha, encoding='utf-8')
