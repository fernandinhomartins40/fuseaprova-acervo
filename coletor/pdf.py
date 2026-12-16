"""Leitura de PDF com PyMuPDF: texto em ordem de leitura (cadernos), texto em layout (gabaritos) e OCR.

OCR: se a prova é escaneada (página quase sem texto), cada página vira PNG a 300 dpi e passa pelo
`tesseract` com o idioma `por` (pacotes tesseract-ocr e tesseract-ocr-por no Actions).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile

import pymupdf


class ErroPdf(Exception):
    pass


def abrir(caminho) -> pymupdf.Document:
    try:
        doc = pymupdf.open(caminho)
    except Exception as e:  # noqa: BLE001 - PyMuPDF levanta vários tipos
        raise ErroPdf(f'PDF ilegível ({e})') from e
    if doc.needs_pass:
        raise ErroPdf('PDF protegido por senha')
    if doc.page_count == 0:
        raise ErroPdf('PDF sem páginas')
    return doc


def _linhas_justificadas(pagina) -> dict:
    """{número do bloco: texto} quando o PDF justificado (FURB, AMEOSC) entrega cada palavra como uma linha:
    junta as da mesma altura. Vazio nos PDFs comuns, que seguem com o texto do próprio PyMuPDF."""
    blocos, juntas, total = {}, 0, 0
    for b in pagina.get_text('dict')['blocks']:
        linhas, y = [], None
        for l in b.get('lines', []):
            t = ''.join(s['text'] for s in l['spans']).strip()
            if not t:
                continue
            total += 1
            meio = (l['bbox'][1] + l['bbox'][3]) / 2
            if linhas and abs(meio - y) <= 2:
                linhas[-1] += ' ' + t
                juntas += 1
            else:
                linhas.append(t)
            y = meio
        blocos[b['number']] = '\n'.join(linhas)
    return blocos if juntas > total * 0.3 else {}


def _ordem_de_leitura(pagina) -> str:
    """Blocos de texto em ordem: em página de duas colunas, a esquerda inteira antes da direita."""
    largura = pagina.rect.width
    meio = largura / 2
    blocos = [b for b in pagina.get_text('blocks') if b[6] == 0 and b[4].strip()]
    justificadas = _linhas_justificadas(pagina)
    if justificadas:
        blocos = [(*b[:4], justificadas.get(b[5]) or b[4], *b[5:]) for b in blocos]
    esquerda = [b for b in blocos if b[2] <= meio + largura * 0.02]
    direita = [b for b in blocos if b[0] >= meio - largura * 0.02]
    duas_colunas = len(esquerda) >= 3 and len(direita) >= 3
    def coluna(b):
        if not duas_colunas:
            return 0
        if b[0] >= meio - largura * 0.02:
            return 1
        return 0
    if duas_colunas:
        # Blocos que cruzam o meio (cabeçalho, títulos) ficam na posição vertical deles, antes das colunas.
        largos = [b for b in blocos if b[0] < meio - largura * 0.02 and b[2] > meio + largura * 0.02]
        topo = min((b[1] for b in blocos if b not in largos), default=0)
        cab = [b for b in largos if b[1] <= topo]
        resto = [b for b in blocos if b not in cab]
        ordenados = sorted(cab, key=lambda b: b[1]) + sorted(resto, key=lambda b: (coluna(b), b[1], b[0]))
    else:
        ordenados = sorted(blocos, key=lambda b: (round(b[1], 0), b[0]))
    return '\n'.join(b[4].rstrip('\n') for b in ordenados)


def _linhas_layout(pagina) -> str:
    """Reconstrói linhas com as colunas alinhadas (como `pdftotext -layout`), a partir das palavras."""
    palavras = pagina.get_text('words')
    if not palavras:
        return ''
    alturas = sorted(w[3] - w[1] for w in palavras)
    tol = max(2.0, alturas[len(alturas) // 2] * 0.5)
    linhas: list[list] = []
    for w in sorted(palavras, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if linhas and abs(linhas[-1][0] - y) <= tol:
            linhas[-1][1].append(w)
        else:
            linhas.append([y, [w]])
    largura_char = max(3.0, sum((w[2] - w[0]) / max(1, len(w[4])) for w in palavras) / len(palavras))
    saida = []
    for _, ws in linhas:
        txt = ''
        for w in sorted(ws, key=lambda w: w[0]):
            col = int(w[0] / largura_char)
            if txt and col <= len(txt):
                col = len(txt) + 1
            txt = txt.ljust(col) + w[4]
        saida.append(txt.rstrip())
    return '\n'.join(saida)


def tem_tesseract() -> bool:
    return shutil.which('tesseract') is not None


def _ocr_pagina(pagina, idioma='por') -> str:
    pix = pagina.get_pixmap(dpi=300)
    with tempfile.TemporaryDirectory() as tmp:
        img = f'{tmp}/p.png'
        pix.save(img)
        r = subprocess.run(['tesseract', img, 'stdout', '-l', idioma, '--psm', '4'],
                           capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise ErroPdf(f'tesseract falhou: {r.stderr.strip()[:200]}')
        return r.stdout


def precisa_ocr(doc) -> bool:
    """Escaneada: mais da metade das páginas com menos de 40 caracteres de texto."""
    vazias = sum(1 for p in doc if len(p.get_text('text').strip()) < 40)
    return vazias > doc.page_count / 2


# "fi nalidade", "refl exão": a ligadura fi/fl da fonte sai com um espaço. Palavra em português não
# termina em fi/fl, então "fi " + minúscula é sempre o defeito ("wi-fi" fica, pelo hífen).
_LIGADURA = re.compile(r'(?<![-\w])([^\W\d_]*(?:fi|fl|ff)) (?=[a-zà-ÿ])')


def ligaduras(t: str) -> str:
    t = t.translate({0xFB00: 'ff', 0xFB01: 'fi', 0xFB02: 'fl', 0xFB03: 'ffi', 0xFB04: 'ffl'})
    t = re.sub('\xad[^\\S\n]*\n[^\\S\n]*(?=[a-zà-ÿ])', '', t)  # hífen invisível na quebra: "comuni\\xad\\ncação"
    return _LIGADURA.sub(r'\1', t)


def texto(caminho, layout: bool = False, permitir_ocr: bool = True) -> tuple[str, bool]:
    """(texto com as páginas separadas por \\f, usou_ocr)."""
    doc = abrir(caminho)
    try:
        if precisa_ocr(doc):
            if not permitir_ocr:
                raise ErroPdf('prova escaneada (sem texto) e OCR desligado')
            if not tem_tesseract():
                raise ErroPdf('prova escaneada (sem texto) e o tesseract não está instalado')
            return '\f'.join(_ocr_pagina(p) for p in doc), True
        f = _linhas_layout if layout else _ordem_de_leitura
        return ligaduras('\f'.join(f(p) for p in doc)), False
    finally:
        doc.close()


def sobreposto(caminho, paginas: int = 4, limite: float = 0.005) -> bool:
    """PDF que desenha a mesma letra duas vezes no mesmo lugar (ex.: "Microsoft Print to PDF" parte as palavras
    em pedaços que se sobrepõem): o texto sai como "accabou", "Se tu m me amas". Medido em 13/12/2026:
    cadernos assim ficam acima de 1,3% de letras repetidas; os bons, abaixo de 0,2%."""
    doc = abrir(caminho)
    dup = tot = 0
    try:
        for pagina in list(doc)[1:paginas + 1] or list(doc)[:1]:
            vistos = set()
            for b in pagina.get_text('rawdict')['blocks']:
                for linha in b.get('lines', []):
                    for s in linha['spans']:
                        for c in s['chars']:
                            if not c['c'].strip():
                                continue
                            tot += 1
                            x, y = round(c['origin'][0]), round(c['origin'][1])
                            if any((c['c'], x + dx, y + dy) in vistos for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                                dup += 1
                            vistos.add((c['c'], x, y))
    finally:
        doc.close()
    return tot > 200 and dup / tot > limite
