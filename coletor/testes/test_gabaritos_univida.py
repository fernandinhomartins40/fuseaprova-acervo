import blocos
import extrair


def test_cabecalho_com_codigo_do_cargo():
    texto = '\n'.join(f'Gabarito Definitivo do cargo código: {c}\n' + ' '.join(str(n) for n in range(1, 11)) + '\n' + ' '.join('ABCDEABCDE')
                      for c in ('ZEL - ZELADOR', 'GAR – GARI'))
    assert [blocos._nomes_do_bloco(b)[0] for b in blocos.ler_blocos(texto)] == [['ZELADOR'], ['GARI']]


def test_alternativas_com_ponto():
    prova = '\n'.join(f'{n}. Pergunta {n} sobre o texto:\nA. um\nB. dois\nC. três\nD. quatro\nE. cinco' for n in range(1, 11))
    assert len(extrair.parse_caderno(prova)['questoes']) == 10
    # Prova comum com uma lista "A. ..." solta não muda.
    assert extrair._alternativas_com_ponto('A) um\nA. nota') == 'A) um\nA. nota'
