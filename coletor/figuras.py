"""Recorta as imagens das questões em PNG: figuras/<banca>/<id-do-caderno>-q<NN>[-k].png.

Como acha a questão de cada imagem: percorre as páginas na ordem de leitura (coluna da esquerda,
depois a da direita), marca onde começa cada questão ("01.", "QUESTÃO 01"…) e dá a imagem à última
questão que começou antes dela. Logotipos repetidos em várias páginas e imagens minúsculas são ignorados.
O recorte é só uma cópia para quem resolve conferir; o texto da questão nunca muda por causa dele.
"""
from __future__ import annotations

import pathlib
import re
from collections import Counter

import pymupdf

from extrair import match_questao
from texto import slug

AREA_MINIMA = 2500  # pt² (≈ 1,8 cm × 1,8 cm)
DPI = 150


def _inicios(doc, numeros: set) -> list:
    """[(pagina, coluna, y, numero)] em ordem, seguindo a numeração 1, 2, 3…"""
    achados, esperado = [], min(numeros) if numeros else 1
    for pno, pagina in enumerate(doc):
        meio = pagina.rect.width / 2
        linhas = []
        for b in pagina.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                txt = ''.join(s['text'] for s in l['spans']).strip()
                if txt:
                    x0, y0 = l['bbox'][0], l['bbox'][1]
                    linhas.append((1 if x0 >= meio else 0, y0, txt))
        for col, y, txt in sorted(linhas):
            q = match_questao(txt)
            if q and q['numero'] == esperado and q['numero'] in numeros:
                achados.append((pno, col, y, q['numero']))
                esperado += 1
    return achados


def _fim_da_prova(doc, inicios) -> int:
    """Página da última alternativa: depois dela vêm contracapa e propaganda (FEPESE), que não são da questão."""
    com_alternativa = [pno for pno, pagina in enumerate(doc) if pno >= inicios[-1][0]
                       and re.search(r'(?m)^\s*\(?[A-Ea-e][).]\s', pagina.get_text())]
    return max(com_alternativa, default=len(doc))


def _dono(pos, inicios):
    """Última questão que começou antes da posição (página, coluna, y)."""
    dono = None
    for ini in inicios:
        if ini[:3] <= pos:
            dono = ini[3]
        else:
            break
    return dono


def recortar(caminho_pdf, raiz, banca: str, id_caderno: str, numeros: set) -> dict:
    """{numero: [caminhos relativos à raiz]} das figuras recortadas."""
    doc = pymupdf.open(caminho_pdf)
    try:
        inicios = _inicios(doc, numeros)
        if not inicios:
            return {}
        imagens, fim = [], _fim_da_prova(doc, inicios)
        for pno, pagina in enumerate(doc):
            if pno > fim:
                break
            meio = pagina.rect.width / 2
            for info in pagina.get_image_info(xrefs=True):
                r = pymupdf.Rect(info['bbox']) & pagina.rect
                if r.is_empty or r.get_area() < AREA_MINIMA or r.get_area() > pagina.rect.get_area() * 0.8:
                    continue
                imagens.append((pno, 1 if r.x0 >= meio else 0, r.y0, r, info.get('xref') or 0))
        repetidas = {x for x, n in Counter(i[4] for i in imagens if i[4]).items()
                     if len({i[0] for i in imagens if i[4] == x}) >= 3}
        pasta = pathlib.Path(raiz) / 'figuras' / banca
        saida: dict = {}
        base = slug(id_caderno, 90)
        for pno, col, y, r, xref in sorted(imagens, key=lambda i: i[:3]):
            if xref in repetidas:
                continue
            n = _dono((pno, col, y), inicios)
            if n is None:
                continue
            lista = saida.setdefault(n, [])
            nome = f'{base}-q{n:02d}' + (f'-{len(lista) + 1}' if lista else '') + '.png'
            pasta.mkdir(parents=True, exist_ok=True)
            doc[pno].get_pixmap(clip=r, dpi=DPI).save(pasta / nome)
            lista.append(f'figuras/{banca}/{nome}')
        return saida
    finally:
        doc.close()


def aplicar_avisos(questoes: list, figuras: dict):
    """Liga as figuras às questões e avisa as que citam figura e ficaram sem recorte."""
    for q in questoes:
        fs = figuras.get(q['numero']) or []
        if fs:
            q['figuras'] = fs
        cita = any('cita figura' in a for a in q['avisos'])
        sem_texto = any('alternativa sem texto' in a for a in q['avisos'])
        if (cita or sem_texto) and not fs:
            q['avisos'] = [a for a in q['avisos'] if 'cita figura' not in a]
            q['avisos'].append('depende de figura e a figura não foi recortada')
        elif fs:
            q['avisos'] = [a for a in q['avisos'] if 'cita figura' not in a]
            q['avisos'].append('figura recortada: confira se o recorte está completo')
