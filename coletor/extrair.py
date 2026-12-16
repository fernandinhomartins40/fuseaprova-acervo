"""Caderno de questões (texto) -> questões. Porte de packages/crawler/src/importacao/caderno.ts.

Regras para não confundir listas internas com questões:
- a numeração tem de ser sequencial (a próxima questão é sempre a anterior + 1);
- o formato do número (zero à esquerda e separador) é aprendido na 1ª questão;
- as alternativas vêm na ordem A, B, C, D, E ("A)", "(A)", "a)").
O texto nunca é reescrito: só se juntam as linhas quebradas pelo PDF ("palavra-" + "ção").
"""
from __future__ import annotations

import re

from texto import chave, limpar_espacos

LETRAS = 'ABCDE'
SECAO = '\x00SECAO'

# ----------------------------------------------------------------- limpeza de páginas

NUMERO_PAGINA = re.compile(r'^(p[áa]g(ina)?\.?\s*)?\d{1,3}(\s*(de|/)\s*\d{1,3})?$|^(@ameoscoficial|www\.ameosc\.org\.br)$', re.I)
PONTAS = 3


RE_RODAPE_TIPO = re.compile(r'(?:^|(?<=\f))[ \t]*([A-ZÀ-Þ][A-ZÀ-Þ0-9ªº .,/()-]+ - [1-4])(?:\s+\d{1,2})?(?:\s+\1(?:\s+\d{1,2})?)*[ \t]*(?:\n|(?=\f)|\Z)', re.M)


def sem_rodape_com_tipo(texto: str) -> str:
    """AMEOSC: "AUXILIAR DE ENSINO - 1 / 2" (cargo - tipo / página) cai no meio do texto em duas colunas."""
    texto = re.sub(r'(?m)(?:^|(?<=\f))[ \t]*Página \d{1,3}[ \t]*(?:\n|(?=\f)|\Z)', '', texto)  # FEPESE, em duas colunas
    vezes: dict[str, int] = {}
    for r in RE_RODAPE_TIPO.findall(texto):
        vezes[r] = vezes.get(r, 0) + 1
    return RE_RODAPE_TIPO.sub(lambda m: '' if vezes[m.group(1)] >= 3 else m.group(0), texto)


def linhas_limpas(texto: str, manter_numeros: bool = False) -> tuple[list, set]:
    """Linhas do documento sem números de página e sem cabeçalhos/rodapés repetidos.
    Devolve (linhas, fim_de_pagina) — índices das linhas vazias que fecham cada página."""
    from gabarito import normalizar_texto_pdf
    texto = sem_rodape_com_tipo(normalizar_texto_pdf(texto))
    paginas = [[l.rstrip() for l in p.split('\n')] for p in texto.split('\f')]

    def pontas(ls):
        idx = [i for i, l in enumerate(ls) if l.strip()]
        return list(dict.fromkeys(idx[:PONTAS] + idx[-PONTAS:]))

    com_conteudo = [p for p in paginas if any(l.strip() for l in p)]
    contagem: dict[str, int] = {}
    for p in com_conteudo:
        vistas = set()
        for i in pontas(p):
            if re.match(r'^\s*(\(?[A-Ea-e]\)|\d{1,3}\s*[.)])', p[i]):
                continue
            k = chave(p[i])
            if k and k not in vistas and not k.isdigit():
                vistas.add(k)
                contagem[k] = contagem.get(k, 0) + 1
    limiar = max(3, -(-len(com_conteudo) // 2))
    repetidas = {k for k, n in contagem.items() if len(com_conteudo) >= 3 and n >= limiar}
    saida, fim = [], set()
    for p in paginas:
        ps = set(pontas(p))
        for i, l in enumerate(p):
            t = l.strip()
            if i in ps and ((NUMERO_PAGINA.match(t) and not (manter_numeros and RE_SO_NUMERO.match(t))) or chave(t) in repetidas):
                continue
            saida.append(t)
        fim.add(len(saida))
        saida.append('')
    return saida, fim


# ----------------------------------------------------------------- reconhecimento de linhas

RE_QUESTAO = re.compile(r'^(?:QUEST[ÃA]O\s+)(\d{1,3})\s*[.):–-]?\s*(.*)$|^(\d{1,3})\s*([.)]|\s-|–)\s*(.*)$', re.I)
RE_SO_NUMERO = re.compile(r'^\d{1,3}$')
RE_ALTERNATIVA = re.compile(r'^\(?([A-Ea-e])\)\s*(.*)$')
RE_ITEM_LISTA = re.compile(r'^(\d{1,2}|[IVX]{1,4})\s*[.)–-]\s|^\(\s*[VFXvf]?\s*\)\s')
RE_INICIO_APOIO = re.compile(
    r'^(Leia|Texto\b|TEXTO\b|O texto (?:a seguir|seguinte|abaixo) servir[áa] de base|Observe|Considere o (texto|trecho|gr[áa]fico|quadro|tabela)|Analise o (texto|trecho)|Instru[çc][ãa]o)')
RE_CITA_TEXTO = re.compile(
    r'\b(d?o|n?o|ao|pelo) texto\b|\b(d?o|n?o) (trecho|excerto|fragmento)\b|\bo autor\b|\ba autora\b|\bpar[áa]grafo\b', re.I)
RE_IMAGEM = re.compile(
    r'\b(figura|imagem|gr[áa]fico|charge|tirinha|ilustra[çc][ãa]o|mapa|quadro abaixo|tabela abaixo|tabela a seguir|'
    r'observe a|conforme a figura)\b', re.I)
LIGACAO = set('a ao aos as com contra da das de do dos e em entre na nas no nos o os ou para pela pelas pelo pelos '
              'por que se sem sob sobre um uma uns umas à às seu sua seus suas como mais menos não ser é foi são'.split())


# Títulos de matéria em minúsculas que separam as partes da prova (AMEOSC, Univali): a linha inteira, sem mais nada.
TITULOS_MATERIA = {'LINGUA PORTUGUESA', 'PORTUGUES', 'CONHECIMENTOS GERAIS', 'CONHECIMENTOS ESPECIFICOS', 'MATEMATICA',
                   'RACIOCINIO LOGICO', 'INFORMATICA', 'NOCOES DE INFORMATICA', 'LEGISLACAO', 'ATUALIDADES', 'MATEMATICA BASICA', 'COMUNS EDUCACAO'}


def eh_titulo_secao(linha: str) -> bool:
    """"LÍNGUA PORTUGUESA", "CONHECIMENTOS DE INFORMÁTICA": tudo maiúsculo, curto, sem pontuação final."""
    t = linha.strip()
    return (4 <= len(t) <= 80 and re.search(r'[A-ZÀ-Þ]{3}', t) is not None and not re.search(r'[a-zß-ÿ]', t)
            and not re.search(r'[.!?;:,]$', t) and not RE_INICIO_APOIO.match(t) and match_questao(t) is None
            and match_alternativa(t) is None)


def match_questao(linha: str, so_numero: bool = False):
    if so_numero:
        t = linha.strip()
        return {'numero': int(t), 'bruto': t, 'sep': 'SO', 'resto': ''} if RE_SO_NUMERO.match(t) else None
    m = RE_QUESTAO.match(linha.strip())
    if not m:
        return None
    if m.group(1):
        return {'numero': int(m.group(1)), 'bruto': m.group(1), 'sep': 'QUESTAO', 'resto': m.group(2) or ''}
    resto = m.group(5) or ''
    if m.group(4) == '.' and re.match(r'\d', resto):  # "1.000 pessoas"
        return None
    return {'numero': int(m.group(3)), 'bruto': m.group(3), 'sep': m.group(4).strip(), 'resto': resto}


def match_alternativa(linha: str):
    m = RE_ALTERNATIVA.match(linha.strip())
    return (m.group(1).upper(), m.group(2) or '') if m else None


def dividir_alternativas(primeira: str, resto: str) -> list:
    """"A) 10 B) 12 C) 14" numa linha só -> partes na ordem."""
    partes, letra, txt = [], primeira, resto
    while LETRAS.index(letra) + 1 < len(LETRAS):
        prox = LETRAS[LETRAS.index(letra) + 1]
        m = re.search(rf'(^|\s)\(?[{prox}{prox.lower()}]\)\s', txt)
        if not m:
            break
        partes.append((letra, txt[:m.start()].strip()))
        txt = txt[m.end():]
        letra = prox
    partes.append((letra, txt.strip()))
    return partes


def termina_no_meio(texto: str) -> bool:
    t = texto.strip()
    if not t:
        return False
    if t.endswith(','):
        return True
    if re.search(r'[.!?;:)"”»…]$', t):
        return False
    m = re.search(r'([A-Za-zÀ-ÿ]+)$', t)
    return bool(m and m.group(1).lower() in LIGACAO)


def intervalo_do_apoio(texto: str):
    k = chave(texto)
    m = re.search(r'QUESTOES (?:DE )?(\d{1,3}) (?:A|ATE|E) (?:A )?(\d{1,3})', k)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return (a, b) if a <= b else (b, a)
    m = re.search(r'QUESTAO (\d{1,3})\b', k)
    return (int(m.group(1)), int(m.group(1))) if m else None


def juntar_linhas(linhas: list) -> str:
    """Junta linhas quebradas ("palavra-" + "ção" -> "palavração"); linha vazia separa parágrafos."""
    paragrafos, atual = [], ''
    for l in linhas:
        t = l.strip()
        if not t:
            if atual:
                paragrafos.append(atual)
            atual = ''
            continue
        if not atual:
            atual = t
        elif re.search(r'[A-Za-zÀ-ÿ]-$', atual) and re.match(r'[a-zà-ÿ]', t):
            atual = atual[:-1] + t
        elif RE_ITEM_LISTA.match(t):
            atual = f'{atual}\n{t}'
        else:
            atual = f'{atual} {t}'
    if atual:
        paragrafos.append(atual)
    return '\n\n'.join('\n'.join(limpar_espacos(x) for x in p.split('\n')) for p in paragrafos)


def cargo_da_capa(linhas: list):
    for l in linhas[:60]:
        m = re.match(r'^\s*(?:CARGO|EMPREGO|FUN[CÇ][AÃ]O)\s*:\s*(.+?)\s*$', l, re.I)
        if m:
            return limpar_espacos(m.group(1))
    return None


def formato_certo_errado(texto: str) -> bool:
    """Prova no estilo Cebraspe (itens julgados certo/errado), sem alternativas A a E."""
    k = chave(texto[:20000])
    return ('CERTO OU ERRADO' in k or 'JULGUE OS ITENS' in k or 'CAMPO DESIGNADO COM O CODIGO C' in k) \
        and not re.search(r'(?m)^\s*\(?[AB]\)\s', texto)


# ----------------------------------------------------------------- parser

ANULADA = '*'  # marca da questão anulada em `marcas`


def preparar(texto: str) -> tuple[str, dict]:
    """Uniformiza variações de forma, sem tocar no texto: "QUESTÃO" e o número em linhas separadas, e a
    alternativa com caixa de marcar ("a. (  ) texto"). Devolve também as letras que vieram marcadas com X
    (algumas bancas publicam o caderno já respondido): a marca sai do texto, para não entregar a resposta."""
    texto = re.sub(r'(?mi)(^|\f)([ \t]*QUEST[ÃA]O)[ \t]*\n[^\S\f]*(\d{1,3})[ \t]*$', r'\1\2 \3', texto or '')
    marcas, seq = {}, []

    def caixa(m):
        seq.append((m.group(1).upper(), bool((m.group(2) or m.group(3) or '').strip())))
        return f'{m.group(1)}) '

    # FEPESE: a caixa é um ícone, que o PDF devolve pelo nome ("SQUARE" vazia, "Check-square" marcada).
    texto = re.sub(r'(?m)^[^\S\n]*([A-Ea-e])[.)][^\S\n]*(?:\([^\S\n]*([Xx]?)[^\S\n]*\)|(?i:(check-)?square)\b)[^\S\n]*',
                   caixa, texto)
    # FEPESE: "Língua Portuguesa" + "5 questões" é o título da seção.
    texto = re.sub(r'(?m)(?:^|(?<=\f))[^\S\n]*([A-ZÀ-Þ][^\n.?!]{3,75}?)[^\S\n]*\n[^\S\n]*\d{1,2} quest(?:ões|ão)[^\S\n]*(?=\n|\f|\Z)',
                   lambda m: m.group(1).upper(), texto)
    setas = {}
    if '►' in texto:  # NC-UFPR: a prova definitiva traz a correta como "►d) texto", ligada ao número da questão
        atual = None
        for linha in texto.split('\n'):
            if m := re.match(r'^[^\S\n]*(\d{1,3})[^\S\n]*[-–][^\S\n]', linha):
                atual = int(m.group(1))
            elif (m := re.match(r'^[^\S\n]*►[^\S\n]*([A-Ea-e])\)', linha)) and atual:
                setas[atual] = None if atual in setas else m.group(1).upper()
        texto = re.sub(r'(?m)^([^\S\n]*)►[^\S\n]*([A-Ea-e]\))', r'\1\2', texto)

    def correta(m):  # FURB: "Questão 01" e, na linha de baixo, "(Correta: D)" ou "(Questão anulada)"
        setas[int(m.group(2))] = (m.group(3) or ANULADA).upper()
        return m.group(1)

    texto = re.sub(r'(?mi)^([^\S\n]*QUEST[ÃA]O[^\S\n]+(\d{1,3}))[^\S\n]*\n\s*\((?:Correta:\s*([A-E])|Quest[ãa]o anulada)\)[^\S\n]*$', correta, texto)
    n = 0
    for letra, marcada in seq:
        n += letra == 'A'
        if marcada:
            marcas[n] = None if n in marcas else letra
    marcas.update(setas)
    return texto, {k: v for k, v in marcas.items() if v}


def _completas(cad: dict) -> int:
    return sum(4 <= len(q['alternativas']) <= 5 and bool(q['enunciado']) for q in cad['questoes'])


def _alternativas_com_ponto(texto: str) -> str:
    """EDUCA-PB escreve "A. texto"; vira "A) texto". Só quando a prova inteira usa ponto."""
    if min(len(re.findall(rf'(?m)^\s*{l}\.\s', texto)) for l in 'ABCD') < 8 or len(re.findall(r'(?m)^\s*\(?A\)', texto)) >= 8:
        return texto
    return re.sub(r'(?m)^(\s*)([A-E])\.(?=\s)', r'\1\2)', texto)


def parse_caderno(texto: str) -> dict:
    """{'cargo', 'questoes': [{numero, textoApoio, enunciado, alternativas, avisos}], 'avisos', 'marcas'}.

    Tenta o formato comum ("01." / "QUESTÃO 01"); se sobrar pouca questão completa, tenta o número sozinho
    na linha (FGV, IDECAN, Quadrix) e fica com a leitura que achou mais questões completas."""
    texto = _alternativas_com_ponto(texto)
    texto, marcas = preparar(texto)
    cad = _parse(texto)
    if _completas(cad) < max(10, 0.9 * len(cad['questoes'])):
        outra = _parse(texto, so_numero=True)
        if _completas(outra) > _completas(cad):
            cad = outra
    cad['marcas'] = marcas if len(marcas) and max(marcas) == len(cad['questoes']) else {}
    return cad


def _parse(texto: str, so_numero: bool = False) -> dict:
    linhas, fim_pagina = linhas_limpas(texto, manter_numeros=so_numero)
    avisos: list[str] = []
    montadas: list[dict] = []
    apoios: list[dict] = []
    st = {'formato': None, 'esperado': None, 'atual': None, 'estado': 'capa',
          'apoio': {'linhas': [], 'capa': True}, 'branco': False, 'quebra': False}

    def fechar():
        if st['atual']:
            montadas.append(st['atual'])
        st['atual'] = None

    def mesmo_formato(q, f):
        if q['sep'] != f['sep'] and not (q['sep'] == 'QUESTAO' or f['sep'] == 'QUESTAO'):
            return False
        if q['numero'] < 10 and q['sep'] != 'QUESTAO' and (len(q['bruto']) >= 2) != f['padded']:
            return False
        return True

    def alternativa_adiante(q, i):
        f = {'padded': len(q['bruto']) >= 2, 'sep': q['sep']}
        for j in range(i + 1, len(linhas)):
            if not linhas[j]:
                continue
            a = match_alternativa(linhas[j])
            if a and a[0] == 'A':
                return True
            p = match_questao(linhas[j], so_numero)
            if p and p['numero'] == q['numero'] + 1 and mesmo_formato(p, f):
                return False
        return False

    def aceita(q, i):
        if st['esperado'] is None:
            return q['numero'] == 1 and alternativa_adiante(q, i)
        if q['numero'] != st['esperado']:
            return False
        return not st['formato'] or mesmo_formato(q, st['formato'])

    def registrar_apoio(proxima):
        ls = st['apoio']['linhas']
        if st['apoio']['capa']:
            inicios = [i for i, l in enumerate(ls) if RE_INICIO_APOIO.match(l)]
            secoes = [i + 1 for i, l in enumerate(ls) if l == SECAO]
            corte = max(inicios[-1:] + secoes[-1:], default=None)
            ls = ls[corte:] if corte is not None else []
            fim_capa = max((i for i, l in enumerate(ls) if re.search(r'\bBOA PROVA\b', l, re.I)), default=None)
            if fim_capa is not None:  # AMEOSC: as instruções da capa vão até "BOA PROVA!"; título de matéria não é apoio
                ls = ls[fim_capa + 1:]
                ls = ls if len(' '.join(ls)) > 60 else []
        ls = [l for l in ls if l != SECAO]
        txt = juntar_linhas(ls)
        st['apoio'] = {'linhas': [], 'capa': False}
        if not txt:
            return
        faixa = intervalo_do_apoio(txt)
        valida = faixa and faixa[1] >= proxima
        de = max(faixa[0], proxima) if valida else proxima
        ate = faixa[1] if valida else proxima
        partes = txt.split('\n\n')
        if len(partes) > 1 and re.search(r'\bquest(ões|ão|oes|ao)\b', partes[0], re.I) and RE_INICIO_APOIO.match(partes[0]):
            txt = '\n\n'.join(partes[1:])
        apoios.append({'de': de, 'ate': ate, 'texto': txt, 'explicito': bool(valida), 'extras': []})

    for i, linha in enumerate(linhas):
        if not linha:
            st['branco'] = True
            if i in fim_pagina:
                st['quebra'] = True
            if st['estado'] == 'enunciado' and st['atual']:
                st['atual']['enunciado'].append('')
            elif st['estado'] in ('apoio', 'capa'):
                st['apoio']['linhas'].append('')
            continue
        branco_antes, nova_pagina = st['branco'], st['quebra']
        st['branco'] = st['quebra'] = False

        q = match_questao(linha, so_numero)
        if q and st['atual'] and q['numero'] == st['atual']['numero'] and not st['atual']['alternativas'] \
                and (so_numero or mesmo_formato(q, st['formato'])):
            # A primeira vez era a folha de respostas ou um número de página; a questão começa aqui.
            st['atual']['enunciado'] = [q['resto']] if q['resto'] else []
            continue
        if so_numero and q and st['atual'] and len(st['atual']['alternativas']) < 4:
            q = None  # número dentro da questão (linha do texto, tabela)
        if q and aceita(q, i):
            fechar()
            registrar_apoio(q['numero'])
            if not st['formato']:
                st['formato'] = {'padded': len(q['bruto']) >= 2, 'sep': q['sep']}
            st['esperado'] = q['numero'] + 1
            st['atual'] = {'numero': q['numero'], 'enunciado': [q['resto']] if q['resto'] else [], 'alternativas': [],
                           'secao': st.get('secao', False)}
            st['secao'] = False
            st['estado'] = 'enunciado'
            continue

        cur = st['atual']
        alt = match_alternativa(linha) if cur else None
        prox_letra = LETRAS[len(cur['alternativas'])] if cur and len(cur['alternativas']) < 5 else None
        if cur and alt and alt[0] == prox_letra and st['estado'] in ('enunciado', 'alternativa'):
            for letra, txt in dividir_alternativas(alt[0], alt[1]):
                cur['alternativas'].append({'letra': letra, 'linhas': [txt] if txt else []})
            st['estado'] = 'alternativa'
            continue

        if st['estado'] == 'enunciado' and cur:
            cur['enunciado'].append(linha)
        elif st['estado'] == 'alternativa' and cur:
            ultima = cur['alternativas'][-1]
            texto_e = ' '.join(ultima['linhas'])
            continua_e = ultima['letra'] == 'E' and (
                (not re.search(r'[.!?;:)"”]\s*$', texto_e) and re.match(r'[a-zà-ÿ(]', linha))
                or (nova_pagina and termina_no_meio(texto_e) and not RE_INICIO_APOIO.match(linha)))
            terminou = ultima['letra'] == 'E' and branco_antes and not continua_e
            # Com 4 alternativas não há "E" para dizer que acabou: só o nome exato da matéria fecha a questão.
            fecha = ultima['letra'] == 'E' or (ultima['letra'] == 'D' and chave(linha) in TITULOS_MATERIA)
            if fecha and texto_e and (eh_titulo_secao(linha) or chave(linha) in TITULOS_MATERIA) \
                    and not termina_no_meio(texto_e):
                st['estado'] = 'apoio'
                st['secao'] = True
            elif terminou or RE_INICIO_APOIO.match(linha):
                st['estado'] = 'apoio'
                st['apoio']['linhas'].append(linha)
            else:
                ultima['linhas'].append(linha)
        elif eh_titulo_secao(linha):
            st['secao'] = True
            if st['estado'] == 'capa':
                st['apoio']['linhas'].append(SECAO)
        else:
            st['apoio']['linhas'].append(linha)
    fechar()

    # Texto de apoio sem "questões X a Y": vale para as seguintes que citam "o texto".
    for a in apoios:
        if a['explicito']:
            continue
        idx = next((k for k, q in enumerate(montadas) if q['numero'] == a['de']), None)
        if idx is None:
            continue
        for q in montadas[idx + 1:]:
            if q['secao'] or any(b is not a and b['de'] == q['numero'] for b in apoios):
                break
            corpo = ' '.join(q['enunciado'] + [l for x in q['alternativas'] for l in x['linhas']])
            if RE_CITA_TEXTO.search(corpo):
                a['extras'].append(q['numero'])

    questoes = []
    for q in montadas:
        av = []
        ap = [a for a in apoios if a['de'] <= q['numero'] <= a['ate'] or q['numero'] in a['extras']]
        apoio = '\n\n'.join(a['texto'] for a in ap) if ap else None
        if any(not a['explicito'] for a in ap):
            av.append('texto de apoio sem indicação das questões; confira')
        enunciado = juntar_linhas(q['enunciado'])
        alternativas = [{'letra': a['letra'], 'texto': juntar_linhas(a['linhas']).replace('\n\n', ' ')}
                        for a in q['alternativas']]
        if not enunciado:
            av.append('enunciado vazio')
        if any(not a['texto'] for a in alternativas):
            av.append('alternativa sem texto (pode ser imagem)')
        if RE_IMAGEM.search(f'{enunciado} {apoio or ""}'):
            av.append('cita figura/gráfico/tabela: confira se depende de imagem')
        questoes.append({'numero': q['numero'], 'textoApoio': apoio, 'enunciado': enunciado,
                         'alternativas': alternativas, 'avisos': av})
    for a, b in zip(questoes, questoes[1:]):
        if b['numero'] != a['numero'] + 1:
            avisos.append(f'numeração com salto entre {a["numero"]} e {b["numero"]}')
    if not questoes:
        avisos.append('Nenhuma questão encontrada (o padrão é "01." e alternativas "A)" a "E)").')
    return {'cargo': cargo_da_capa(linhas), 'questoes': questoes, 'avisos': avisos}


# ----------------------------------------------------------------- validação

def validar(questoes: list, gabarito: dict) -> list:
    """Problemas que impedem o lote (lista vazia = ok). `gabarito` = {numero: resposta}."""
    erros = []
    if not questoes:
        return ['nenhuma questão extraída']
    if len(questoes) != len(gabarito):
        erros.append(f'{len(questoes)} questões extraídas, mas o gabarito tem {len(gabarito)}')
    numeros = [q['numero'] for q in questoes]
    if numeros != list(range(1, len(questoes) + 1)):
        erros.append('numeração das questões não é 1, 2, 3… sem saltos')
    faltam = sorted(set(gabarito) - set(numeros))
    if faltam:
        erros.append('questões do gabarito sem enunciado: ' + ', '.join(map(str, faltam[:10])))
    for q in questoes:
        n = q['numero']
        if not q['enunciado'].strip():
            erros.append(f'questão {n}: enunciado vazio')
        if not 4 <= len(q['alternativas']) <= 5:
            erros.append(f'questão {n}: {len(q["alternativas"])} alternativas (esperado 4 ou 5)')
        textos = [limpar_espacos(a['texto']).lower() for a in q['alternativas'] if a['texto'].strip()]
        if len(set(textos)) != len(textos):
            erros.append(f'questão {n}: alternativas repetidas')
        r = gabarito.get(n)
        if r and r.get('letra') and r['letra'] not in [a['letra'] for a in q['alternativas']]:
            erros.append(f'questão {n}: o gabarito ({r["letra"]}) não está entre as alternativas')
    return erros


TAMANHO_ENUNCIADO, TAMANHO_ALTERNATIVA = 6000, 1500


def defeito(q: dict, resposta: dict | None, n_alternativas: int) -> str | None:
    """Por que a questão sozinha não serve (None = serve)."""
    if resposta is None:
        return 'sem resposta no gabarito'
    if not q['enunciado'].strip():
        return 'enunciado vazio'
    if len(q['alternativas']) != n_alternativas:
        return f'{len(q["alternativas"])} alternativas (a prova tem {n_alternativas})'
    textos = [limpar_espacos(a['texto']).lower() for a in q['alternativas'] if a['texto'].strip()]
    if len(set(textos)) != len(textos):
        return 'alternativas repetidas'
    grudou = re.compile(r'(^|\s)\(?[A-E]\)\s|(^|\s)\d{1,3}\.\s+[A-ZÀ-Ý]')
    if any(re.search(r'(^|\s)\(?[A-E]\)\s', a['texto']) for a in q['alternativas']) \
            or re.search(r'(^|\s)\(A\)\s.*\(B\)\s', q['enunciado']) \
            or any(grudou.search(a['texto']) and re.search(r'\d{1,3}\.\s+[A-ZÀ-Ý]', a['texto']) and
                   int(re.search(r'(\d{1,3})\.\s+[A-ZÀ-Ý]', a['texto']).group(1)) > q['numero'] for a in q['alternativas']):
        return 'texto de outra questão grudado (ordem de leitura)'
    if len(q['enunciado']) > TAMANHO_ENUNCIADO or any(len(a['texto']) > TAMANHO_ALTERNATIVA for a in q['alternativas']):
        return 'texto grande demais (juntou com outra parte da prova)'
    if resposta.get('letra') and resposta['letra'] not in [a['letra'] for a in q['alternativas']]:
        return f'o gabarito ({resposta["letra"]}) não está entre as alternativas'
    return None


def aproveitar(questoes: list, gabarito: dict) -> tuple[list, dict, str | None]:
    """(questões boas, {número: defeito}, erro da prova inteira). O número vem impresso na questão, então
    uma questão ruim não desloca as outras; a prova só é recusada se metade dela não serve."""
    if not questoes:
        return [], {}, 'nenhuma questão extraída'
    moda = max({2, 4, 5}, key=lambda k: sum(len(q['alternativas']) == k for q in questoes))  # 2 = certo/errado
    boas, ruins = [], {}
    for q in questoes:
        d = defeito(q, gabarito.get(q['numero']), moda)
        if d is None and q['numero'] == questoes[-1]['numero'] and max(gabarito) > q['numero']:
            d = 'última lida antes de uma falha: pode ter juntado a seguinte'
        if d:
            ruins[q['numero']] = d
        else:
            boas.append(q)
    if len(boas) < 0.5 * len(gabarito):
        amostra = '; '.join(f'{n}: {d}' for n, d in list(ruins.items())[:3])
        return boas, ruins, f'só {len(boas)} de {len(gabarito)} questões boas ({amostra})'
    return boas, ruins, None
