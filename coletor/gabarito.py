"""Leitura do gabarito definitivo (puro), sobre texto em layout (colunas preservadas).

Porte de packages/crawler/src/importacao/gabarito.ts, com dois acréscimos:
- `*` sozinho na linha de letras é questão anulada (Instituto Mais);
- cabeçalho de cargo com código ("101 – Auxiliar de Odontologia") também conta como cargo.

Formatos aceitos:
- bloco por cargo: o nome do cargo numa linha e, abaixo, linhas de números ("01 02 … 10") seguidas
  da linha de letras ("B C … A"); `*X` anulada, `**C` alterada após recurso (legenda lida do PDF);
- pares numa linha ("01-A 02-B", "01) A", "Questão 01: ANULADA").
"""
from __future__ import annotations

import re

from classificar import codigo_do_cargo
from texto import chave, limpar_espacos, similaridade

RE_TOKEN = re.compile(r'^(\*{0,2})(?:([A-E])|X|N|NULA|ANULADA|-|#)$', re.I)
RE_NUMERO = re.compile(r'^\d{1,3}$')
RE_NAO_CARGO = re.compile(
    r'GABARITO|TORNA|PUBLICO|LEGENDA|QUESTAO ANULADA|QUESTAO ALTERADA|PRESIDENTE|PORTARIA|COMISSAO|'
    r'EDITAL|PROCESSO SELETIVO|CONCURSO PUBLICO|PREFEIT|^\d+ DE [A-Z]+ DE \d{4}|COMUNICADO|PONTO ATRIBUIDO|'
    r'CANDIDATOS|DIVULGACAO|PAGINA|QUESTOES|RESULTADO')


def ler_legenda(texto: str) -> dict:
    legenda = {1: 'anulada', 2: 'alterada'}
    for linha in texto.split('\n'):
        m = re.match(r'\s*(\*{1,2})\s*[-=:]?\s*(?:QUEST(?:ÃO|AO|ÕES|OES))?\s*(ANULADA|ALTERADA)', linha, re.I)
        if m:
            legenda[len(m.group(1))] = 'anulada' if m.group(2).upper().startswith('ANUL') else 'alterada'
    return legenda


def interpretar_token(token: str, legenda: dict | None = None) -> dict | None:
    """"B" -> B; "*X", "*", "ANULADA" -> anulada; "**C" -> C alterada (pela legenda)."""
    legenda = legenda or {1: 'anulada', 2: 'alterada'}
    t = token.strip().upper()
    if t in ('*', '**', '***'):
        return {'letra': None, 'anulada': True, 'alterada': False, 'bruto': token.strip()}
    m = RE_TOKEN.match(t)
    if not m:
        return None
    estrelas = len(m.group(1))
    letra = m.group(2)
    marca = legenda.get(estrelas) if estrelas else None
    anulada = not letra or marca == 'anulada'
    return {'letra': letra, 'anulada': anulada, 'alterada': (not anulada) and marca == 'alterada', 'bruto': token.strip()}


def _tokens(linha: str):
    return [(m.group(0), m.start()) for m in re.finditer(r'\S+', linha)]


def linha_de_numeros(linha: str) -> bool:
    ts = linha.split()
    return len(ts) >= 2 and all(RE_NUMERO.match(t) for t in ts)


def linha_de_respostas(linha: str) -> bool:
    ts = linha.split()
    return len(ts) >= 1 and all(RE_TOKEN.match(t.upper()) or t in ('*', '**') for t in ts)


def pares_na_linha(linha: str, legenda: dict):
    re_par = re.compile(r'(?:QUEST[ÃA]O\s*)?(?<!\d)(\d{1,3})\s*[-–.:)=]?\s*(\*{0,2}(?:[A-E]|X|NULA|ANULADA))(?![A-Za-zÀ-ÿ])', re.I)
    pares, resto = [], linha
    for m in re_par.finditer(linha):
        r = interpretar_token(m.group(2), legenda)
        if r:
            pares.append((int(m.group(1)), r))
            resto = resto.replace(m.group(0), ' ', 1)
    if not pares or len(re.sub(r'[\s|;,]', '', resto)) > 3:
        return None
    return pares


def nome_de_cargo(linha: str) -> str | None:
    explicito = re.search(r'\bCARGO\s*:\s*(.+)$', linha, re.I)
    if explicito:
        return limpar_espacos(explicito.group(1)) or None
    t = re.sub(r'^CARGO\s*[:-]?\s*', '', limpar_espacos(linha), flags=re.I)
    if not t or len(t) > 100 or linha_de_numeros(t) or linha_de_respostas(t):
        return None
    k = chave(t)
    if not k or RE_NAO_CARGO.search(k):
        return None
    letras = re.sub(r'[^A-Za-zÀ-ÿ]', '', t)
    if len(letras) < 3:
        return None
    # "101 – Auxiliar de Odontologia": código do cargo seguido do nome (qualquer caixa).
    if re.match(r'\d{2,4}\s*[–\-.]\s*[A-Za-zÀ-ÿ]', t) and len(t.split()) <= 12:
        return t
    maiusculas = len(re.sub(r'[^A-ZÀ-Þ]', '', letras)) / len(letras)
    return t if maiusculas >= 0.6 else None


def normalizar_texto_pdf(texto: str) -> str:
    t = (texto or '').replace('\r\n', '\n').replace('\r', '\n').replace('­', '')
    t = re.sub(r'[    ]', ' ', t)
    for a, b in (('ﬁ', 'fi'), ('ﬂ', 'fl'), ('ﬀ', 'ff'), ('ﬃ', 'ffi'), ('ﬄ', 'ffl'), ('‐', '-'), ('‑', '-'), ('\t', ' ')):
        t = t.replace(a, b)
    return t


def parse_gabarito(texto: str) -> dict:
    """{'gabaritos': [{'cargo', 'codigo', 'respostas': {n: resp}}], 'definitivo', 'preliminar', 'avisos'}."""
    normal = normalizar_texto_pdf(texto)
    legenda = ler_legenda(normal)
    k = chave(normal[:4000])
    preliminar = bool(re.search(r'GABARITOS? (PRELIMINAR|PROVISORIO)', k))
    definitivo = bool(re.search(r'GABARITOS? (DEFINITIVO|OFICIAL|FINAL|POS RECURSO)', k)) and not preliminar
    avisos = []
    if not definitivo:
        avisos.append('O documento é um gabarito PRELIMINAR.' if preliminar
                      else 'O documento não se identifica como gabarito definitivo.')

    linhas = re.split(r'\n|\f', normal)
    gabaritos: list[dict] = []
    estado = {'atual': None, 'ultimo': 0, 'cargo': None}

    def garantir(primeiro: int):
        if estado['atual'] is None or estado['cargo'] is not None or primeiro <= estado['ultimo']:
            cargo = estado['cargo']
            estado['atual'] = {'cargo': cargo, 'codigo': codigo_do_cargo(cargo or ''), 'respostas': {}}
            gabaritos.append(estado['atual'])
            estado['cargo'] = None

    def registrar(n: int, r: dict):
        g = estado['atual']
        if n in g['respostas']:
            avisos.append(f"questão {n} repetida no gabarito{' de ' + g['cargo'] if g['cargo'] else ''}")
        g['respostas'][n] = r
        estado['ultimo'] = n

    i = 0
    while i < len(linhas):
        linha = linhas[i]
        if not linha.strip():
            i += 1
            continue
        if linha_de_numeros(linha):
            j = i + 1
            while j < len(linhas) and not linhas[j].strip():
                j += 1
            if j >= len(linhas) or not linha_de_respostas(linhas[j]):
                i += 1
                continue
            nums, resps = _tokens(linha), _tokens(linhas[j])
            garantir(int(nums[0][0]))
            if len(nums) == len(resps):
                for (n, _), (t, _) in zip(nums, resps):
                    r = interpretar_token(t, legenda)
                    if r:
                        registrar(int(n), r)
            else:
                # Contagens diferentes: casa cada resposta com o número da coluna mais próxima.
                for t, ini in resps:
                    centro = ini + len(t) / 2
                    n = min(nums, key=lambda x: abs(x[1] + len(x[0]) / 2 - centro))
                    r = interpretar_token(t, legenda)
                    if r:
                        registrar(int(n[0]), r)
                faltam = [n for n, _ in nums if int(n) not in estado['atual']['respostas']]
                if faltam:
                    avisos.append(f"sem resposta para as questões {', '.join(faltam)}")
            i = j + 1
            continue
        pares = pares_na_linha(linha, legenda)
        if pares:
            garantir(pares[0][0])
            for n, r in pares:
                registrar(n, r)
            i += 1
            continue
        cargo = nome_de_cargo(linha)
        if cargo:
            estado['cargo'] = cargo
        i += 1

    validos = [g for g in gabaritos if g['respostas']]
    if not validos:
        avisos.append('Nenhuma resposta encontrada no gabarito.')
    return {'gabaritos': validos, 'definitivo': definitivo, 'preliminar': preliminar, 'avisos': avisos}


# ----------------------------------------------------------------- escolha do bloco do cargo

LIGACOES = {'DE', 'DO', 'DA', 'DOS', 'DAS', 'EM', 'NO', 'NA', 'NOS', 'NAS', 'E', 'A', 'O', 'AS', 'OS',
            'H', 'HS', 'HORA', 'HORAS'}


def palavras_do_cargo(nome: str) -> list:
    nome = re.sub(r'^\s*\d{2,4}\s*[–\-.]\s*', '', nome or '')
    return [p for p in chave(re.sub(r'\([^)]*\)', ' ', nome)).split()
            if p not in LIGACOES and not re.fullmatch(r'[IVX]+', p) and not re.search(r'\d', p)]


def distancia_edicao(a: str, b: str, maximo: int = 2) -> int:
    if abs(len(a) - len(b)) > maximo:
        return maximo + 1
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            custo = 0 if a[i - 1] == b[j - 1] else 1
            v = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + custo)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                v = min(v, d[i - 2][j - 2] + 1)
            d[i][j] = v
    return d[len(a)][len(b)]


def palavras_parecidas(a: str, b: str) -> bool:
    if a == b:
        return True
    menor = min(len(a), len(b))
    if menor >= 3 and (a.startswith(b) or b.startswith(a)):
        return True
    if menor < 5 or a[:2] != b[:2] or a[-1] != b[-1]:
        return False
    return distancia_edicao(a, b, 2) <= (2 if max(len(a), len(b)) >= 8 else 1)


def bloco_serve(bloco: str, cargo: str) -> bool:
    pb, pc = palavras_do_cargo(bloco), palavras_do_cargo(cargo)
    if not pc:
        return False
    if ''.join(pc) == ''.join(pb):
        return True
    return all(any(palavras_parecidas(p, b) for b in pb) for p in pc)


def bloco_equivale(bloco: str, cargo: str) -> bool:
    pb, pc = palavras_do_cargo(bloco), palavras_do_cargo(cargo)
    if not pb or not pc:
        return False
    if ''.join(pc) == ''.join(pb):
        return True
    return all(any(palavras_parecidas(p, b) for b in pb) for p in pc) and \
        all(any(palavras_parecidas(p, b) for p in pc) for b in pb)


def _mesmas(a: dict, b: dict) -> bool:
    ra, rb = a['respostas'], b['respostas']
    return len(ra) == len(rb) and all(n in rb and rb[n]['letra'] == r['letra'] and rb[n]['anulada'] == r['anulada']
                                      for n, r in ra.items())


class ErroGabarito(Exception):
    pass


def _decidir(candidatos: list, cargo: str, total: int | None) -> dict:
    melhor = sorted(candidatos, key=lambda g: -similaridade(g['cargo'] or '', cargo))[0]
    if all(_mesmas(g, melhor) for g in candidatos):
        return melhor
    if total:
        do_tamanho = [g for g in candidatos if len(g['respostas']) == total]
        if do_tamanho and all(_mesmas(g, do_tamanho[0]) for g in do_tamanho):
            return do_tamanho[0]
    raise ErroGabarito(f'Mais de um cargo do gabarito serve a "{cargo}" com respostas diferentes: '
                       + '; '.join(g['cargo'] or '?' for g in candidatos))


def escolher_gabarito(r: dict, cargo: str | None = None, total: int | None = None, codigo: str | None = None) -> dict:
    """Bloco do gabarito que serve ao caderno: pelo código do cargo/prova, pelo nome do cargo ou,
    se o gabarito tem um bloco só, esse bloco."""
    gs = r['gabaritos']
    if not gs:
        raise ErroGabarito('O gabarito não tem respostas legíveis.')
    if codigo:
        mesmo = [g for g in gs if g.get('codigo') == codigo]
        if len(mesmo) == 1:
            return mesmo[0]
    if len(gs) == 1:
        unico = gs[0]
        if cargo and unico['cargo'] and chave(unico['cargo']) != chave(cargo) and not bloco_serve(unico['cargo'], cargo):
            raise ErroGabarito(f'O gabarito só tem o cargo "{unico["cargo"]}", que não é "{cargo}".')
        return unico
    nomes = '; '.join(g['cargo'] or '(sem nome)' for g in gs)
    if not cargo:
        raise ErroGabarito(f'O gabarito tem {len(gs)} cargos e o caderno não diz qual é o seu: {nomes}.')
    exato = [g for g in gs if chave(re.sub(r'^\s*\d{2,4}\s*[–\-.]\s*', '', g['cargo'] or '')) == chave(cargo)]
    if exato:
        return _decidir(exato, cargo, total)
    equivalentes = [g for g in gs if g['cargo'] and bloco_equivale(g['cargo'], cargo)]
    if equivalentes:
        return _decidir(equivalentes, cargo, total)
    servem = [g for g in gs if g['cargo'] and bloco_serve(g['cargo'], cargo)]
    if not servem:
        raise ErroGabarito(f'Nenhum cargo do gabarito parece com "{cargo}". Cargos: {nomes}.')
    return _decidir(servem, cargo, total)
