from conftest import fixture
from extrair import cargo_da_capa, formato_certo_errado, juntar_linhas, linhas_limpas, parse_caderno, validar

CAB = 'CONHECIMENTOS ESPECÍFICOS\n\n'


def alts(e):
    return f'A) a.\nB) b.\nC) c.\nD) d.\nE) {e}\n'


def test_caderno_fau():
    r = parse_caderno(fixture('caderno_fau.txt'))
    q = {x['numero']: x for x in r['questoes']}
    assert list(q) == [1, 2, 3, 4, 5, 6, 7, 8]
    assert r['avisos'] == []
    assert q[1]['enunciado'] == 'De acordo com o texto, o banco mais disputado ficava'
    assert [a['letra'] for a in q[1]['alternativas']] == list('ABCDE')
    assert q[1]['alternativas'][0]['texto'] == 'perto da fonte.'
    assert q[2]['alternativas'][3]['texto'] == 'recém-pintado.'
    assert q[1]['textoApoio'] == q[2]['textoApoio']
    assert 'moradores que caminhavam antes do trabalho' in q[1]['textoApoio']
    assert not q[1]['textoApoio'].startswith('Leia')
    assert q[3]['textoApoio'] is None and q[5]['textoApoio'] is None
    assert [a['texto'] for a in q[4]['alternativas']] == ['10', '14', '20', '24', '9']
    assert '\n1. A cordialidade é dispensável.\n2. A informação deve ser clara.' in q[7]['enunciado']
    assert len(q[6]['alternativas']) == 4
    assert any('figura' in a for a in q[8]['avisos'])


def test_e_continua_na_pagina_seguinte():
    r = parse_caderno(CAB + f'01) Assinale a correta:\n{alts("Recursos financeiros exclusivos da")}\f'
                      'União, na prestação de serviços à população.\n\n' + f'02) Próxima:\n{alts("e.")}')
    assert r['questoes'][0]['alternativas'][4]['texto'] == \
        'Recursos financeiros exclusivos da União, na prestação de serviços à população.'
    assert r['questoes'][1]['textoApoio'] is None
    assert r['questoes'][1]['enunciado'] == 'Próxima:'
    r = parse_caderno(CAB + f'01) Assinale a correta:\n{alts("O acúmulo de placa, a progressão da doença e,")}\f'
                      'Segundo a OMS, os sinais pioram.\n\n' + f'02) Próxima:\n{alts("e.")}')
    assert r['questoes'][0]['alternativas'][4]['texto'].endswith('e, Segundo a OMS, os sinais pioram.')
    r = parse_caderno(CAB + '01) Assinale a correta:\nA) a.\nB) b.\nC) c.\nD) d.\nE) A adoção do sistema de plantio '
                      'direto\n\n(SPD) e a rotação de culturas aumentam o armazenamento de água.\n\n'
                      '02) A água é o principal constituinte:\n' + alts('e.'))
    assert r['questoes'][0]['alternativas'][4]['texto'] == ('A adoção do sistema de plantio direto (SPD) e a rotação '
                                                            'de culturas aumentam o armazenamento de água.')
    assert r['questoes'][1]['textoApoio'] is None


def test_e_completa_seguida_de_texto_de_apoio():
    r = parse_caderno(CAB + f'01) Assinale a correta:\n{alts("Honda")}\f'
                      'O Brasil produziu muito no ano passado.\n\n' + f'02) Segundo o texto, é correto afirmar:\n{alts("e.")}')
    assert r['questoes'][0]['alternativas'][4]['texto'] == 'Honda'
    assert r['questoes'][1]['textoApoio'] == 'O Brasil produziu muito no ano passado.'


def test_titulo_de_secao_nao_gruda_na_e():
    r = parse_caderno('CONHECIMENTOS GERAIS\n\n' + f'01) Qual é a correta?\n{alts("Apenas I e III.")}'
                      'CONHECIMENTOS DE INFORMÁTICA\n' + f'02) Firewall é:\n{alts("Outlook.")}')
    assert r['questoes'][0]['alternativas'][4]['texto'] == 'Apenas I e III.'
    assert r['questoes'][1]['textoApoio'] is None


def test_texto_sem_faixa_vale_para_as_que_citam_o_texto():
    alt = 'A) a\nB) b\nC) c\nD) d\nE) e\n'
    r = parse_caderno('LÍNGUA PORTUGUESA\n\nTítulo da notícia\n\nCorpo da notícia sobre o gás.\n\n'
                      f'01) Com base no texto, assinale:\n{alt}\n02) Assinale a palavra com dígrafo:\n{alt}\n'
                      f'03) O tipo textual predominante no texto é:\n{alt}')
    assert [bool(q['textoApoio']) for q in r['questoes']] == [True, False, True]


def test_formatos_e_numeracao():
    r = parse_caderno('MATEMÁTICA 01 a 01\nQUESTÃO 01\nQuanto é 1 + 1?\nA) 1\nB) 2\nC) 3\nD) 4\nE) 5')
    assert r['questoes'][0]['numero'] == 1 and r['questoes'][0]['enunciado'] == 'Quanto é 1 + 1?'
    curta = parse_caderno('01. Só uma\nA) a\nB) b\nC) c\nD) d\nE) e\n\n03. Pulou\nA) x')
    assert [q['numero'] for q in curta['questoes']] == [1]
    assert 'Nenhuma questão' in parse_caderno('Sem questões aqui.')['avisos'][0]
    linhas = []
    for n in range(1, 41):
        linhas += [f'{n:02d}. Enunciado {n}', 'A) a', 'B) b', 'C) c', 'D) d', 'E) e', '']
    assert len(parse_caderno('\n'.join(linhas))['questoes']) == 40


def test_auxiliares():
    assert cargo_da_capa(['PREFEITURA DE TOLEDO', '   CARGO: ADVOGADO   SUAS I  ']) == 'ADVOGADO SUAS I'
    assert cargo_da_capa(['sem cargo aqui']) is None
    assert juntar_linhas(['cons-', 'trução', 'civil', '', 'novo']) == 'construção civil\n\nnovo'
    linhas, _ = linhas_limpas('\f'.join(f'PREFEITURA X\nconteúdo {i}\nPágina {i} de 4' for i in range(1, 5)))
    assert 'PREFEITURA X' not in linhas and 'Página 1 de 4' not in linhas and 'conteúdo 1' in linhas
    assert formato_certo_errado('Julgue os itens a seguir.\n1 O céu é azul.\n2 A água ferve a 50 °C.')
    assert not formato_certo_errado(fixture('caderno_fau.txt'))


def test_validar():
    q = [{'numero': 1, 'enunciado': 'x', 'alternativas': [{'letra': c, 'texto': c} for c in 'ABCDE']},
         {'numero': 2, 'enunciado': '', 'alternativas': [{'letra': c, 'texto': 'igual'} for c in 'ABC']}]
    g = {1: {'letra': 'B'}, 2: {'letra': 'E'}}
    erros = validar(q, g)
    assert 'questão 2: enunciado vazio' in erros
    assert 'questão 2: 3 alternativas (esperado 4 ou 5)' in erros
    assert 'questão 2: alternativas repetidas' in erros
    assert 'questão 2: o gabarito (E) não está entre as alternativas' in erros
    assert validar(q[:1], {1: {'letra': 'B'}}) == []
    assert validar(q[:1], g)[0] == '1 questões extraídas, mas o gabarito tem 2'
