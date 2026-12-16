

def test_gabarito_ameosc_usa_a_linha_do_tipo_da_capa():
    import blocos
    n = [f'{i:02d}' for i in range(1, 11)]
    t1, t2 = 'D C A B X B C A D A'.split(), 'C C B B A A A C D B'.split()
    gab = '\n'.join(['Cargo  PROFESSOR DE MATEMÁTICA', 'Questão ' + ' '.join(n), 'PROVA 1 ' + '  '.join(t1), 'PROVA 2 ' + '  '.join(t2),
                     'Cargo  MOTORISTA', 'Questão ' + ' '.join(n), 'PROVA 1 ' + '  '.join(t2), 'PROVA 2 ' + '  '.join(t1)])
    capa = 'CADERNO DE PROVA\nTIPO\nPrefeitura de Iporã do Oeste\n{}\nEdital de Processo Seletivo nº 014/2026\nPROFESSOR DE MATEMÁTICA'
    for tipo, letras in ((1, t1), (2, t2)):
        r = blocos.escolher(blocos.ler_blocos(gab), capa.format(tipo), 'PROFESSOR DE MATEMATICA', 10)
        assert [r[i]['letra'] or 'X' for i in range(1, 11)] == letras
        assert r[5]['anulada'] is (tipo == 1)


def test_capa_rodape_e_titulo_nao_grudam_nas_questoes():
    from extrair import parse_caderno
    alts = '(A) um.\n(B) dois.\n(C) três.\n(D) quatro.\n'
    rodape = lambda n: f'AUXILIAR DE ENSINO - 1\n{n}\n'
    cad = parse_caderno(
        'CADERNO DE PROVA\nENCERRAMENTO\nAo concluir, entregue o cartão-resposta ao fiscal.\nBOA PROVA!\n\f'
        'Conhecimentos Específicos\nQuestão 01\nPergunta que começa\n' + rodape(1) + 'e termina?\n' + alts
        + 'Questão 02\nPergunta?\n' + alts + rodape(2) + 'Língua Portuguesa\n'
        + 'O texto seguinte servirá de base para responder às\nquestões de 3 a 4.\nEra uma vez.\n'
        + 'Questão 03\nPergunta?\n' + alts + rodape(3) + 'Questão 04\nPergunta?\n' + alts)
    q = cad['questoes']
    assert [x['alternativas'][-1]['texto'] for x in q] == ['quatro.'] * 4
    assert q[0]['enunciado'] == 'Pergunta que começa e termina?'
    assert [x['textoApoio'] for x in q[:2]] == [None, None]
    assert all(x['textoApoio'].endswith('questões de 3 a 4. Era uma vez.') for x in q[2:])
