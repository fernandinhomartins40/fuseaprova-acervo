"""Grava as questões extraídas em trabalho/<banca>/lote-NNN.json (até 40 por lote), sem duplicar.

Formato (tabela "Layout" de ferramentas/COMO-RESOLVER.md):
    {"lote": "lote-NNN", "provas": {url: {cargo, ano, orgao}},
     "questoes": [{numero, chave, cargos, textoApoio, enunciado, alternativas[{letra,texto}],
                   gabaritoOficial, anulada, conflito, avisos, ocorrencias[{url,numero,gabarito,anulada,cargo,certame}],
                   figuras?}]}
`numero` é a posição no lote (é o `n` do enriquecido); o número na prova fica em cada ocorrência.
Deduplicação: `chave` = sha256 do enunciado + alternativas normalizados (texto.hash_questao). Se a questão
já está em algum lote, a prova nova entra em `ocorrencias` daquele lote em vez de duplicar. Lotes
existentes nunca são reescritos além disso; as questões novas vão sempre para lotes novos.
"""
from __future__ import annotations

import pathlib
import re

from acervo import gravar_json, ler_json
from texto import hash_questao

MAXIMO = 40


def _arquivos(raiz) -> list:
    return sorted((pathlib.Path(raiz) / 'trabalho').glob('*/lote-*.json'))


def indice(raiz) -> dict:
    """{chave: caminho do lote} de todos os lotes do acervo."""
    saida = {}
    for f in _arquivos(raiz):
        for q in (ler_json(f, {}) or {}).get('questoes', []):
            k = q.get('chave') or hash_questao(q['enunciado'], q['alternativas'])
            saida.setdefault(k, f)
    return saida


def proximo_numero(raiz, banca: str) -> int:
    nums = [int(m.group(1)) for f in (pathlib.Path(raiz) / 'trabalho' / banca).glob('lote-*.json')
            if (m := re.match(r'lote-(\d+)\.json$', f.name))]
    return max(nums, default=0) + 1


def _cargos(ocorrencias):
    return sorted({f"{o['cargo']} ({o['certame']})" for o in ocorrencias if o.get('cargo')})


def _conflito(ocorrencias) -> bool:
    return len({(o.get('gabarito'), bool(o.get('anulada'))) for o in ocorrencias}) > 1


def _acrescentar(q, oc):
    if any(o['url'] == oc['url'] and o['numero'] == oc['numero'] for o in q['ocorrencias']):
        return False
    q['ocorrencias'].append(oc)
    q['cargos'] = _cargos(q['ocorrencias'])
    q['conflito'] = _conflito(q['ocorrencias'])
    return True


def gravar(raiz, banca: str, cadernos: list) -> dict:
    """`cadernos`: [{'prova': {url, cargo, ano, orgao, certame}, 'questoes': [{numero, textoApoio, enunciado,
    alternativas, gabarito, anulada, avisos, figuras?}]}]. Devolve {'novas', 'repetidas', 'lotes': [nomes]}."""
    idx = indice(raiz)
    alterados: dict = {}  # caminho -> lote carregado
    novas: dict = {}      # chave -> questão nova (na ordem)
    repetidas = 0
    provas_novas: dict = {}

    def carregar(f):
        if f not in alterados:
            alterados[f] = ler_json(f)
        return alterados[f]

    for cad in cadernos:
        p = cad['prova']
        info = {'cargo': p['cargo'], 'ano': p['ano'], 'orgao': p['orgao'], **({'banca': p['banca']} if p.get('banca') else {})}
        for q in cad['questoes']:
            k = hash_questao(q['enunciado'], q['alternativas'])
            oc = {'url': p['url'], 'numero': q['numero'], 'gabarito': None if q['anulada'] else q['gabarito'],
                  'anulada': bool(q['anulada']), 'cargo': p['cargo'], 'certame': p['certame']}
            if k in novas:
                if _acrescentar(novas[k], oc):
                    repetidas += 1
                    provas_novas[p['url']] = info
                continue
            if k in idx:
                lote = carregar(idx[k])
                alvo = next(x for x in lote['questoes'] if (x.get('chave') or hash_questao(x['enunciado'], x['alternativas'])) == k)
                if _acrescentar(alvo, oc):
                    repetidas += 1
                    lote.setdefault('provas', {})[p['url']] = info
                continue
            novas[k] = {'chave': k, 'cargos': [], 'textoApoio': q.get('textoApoio'), 'enunciado': q['enunciado'],
                        'alternativas': [{'letra': a['letra'], 'texto': a['texto']} for a in q['alternativas']],
                        'gabaritoOficial': oc['gabarito'], 'anulada': oc['anulada'], 'conflito': False,
                        'avisos': list(q.get('avisos') or []), 'ocorrencias': [oc],
                        **({'figuras': q['figuras']} if q.get('figuras') else {})}
            novas[k]['cargos'] = _cargos(novas[k]['ocorrencias'])
            provas_novas[p['url']] = info

    for f, lote in alterados.items():
        gravar_json(f, lote, indent=1)

    # Lotes novos: até 40, sem separar questões seguidas que dividem o mesmo texto de apoio quando dá.
    grupos, atual = [], []
    lista = list(novas.values())
    i = 0
    while i < len(lista):
        j = i + 1
        while j < len(lista) and lista[i]['textoApoio'] and lista[j]['textoApoio'] == lista[i]['textoApoio']:
            j += 1
        bloco = lista[i:j]
        if atual and len(atual) + len(bloco) > MAXIMO:
            grupos.append(atual)
            atual = []
        while len(bloco) > MAXIMO:
            grupos.append(bloco[:MAXIMO])
            bloco = bloco[MAXIMO:]
        atual += bloco
        i = j
    if atual:
        grupos.append(atual)

    nomes = []
    n = proximo_numero(raiz, banca)
    for g in grupos:
        nome = f'lote-{n:03d}'
        urls = {o['url'] for q in g for o in q['ocorrencias']}
        questoes = [{'numero': pos, **q} for pos, q in enumerate(g, 1)]
        for q in questoes:
            q['conflito'] = _conflito(q['ocorrencias'])
        gravar_json(pathlib.Path(raiz) / 'trabalho' / banca / f'{nome}.json',
                    {'lote': nome, 'provas': {u: provas_novas[u] for u in sorted(urls)}, 'questoes': questoes},
                    indent=1)
        nomes.append(nome)
        n += 1
    return {'novas': len(novas), 'repetidas': repetidas, 'lotes': nomes}
