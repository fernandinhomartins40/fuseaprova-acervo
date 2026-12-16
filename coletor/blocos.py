"""Gabarito de qualquer banca -> blocos (cabeçalho + respostas), e a escolha do bloco do caderno.

Lê os formatos vistos em Vunesp, FCC, FGV, FEPESE, AOCP, IBFC, IDECAN, Fundep, Fundatec, IESES, Quadrix e
Consesp: linha de números sobre linha de letras, pares ("001 - B", "Questão 1: D"), coluna número/letra e
tabela com uma coluna por tipo de prova ("Qst T1 T2 T3 T4").

Regra de ouro: na dúvida, `ErroGabarito` (o item vai para revisão). Um bloco só é escolhido se o nome do
cargo, o código da prova ou as respostas marcadas no próprio caderno o identificam.
"""
from __future__ import annotations

import re
from collections import Counter

from gabarito import ErroGabarito, interpretar_token, ler_legenda, linha_de_numeros, linha_de_respostas, normalizar_texto_pdf
from texto import chave, limpar_espacos

MINIMO = 5  # bloco com menos respostas é ruído ("CARGOS 1 E 2")
_LETRA = r'\*{0,2}[A-E]\*{0,2}|X|NULA|NULO|ANULAD[AO]|\*{1,2}|#'
RE_PAR = re.compile(rf'(?<![\w/.,º°])(\d{{1,3}})\s*[-–—.:)=]?\s*({_LETRA})(?![\w/,.ºª°])')
RE_TIPOS = re.compile(r'^\s*(\d{1,3})((?:\s+(?:[A-E]|X|\*{1,2}|#|ANULAD[AO])){2,8})\s*$')
RE_TIPO = re.compile(r'\b(?:TIPO|VERSAO|MODELO)(?: DE)?(?: GABARITO| PROVA| CADERNO)? 0*(\d{1,2})\b')
RE_GENERICA = re.compile(
    r'^(GABARITOS?( (PRELIMINAR|DEFINITIVO|OFICIAL|FINAL|POS RECURSOS?|DAS PROVAS|PROVA OBJETIVA)\b.*)?|'
    r'(QUESTAO|QUESTOES|QST|ALTERNATIVAS?|RESPOSTAS?|COMPONENTE|DISCIPLINAS?| |T\d)+|PAGINA \d+.*|\d+( DE \d+)?|'
    r'FECHAR|HTTP.*|LEGENDA.*|CONCURSO PUBLICO.*|PROCESSO SELETIVO.*|EDITAL .*|PROVAS? OBJETIVAS?( DO DIA.*)?|'
    r'CONHEC.*|LINGUA PORTUGUESA|PORTUGUES|MATEMATICA|RACIOCINIO.*|LEGISLACAO.*|INFORMATICA|NOCOES.*|ATUALIDADES|'
    r'\d+ A \d+ .*|\d{1,2} \d{1,2} \d{4}.*|(PROVA )?DIA .*|NIVEL .*|.*\b\d{1,2} DE [A-Z]+ DE \d{4}.*)$')
LIGACOES = {'DE', 'DO', 'DA', 'DOS', 'DAS', 'EM', 'NO', 'NA', 'E', 'A', 'O', 'AS', 'OS', 'PARA', 'COM', 'CARGO',
            'EMPREGO', 'FUNCAO', 'OU', 'OPCAO', 'CODIGO', 'COD', 'PROVA', 'OBJETIVA', 'NIVEL', 'SUPERIOR', 'MEDIO'}


def _resposta(token: str, legenda: dict):
    t = token.upper()
    if t.startswith(('ANULAD', 'NUL')):
        t = 'ANULADA'
    elif re.fullmatch(r'[A-E]\*+', t):  # "B*" = "*B"
        t = t[1:] + t[0]
    return interpretar_token(t, legenda)


def _itens_da_linha(linha: str, seguinte: str | None, legenda: dict):
    """([(numero, [respostas por tipo])], texto que sobrou, usou_a_seguinte) ou None."""
    m = RE_TIPOS.match(linha)
    if m:
        rs = [_resposta(t, legenda) for t in m.group(2).split()]
        return [(int(m.group(1)), rs)], '', False
    if linha_de_numeros(linha) and seguinte is not None and linha_de_respostas(seguinte):
        nums = [(int(x.group()), (x.start() + x.end()) / 2) for x in re.finditer(r'\d+', linha)]
        ls = [(x.group(), (x.start() + x.end()) / 2) for x in re.finditer(r'\S+', seguinte)]
        if len(nums) == len(ls):
            return [(n, [_resposta(t, legenda)]) for (n, _), (t, _) in zip(nums, ls)], '', True
        usados = {}
        for t, c in ls:
            n = min(nums, key=lambda x: abs(x[1] - c))[0]
            if n in usados:
                return None  # coluna ambígua
            usados[n] = [_resposta(t, legenda)]
        return list(usados.items()), '', True
    pares = [(int(x.group(1)), [_resposta(x.group(2), legenda)]) for x in RE_PAR.finditer(linha)]
    if pares:
        return pares, limpar_espacos(re.sub(r'(?i)quest[ãa]o', ' ', RE_PAR.sub(' ', linha))), False
    # Minúsculas ("1 a  2 d  3 e"): só se a linha inteira for de pares, senão "1 a 10" viraria resposta.
    if re.fullmatch(r'\s*(?:\d{1,3}\s*[-–.:)=]?\s*[a-e]\b\s*)+', linha) and not re.search(r'\d\s+a\s+\d', linha):
        return [(int(n), [_resposta(l, legenda)]) for n, l in re.findall(r'(\d{1,3})\s*[-–.:)=]?\s*([a-e])\b', linha)], '', False
    return None


def _provas_em_linhas(texto: str) -> str:
    """AMEOSC: "Questão 01 02 …" e, embaixo, uma linha por tipo ("PROVA 1  B  B …"). Vira uma linha por questão
    ("01 B A C D"), que o leitor já conhece. Tabela com falha fica como está (e o item vai para revisão)."""
    linhas, saida, i = texto.split('\n'), [], 0
    while i < len(linhas):
        nums, tipos = re.match(r'\s*Quest[ãa]o((?:\s+\d{2,3}){5,})\s*$', linhas[i]), []
        while nums and (m := re.match(rf'\s*PROVA\s+{len(tipos) + 1}((?:\s+[A-EX]){{5,}})\s*$', linhas[i + 1 + len(tipos)] if i + 1 + len(tipos) < len(linhas) else '')):
            tipos.append(m.group(1).split())
        if len(tipos) >= 2 and all(len(t) == len(nums.group(1).split()) for t in tipos):
            saida += [' '.join(q) for q in zip(nums.group(1).split(), *tipos)]
            i += 1 + len(tipos)
        else:
            saida.append(linhas[i])
            i += 1
    return '\n'.join(saida)


def ler_blocos(texto: str) -> list:
    """[{'linhas': [cabeçalho], 'tipos': [{n: resposta}], 'ruim': bool}]. `ruim`: dois blocos lado a lado."""
    normal = _provas_em_linhas(normalizar_texto_pdf(texto))
    # Univida: "Gabarito Definitivo do cargo código: BIO - BIOQUÍMICO" -> "BIOQUÍMICO".
    normal = re.sub(r'(?im)^\s*gabarito definitivo do cargo c[óo]digo:\s*[A-Z0-9]{2,4}\s*[-–]\s*', '', normal)
    legenda = ler_legenda(normal)
    linhas = [l for l in re.split(r'[\n\f]', normal) if l.strip()]
    blocos, atual, pendentes = [], None, []
    i = 0
    while i < len(linhas):
        achado = _itens_da_linha(linhas[i], linhas[i + 1] if i + 1 < len(linhas) else None, legenda)
        if not achado or any(r is None for _, rs in achado[0] for r in rs):
            pendentes.append(limpar_espacos(linhas[i]))
            i += 1
            continue
        itens, resto, dupla = achado
        i += 2 if dupla else 1
        ns = [n for n, _ in itens]
        if atual is None or any(n in atual['tipos'][0] for n in ns) or len(itens[0][1]) != len(atual['tipos']):
            atual = {'linhas': pendentes, 'tipos': [{} for _ in itens[0][1]], 'ruim': False}
            blocos.append(atual)
            pendentes = []
        if len(set(ns)) != len(ns):
            atual['ruim'] = True
        for n, rs in itens:
            for k, r in enumerate(rs[:len(atual['tipos'])]):
                atual['tipos'][k][n] = r
        if resto:
            pendentes.append(resto)
    saida, sobra = [], []
    for b in blocos:
        if len(b['tipos'][0]) < MINIMO:
            sobra += b['linhas']
            continue
        b['linhas'] = sobra + b['linhas']
        sobra = []
        saida.append(b)
    # Linha que aparece no cabeçalho de quase todos os blocos (órgão, edital) não identifica cargo.
    vezes = Counter(k for b in saida for k in {chave(l) for l in b['linhas']})
    for b in saida:
        b['nomes'] = [l for l in b['linhas'] if chave(l) and not RE_GENERICA.match(chave(l))
                      and (len(saida) == 1 or vezes[chave(l)] <= len(saida) / 2 or vezes[chave(l)] == 1)]
        b['tipo'] = next((int(m.group(1)) for l in b['linhas'] if (m := RE_TIPO.search(chave(l)))), None)
    return saida


# ----------------------------------------------------------------- escolha

def _palavras(nome: str) -> list:
    return [p for p in chave(nome).split() if p not in LIGACOES and not re.fullmatch(r'\d+[A-Z]?', p)]


def _nomes_do_bloco(b: dict):
    """(nomes, códigos) do cabeçalho: cada linha e cada par de linhas seguidas (nome quebrado em duas)."""
    limpas, codigos = [], set()
    # Só as linhas mais perto das respostas: o 1º bloco também traz o cabeçalho comum (órgão, grupo de cargos).
    proximas = [l for l in b['nomes'] if _palavras(re.sub(RE_TIPO, ' ', chave(l)))][-2:]
    for l in proximas:
        k = chave(l)
        codigos.update(re.findall(r'\b[A-Z]{1,2}\d{1,3}\b', k))
        codigos.update(re.findall(r'^(?:\d \d )?(?:[A-Z]+ )*?(\d{3,4})\b(?= [A-Z])', k))
        if not re.search(r'R\$|ANULAD', k):
            limpas.append(re.sub(RE_TIPO, ' ', k))
    nomes = limpas + [f'{a} {c}' for a, c in zip(limpas, limpas[1:])]
    return [n for n in nomes if _palavras(n)], codigos


def _capa(texto_caderno: str) -> tuple[str, set, set]:
    """Capa em forma de chave, os nomes formados por 1 a 4 linhas seguidas e os códigos da capa."""
    paginas = normalizar_texto_pdf(texto_caderno).split('\f')
    linhas = [l for l in paginas[0].split('\n') if l.strip()][:90]
    for p in paginas[1:6]:  # cabeçalho/rodapé de página ("Cargo: Analista Administrativo - Economia")
        ls = [l for l in p.split('\n') if l.strip()]
        linhas += ls[:3] + ls[-3:]
    ks = [chave(l) for l in linhas]
    formados = set()
    for i in range(len(ks)):
        for n in range(1, 5):
            formados.add(frozenset(_palavras(' '.join(ks[i:i + n]))))
    inteiro = ' ' + ' '.join(ks) + ' '
    codigos = set(re.findall(r'\b[A-Z]{1,2}\d{1,3}\b', inteiro))
    for m in re.finditer(r'\b(?:COD|CODIGO|CARGO|PROVA) (\d{3,4})\b|(?:^|\s)(\d{3,4}) (?=PROVA|[A-Z]{4})', inteiro):
        codigos.add(m.group(1) or m.group(2))
    return inteiro, formados, codigos


def _mesmas(a: dict, b: dict) -> bool:
    return {n: (r['letra'], r['anulada']) for n, r in a.items()} == {n: (r['letra'], r['anulada']) for n, r in b.items()}


def escolher(blocos: list, texto_caderno: str, cargo: str | None, total: int, marcas: dict | None = None) -> dict:
    """Respostas {n: resposta} do caderno. `cargo`: nome na página da fonte; `marcas`: respostas que o
    próprio caderno traz marcadas ("( X )")."""
    blocos = [b for b in blocos if not b['ruim']]
    if not blocos:
        raise ErroGabarito('O gabarito não tem respostas legíveis.')
    if marcas and len(marcas) >= max(8, total * 0.6):
        def acerto(g):
            comuns = [n for n in marcas if n in g and g[n]['letra']]
            return sum(g[n]['letra'] == marcas[n] for n in comuns) / len(comuns) if len(comuns) >= 8 else 0
        melhor = max((g for b in blocos for g in b['tipos']), key=acerto)
        if acerto(melhor) >= 0.9:
            return melhor
        raise ErroGabarito('Nenhum bloco do gabarito bate com as respostas marcadas no caderno.')

    inteiro, formados, codigos = _capa(texto_caderno)
    alvo_c = frozenset(_palavras(cargo or ''))
    notas = []
    for b in blocos:
        n_resp = len(b['tipos'][0])
        if n_resp < total * 0.9 or n_resp > total * 1.7:
            continue
        nomes, cods = _nomes_do_bloco(b)
        nota = 0.0
        for nome in nomes:
            ps = frozenset(_palavras(nome))
            peso = len(ps)
            if ps == alvo_c or ps in formados:
                nota = max(nota, 10 + peso)
            elif alvo_c and len(alvo_c & ps) / len(alvo_c | ps) >= 0.75:
                nota = max(nota, 6 + peso)
            elif alvo_c and alvo_c <= ps:
                nota = max(nota, 4 + len(alvo_c))  # "Advogado" em "Cargo: 1 - Advogado - Curitiba"
        # Código com letra ("S2", "A01") é único da prova; só número precisa do nome junto.
        if any(re.match('[A-Z]', c) for c in cods & codigos):
            nota += 12
        elif cods & codigos:
            nota += 8
        if nota:
            notas.append((nota + (0.5 if n_resp == total else 0), b))
    if not notas:
        raise ErroGabarito(f'Nenhum dos {len(blocos)} blocos do gabarito tem o cargo deste caderno ({cargo or "sem cargo"}).')
    maior = max(n for n, _ in notas)
    bons = [b for n, b in notas if n == maior]
    candidatos = [(b['tipo'] if len(b['tipos']) == 1 else k, g) for b in bons for k, g in enumerate(b['tipos'], 1)]
    if all(_mesmas(g, candidatos[0][1]) for _, g in candidatos):
        return candidatos[0][1]
    # AMEOSC: na capa, o número do tipo fica longe da palavra "TIPO" (três modelos de capa).
    m = re.search(r'CADERNO DE PROVA TIPO [^\d]{0,200} ([1-4]) (?:EDITAL|CONCURSO|PROCESSO)|ORGANIZADORA ([1-4]) TIPO|^ ([1-4]) [A-Z]{4}', inteiro) or RE_TIPO.search(inteiro)
    if m:
        do_tipo = [g for t, g in candidatos if t == int(next(filter(None, m.groups())))]
        if do_tipo and all(_mesmas(g, do_tipo[0]) for g in do_tipo):
            return do_tipo[0]
    raise ErroGabarito(f'{len(candidatos)} gabaritos diferentes servem a "{cargo or "sem cargo"}" (tipos de prova ou cargos parecidos).')
