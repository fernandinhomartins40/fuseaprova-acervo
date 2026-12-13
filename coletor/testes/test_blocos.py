"""Leitor de blocos do gabarito e escolha do bloco do caderno, com trechos reais de cada banca."""
import pytest

import blocos
import extrair
from gabarito import ErroGabarito

L = ' '.join
FEPESE = '''Câmara Municipal de Palhoça
Analista Legislativo (nível superior)
S1 Direito
1  2   3   4  5   6   7  8   9  10
d   a  e   b  c   a   d  e   c   b
S2 Contador
1  2   3   4  5   6   7  8   9  10
d   a  e   b  c   a   d  e   c   a
'''
FCC = '''Defensoria Pública do Estado de Roraima
Cargo ou opção A01 - ADMINISTRADOR
Tipo gabarito 1
001 - B     004 - D     007 - C     010 - D
002 - A     005 - E     008 - B
003 - D     006 - A     009 - E
Cargo ou opção B02 - ANALISTA DE SISTEMAS
Tipo gabarito 1
001 - C     004 - D     007 - C     010 - D
002 - A     005 - E     008 - B
003 - D     006 - A     009 - A
'''
IESES = '''MSGÁS
1016 - Advogado - Campo Grande
Qst  T1  T2
1  D  B
2  A  A
3  C  A
4  D  C
5  B  C
6  D  C
'''
FUNDATEC = '''Cargo: 1 - Advogado - Curitiba
Questão Respostas Componente
1  C  LíNGUA PORTUGUESA
2  D  LíNGUA PORTUGUESA
3  E  LíNGUA PORTUGUESA
4  A  LíNGUA PORTUGUESA
5  B  LíNGUA PORTUGUESA
6  *  LíNGUA PORTUGUESA
Cargo: 3 - Médico Veterinário - Curitiba
1  A  LíNGUA PORTUGUESA
2  D  LíNGUA PORTUGUESA
3  E  LíNGUA PORTUGUESA
4  A  LíNGUA PORTUGUESA
5  B  LíNGUA PORTUGUESA
6  C  LíNGUA PORTUGUESA
'''


def letras(r):
    return ''.join(r[n]['letra'] or '*' for n in sorted(r))


def test_fepese_pelo_codigo_da_capa():
    capa = 'Câmara Municipal de Palhoça\nCaderno de Prova\nAnalista Legislativo\nContador\nS2\n'
    r = blocos.escolher(blocos.ler_blocos(FEPESE), capa, 'Analista Legislativo Contador', 10)
    assert letras(r) == 'DAEBCADECA'


def test_fcc_pelo_codigo_do_caderno():
    capa = "DEFENSORIA PÚBLICA\nCaderno de Prova ’A01’, Tipo 001\n"
    r = blocos.escolher(blocos.ler_blocos(FCC), capa, 'Administrador', 10)
    assert letras(r) == 'BADDEACBED'


def test_ieses_tipo_da_prova_decide_e_sem_tipo_recusa():
    bs = blocos.ler_blocos(IESES)
    assert len(bs) == 1 and len(bs[0]['tipos']) == 2
    with pytest.raises(ErroGabarito):
        blocos.escolher(bs, '1016 - Advogado - Campo Grande\n', 'Advogado', 6)
    r = blocos.escolher(bs, '1016 - Advogado - Campo Grande\nPROVA TIPO 2\n', 'Advogado', 6)
    assert letras(r) == 'BAACCC'


def test_fundatec_nome_dentro_do_cabecalho_e_anulada():
    r = blocos.escolher(blocos.ler_blocos(FUNDATEC), 'CRMV\nADVOGADO\n', 'Advogado', 6)
    assert letras(r) == 'CDEAB*' and r[6]['anulada']


def test_cargo_que_nao_existe_recusa():
    with pytest.raises(ErroGabarito):
        blocos.escolher(blocos.ler_blocos(FUNDATEC), 'CRMV\nCONTADOR\n', 'Contador', 6)


def test_caderno_com_respostas_marcadas_escolhe_e_tira_a_marca():
    q = ''.join(f'{n}. Pergunta {n}?\na. (  ) um {n}\nb. ( X ) dois {n}\nc. (  ) tres {n}\nd. (  ) quatro {n}\n'
                for n in range(1, 11))
    cad = extrair.parse_caderno(q)
    assert len(cad['questoes']) == 10 and cad['marcas'][3] == 'B'
    assert '( X )' not in str(cad['questoes']) and cad['questoes'][0]['alternativas'][1]['texto'] == 'dois 1'
    gab = FEPESE.replace('d   a  e   b  c   a   d  e   c   a', 'b   b  b   b  b   b   b  b   b   b')
    assert letras(blocos.escolher(blocos.ler_blocos(gab), q, None, 10, cad['marcas'])) == 'B' * 10


def test_questao_e_numero_em_linhas_separadas_e_depois_de_quebra_de_pagina():
    t = ''.join(f'QUESTÃO\n{n:02d}\nPergunta {n}?\n(A) um\n(B) dois\n(C) tres\n(D) quatro\n(E) cinco {n}\n'
                + ('\f' if n == 1 else '') for n in range(1, 4))
    assert [q['numero'] for q in extrair.parse_caderno(t)['questoes']] == [1, 2, 3]


def test_texto_de_outra_questao_grudado_fica_fora():
    q = {'numero': 34, 'enunciado': 'Quanto?', 'alternativas': [
        {'letra': 'A', 'texto': 'I, II e III. 36. O direito de petição (A) assiste somente'},
        *({'letra': l, 'texto': l} for l in 'BCDE')]}
    assert 'grudado' in extrair.defeito(q, {'letra': 'A'}, 5)


def test_aproveita_as_boas_e_recusa_prova_ruim():
    boa = lambda n: {'numero': n, 'enunciado': 'x', 'alternativas': [{'letra': l, 'texto': l + str(n)} for l in 'ABCD']}
    gab = {n: {'letra': 'A', 'anulada': False} for n in range(1, 5)}
    ruim = {**boa(2), 'alternativas': boa(2)['alternativas'][:2]}
    ok, fora, erro = extrair.aproveitar([boa(1), ruim, boa(3), boa(4)], gab)
    assert erro is None and [q['numero'] for q in ok] == [1, 3, 4] and 2 in fora
    assert extrair.aproveitar([boa(1)], gab)[2]


def test_marca_seta_ncufpr_liga_ao_numero_e_sai_do_texto():
    texto = ('Texto de apoio com lista:\na) item solto do texto\n\n'
             '01 - Pergunta um:\n\na) \num\n►b) dois\nc) \ntrês\nd) \nquatro\ne) \ncinco\n\n'
             '02 - Pergunta dois:\n►a) alfa\nb) \nbeta\nc) \ngama\nd) \ndelta\ne) \népsilon\n')
    limpo, marcas = extrair.preparar(texto)
    assert marcas == {1: 'B', 2: 'A'}
    assert '►' not in limpo and 'b) dois' in limpo
