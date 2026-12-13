"""Provas no modelo Cebraspe, lidas pela posição das linhas na página. Dois formatos, e quem diz qual é
o gabarito: "Item 1 2 3..." = certo/errado; "Questão 1 2 3..." = múltipla escolha (A a E).

- Certo/errado: o app guarda cada item como questão de 2 alternativas, A) Certo e B) Errado (D63 do app);
  C -> A, E -> B, X -> anulada. O número do item fica na margem e o texto do item, recuado; o comando
  ("... julgue os itens a seguir.") e os textos de apoio voltam à margem.
- Múltipla escolha: "Questão N", enunciado na margem, letras A a E na margem e continuação recuada.

Na dúvida (numeração ou letras que não fecham), a prova é recusada (ErroCebraspe): nada é adivinhado.
"""
import re

import pymupdf

from pdf import ligaduras
from texto import limpar_espacos

CERTO, ERRADO = 'Certo', 'Errado'
RE_JULGUE = re.compile(r'\bjulgu?e\b|\bjulgue-se\b', re.I)
RE_TEXTO_ID = re.compile(r'\btexto\s+([A-Z0-9]{1,6}[A-Z]\d[A-Z0-9-]*)', re.I)
RE_FIGURA = re.compile(r'\b(figura|imagem|gr[áa]fico|tabela(?!-verdade)|planilha mostrada|ilustra)', re.I)


RE_INSTRUCAO = re.compile(r'vinculado ao comando|Folha de Respostas|campo designado com o c[óo]digo', re.I)


class ErroCebraspe(Exception):
    pass


def gabarito(texto_layout: str):
    """(tipo, {n: resposta}) das linhas "Item|Questão ..." / "Gabarito ..."; None se não é este modelo."""
    linhas = [l for l in texto_layout.splitlines() if l.strip()]
    resp, tipos = {}, set()
    for l, g in zip(linhas, linhas[1:]):
        m = re.match(r'^\s*(Item|Quest[ãa]o)\s+(\d.*)$', l)
        if not m or not re.match(r'^\s*Gabarito\s', g):
            continue
        tipos.add('item' if m.group(1) == 'Item' else 'questao')
        for n, c in zip(m.group(2).split(), g.split()[1:]):
            if n.isdigit() and n != '0' and c != '0':
                if int(n) in resp:
                    raise ErroCebraspe(f'gabarito com o número {n} repetido (mais de uma prova no arquivo)')
                resp[int(n)] = c
    if not resp:
        return None
    if len(tipos) > 1:
        raise ErroCebraspe('gabarito mistura "Item" e "Questão"')
    tipo = tipos.pop()
    validas = 'CEX' if tipo == 'item' else 'ABCDEX'
    estranhas = sorted({c for c in resp.values() if c not in validas or len(c) != 1})
    if estranhas:
        raise ErroCebraspe(f'gabarito com respostas desconhecidas: {estranhas[:5]}')
    trad = {'C': 'A', 'E': 'B'} if tipo == 'item' else {c: c for c in 'ABCDE'}
    return tipo, {n: {'letra': trad.get(c), 'anulada': c == 'X', 'alterada': False, 'bruto': c} for n, c in resp.items()}


def _linhas(caminho) -> list:
    """[(coluna, x0, y0, y1, texto)] na ordem de leitura, juntando pedaços da mesma linha."""
    saida = []
    with pymupdf.open(caminho) as doc:
        for pn, pag in enumerate(doc):
            meio = pag.rect.width / 2
            brutas = []
            for b in pag.get_text('dict')['blocks']:
                for ln in b.get('lines', []):
                    t = ''.join(s['text'] for s in ln['spans'])
                    if t.strip():
                        x0, y0, _, y1 = ln['bbox']
                        brutas.append([0 if x0 < meio else 1, x0, y0, y1, t])
            brutas.sort(key=lambda r: (r[0], r[2]))
            grupos = []  # pedaços na mesma altura (±2.5) da mesma coluna, da esquerda para a direita
            for r in brutas:
                if grupos and grupos[-1][0][0] == r[0] and abs(grupos[-1][0][2] - r[2]) < 2.5:
                    grupos[-1].append(r)
                else:
                    grupos.append([r])
            juntas = []
            for g in grupos:
                g.sort(key=lambda r: r[1])
                juntas.append((g[0][0], g[0][1], min(r[2] for r in g), max(r[3] for r in g),
                               ' '.join(r[4].strip() for r in g)))
            for c, x0, y0, y1, t in juntas:
                t = limpar_espacos(ligaduras(t))
                if y0 < 42 or re.fullmatch(r'(?i)espa[çc]o livre|p[áa]gina \d+.*|--.*--|rascunho|bloco [ivx]+', t):
                    continue  # cabeçalho, rodapé e numeração de página
                saida.append((pn * 2 + c, x0, y0, y1, t))
    return saida


def _saltos(linhas: list) -> list:
    """Para cada linha, se há um salto de bloco antes dela. A referência é o espaço típico da própria
    coluna: o Cebraspe estica o entrelinhas para preencher a página."""
    vaos = {}
    for a, b in zip(linhas, linhas[1:]):
        if a[0] == b[0]:
            vaos.setdefault(b[0], []).append(b[2] - a[3])
    tipico = {c: sorted(v)[len(v) // 2] for c, v in vaos.items()}
    return [False] + [a[0] == b[0] and b[2] - a[3] > tipico[b[0]] + 4.5 for a, b in zip(linhas, linhas[1:])]


def _paragrafos(linhas: list) -> list:
    """Agrupa linhas de contexto em parágrafos por salto vertical."""
    paras, atual = [], []
    for l, salto in zip(linhas, _saltos(linhas)):
        if salto and atual:
            paras.append(' '.join(atual))
            atual = []
        atual.append(l[4])
    if atual:
        paras.append(' '.join(atual))
    return paras


def _comando(contexto: list) -> tuple[list, str]:
    """(apoio, comando): o comando é o trecho final do contexto a partir da frase que tem "julgue"."""
    texto = [l[4] for l in contexto]
    k = max((i for i, t in enumerate(texto) if RE_JULGUE.search(t)), default=None)
    if k is None:
        # Sem "julgue" ("Nessa situação hipotética,"): o último parágrafo é o comando.
        paras = _paragrafos(contexto)
        return paras[:-1], (paras[-1] if paras else '')
    # recua até o começo da frase: linha que começa com maiúscula depois de linha que termina frase
    i = k
    while i > 0 and not (re.match(r'^[A-ZÀ-Ý“"(]', texto[i]) and re.search(r'[.:;)”"]\s*$', texto[i - 1])):
        i -= 1
    return _paragrafos(contexto[:i]), ' '.join(texto[i:])


def caderno(caminho, tipo: str, numeros) -> list:
    """Questões (formato do extrator) dos `numeros` do gabarito, na ordem."""
    return (_certo_errado if tipo == 'item' else _multipla)(caminho, numeros)


def _certo_errado(caminho, numeros) -> list:
    esperados = sorted(numeros)
    linhas = _linhas(caminho)
    if not linhas:
        raise ErroCebraspe('caderno sem texto')
    # A capa traz instruções numeradas (1, 2, 3...): os itens só começam no primeiro texto ou comando.
    j = next((i for i, l in enumerate(linhas) if RE_JULGUE.search(l[4])), None)
    if j is None:
        raise ErroCebraspe('caderno sem comando "julgue"')
    t = max((i for i, l in enumerate(linhas[:j]) if re.match(r'^\s*Texto\s+[A-Z0-9]', l[4])), default=None)
    linhas = linhas[t if t is not None else next(i for i, l in enumerate(linhas) if l[0] == linhas[j][0]):]
    margem = {}
    for col, x0, *_ in linhas:
        margem[col] = min(margem.get(col, x0), x0)
    # recuo do texto do item = margem + o deslocamento mais comum da linha seguinte a "N texto"
    desl = [round(b[1] - margem[b[0]]) for a, b in zip(linhas, linhas[1:])
            if a[0] == b[0] and a[1] <= margem[a[0]] + 4 and re.match(r'^\d{1,3}\s', a[4]) and b[1] > margem[b[0]] + 4]
    recuo = max(set(desl), key=desl.count) if desl else 18
    itens, contexto, atual = [], [], None
    saltos = _saltos(linhas)
    apoios: dict = {}  # código do texto ("CB1A1") -> texto
    apoio_vivo, comando, tabela = None, '', False
    pos = 0
    for ln, salto in zip(linhas, saltos):
        col, x0, _, _, t = ln
        na_margem = x0 <= margem[col] + 4
        prox = esperados[pos] if pos < len(esperados) else None
        m = re.match(r'^(\d{1,3})\s+(\S.*)$', t) if na_margem else None
        if m and prox is not None and int(m.group(1)) == prox:
            if contexto:
                paras, comando = _comando(contexto)
                paras = [p for p in paras if not RE_INSTRUCAO.search(p)]  # instruções gerais da prova
                curtas = sum(len(l[4]) < 25 for l in contexto) >= 4  # rótulos de gráfico ou células de tabela
                tabela = curtas or (tabela and not paras)
                if paras:
                    apoio_vivo = '\n\n'.join(paras)
                    for p in paras:
                        if c := re.match(r'^\s*Texto\s+([A-Z0-9-]+)\b', p):
                            apoios[c.group(1).upper()] = apoio_vivo
                ref = RE_TEXTO_ID.search(comando)
                if ref and ref.group(1).upper() in apoios:
                    apoio_vivo = apoios[ref.group(1).upper()]
                elif not paras:
                    apoio_vivo = None
                contexto = []
            atual = {'numero': prox, 'linhas': [m.group(2)], 'comando': comando, 'apoio': apoio_vivo, 'tabela': tabela}
            itens.append(atual)
            pos += 1
        elif atual is not None and not contexto and abs(x0 - margem[col] - recuo) < 3 and not salto:
            atual['linhas'].append(t)  # continuação do item (recuada e sem salto)
        else:
            contexto.append(ln)
    if [i['numero'] for i in itens] != esperados:
        faltam = [n for n in esperados if n not in {i['numero'] for i in itens}]
        raise ErroCebraspe(f'itens do caderno não batem com o gabarito (faltam {faltam[:8]})')
    questoes = []
    for it in itens:
        corpo = ' '.join(it['linhas'])
        enunciado = f"{it['comando']}\n\n{corpo}".strip() if it['comando'] else corpo
        avisos = []
        if it['tabela'] or RE_FIGURA.search(enunciado) or (it['apoio'] and RE_FIGURA.search(it['apoio'][-400:])):
            avisos.append('pode depender de figura ou tabela: confira com o PDF')
        questoes.append({'numero': it['numero'], 'textoApoio': it['apoio'], 'enunciado': enunciado,
                         'alternativas': [{'letra': 'A', 'texto': CERTO}, {'letra': 'B', 'texto': ERRADO}],
                         'avisos': avisos})
    return questoes


RE_FAIXA = re.compile(r'quest[õo]es\s+(?:de\s+)?(?:n[úu]meros?\s+)?(\d{1,3})\s*(?:a|e|at[ée]|-|–)\s*(\d{1,3})', re.I)
RE_ENUMERA = re.compile(r'^(?:I{1,3}|IV|VI{0,3}|IX|X|•|–|-|[①-⑩])\s')


def _alternativas(linhas: list, margem: float):
    """(linhas do enunciado, {letra: texto}, resto) ou None. Só vale a sequência A..E inteira na margem, em
    que toda outra linha é continuação recuada: "A respeito de..." no enunciado não vira alternativa."""
    na_margem = [l[1] <= margem + 4 for l in linhas]
    saltos = _saltos(linhas)
    for i, l in enumerate(linhas):
        if not na_margem[i] or not re.match(r'^A\s+\S', l[4]):
            continue
        alts, letra, fim = {'A': [l[4][1:].strip()]}, 'A', len(linhas)
        for k in range(i + 1, len(linhas)):
            x = linhas[k]
            prox = chr(ord(letra) + 1)
            if na_margem[k] and letra != 'E' and re.match(rf'^{prox}\s+\S', x[4]):
                letra = prox
                alts[letra] = [x[4][1:].strip()]
            elif not na_margem[k] and not saltos[k] and (letra != 'E' or x[1] - margem < 25):
                alts[letra].append(x[4])
            elif letra == 'E':
                fim = k
                break
            else:
                alts = None
                break
        if alts and letra == 'E':
            return linhas[:i], {a: ' '.join(t) for a, t in alts.items()}, linhas[fim:]
    return None


def _corpo(linhas: list) -> str:
    """Enunciado com quebra onde há salto vertical ou item enumerado (I, II, •)."""
    saida = ''
    for (_, _, _, _, t), salto in zip(linhas, _saltos(linhas)):
        saida += ('\n\n' if salto else '\n' if RE_ENUMERA.match(t) else ' ' if saida else '') + t
    return saida.strip()


def _multipla(caminho, numeros) -> list:
    esperados = sorted(numeros)
    linhas = _linhas(caminho)
    margem = {}
    for col, x0, *_ in linhas:
        margem[col] = min(margem.get(col, x0), x0)
    cab = [(i, int(m.group(1))) for i, l in enumerate(linhas)
           if (m := re.match(r'^Quest[ãa]o\s+(\d{1,3})\b\s*(?:<[^>]*>)?$', l[4]))]
    if [n for _, n in cab] != esperados:
        raise ErroCebraspe(f'questões do caderno não batem com o gabarito ({len(cab)} x {len(esperados)})')
    apoios, faixa, questoes = {}, None, []

    def guardar(contexto):
        """Textos soltos entre questões: guarda pelo código ("Texto CG1A1") e devolve o apoio."""
        paras = [p for p in _paragrafos(contexto) if not RE_INSTRUCAO.search(p)]
        texto, atual = '\n\n'.join(paras), None
        for p in paras:
            if c := re.match(r'^\s*Texto\s+([A-Z0-9-]+)\b', p):
                atual = c.group(1).upper()
                apoios[atual] = p
            elif atual:
                apoios[atual] += '\n\n' + p
        return texto or None

    # antes da 1ª questão, só vale o que vem a partir do primeiro "Texto ..." (o resto é capa)
    t0 = next((i for i, l in enumerate(linhas[:cab[0][0]]) if re.match(r'^Texto\s+[A-Z0-9]', l[4])), None)
    solto = guardar(linhas[t0:cab[0][0]]) if t0 is not None else None
    for k, (i, n) in enumerate(cab):
        fim = cab[k + 1][0] if k + 1 < len(cab) else len(linhas)
        lido = _alternativas(linhas[i + 1:fim], margem[linhas[i][0]])
        if lido is None:  # a coluna pode mudar no meio da questão: tenta com a margem de cada linha
            bloco = [(c, x - margem[c], y, z, t) for c, x, y, z, t in linhas[i + 1:fim]]
            lido = _alternativas(bloco, 0)
        if lido is None:  # ex.: as alternativas são gráficos; só esta questão fica de fora
            questoes.append({'numero': n, 'textoApoio': None, 'enunciado': _corpo(linhas[i + 1:fim]), 'alternativas': [], 'avisos': []})
            solto = None
            continue
        corpo, alts, resto = lido
        enunciado, avisos = _corpo(corpo), []
        ref = RE_TEXTO_ID.search(enunciado)
        if ref and ref.group(1).upper() in apoios:
            apoio = apoios[ref.group(1).upper()]
        elif faixa and faixa[0] <= n <= faixa[1]:
            apoio = faixa[2]
        else:
            apoio = solto
            if solto:
                avisos.append('texto de apoio sem indicação das questões; confira')
        if solto and (f := RE_FAIXA.search(solto)):
            faixa = (int(f.group(1)), int(f.group(2)), solto)
        if RE_FIGURA.search(enunciado):
            avisos.append('pode depender de figura ou tabela: confira com o PDF')
        questoes.append({'numero': n, 'textoApoio': apoio, 'enunciado': enunciado,
                         'alternativas': [{'letra': a, 'texto': limpar_espacos(t)} for a, t in alts.items()], 'avisos': avisos})
        solto = guardar(resto)
    return questoes
