import json

import juntar


def _acervo(p, fila, bancas, dono='base\n', catalogo=()):
    p.mkdir(parents=True)
    (p / 'FILA.json').write_text(json.dumps(fila), encoding='utf-8')
    (p / 'bancas.json').write_text(json.dumps({'bancas': bancas}), encoding='utf-8')
    (p / 'PARA-O-DONO.md').write_text(dono, encoding='utf-8', newline='\n')
    for slug in catalogo:
        (p / 'catalogo').mkdir(exist_ok=True)
        (p / 'catalogo' / f'{slug}.json').write_text('[]', encoding='utf-8')
        (p / 'trabalho' / slug).mkdir(parents=True)
        (p / 'trabalho' / slug / 'lote-001.json').write_text('{}', encoding='utf-8')


def item(i, banca, estado):
    return {'id': i, 'banca': banca, 'estado': estado}


def test_junta_bancas_sem_desfazer_o_resolvedor(tmp_path):
    bancas = [{'slug': 'a'}, {'slug': 'b'}]
    base = [item('a1', 'a', 'extraido'), item('a2', 'a', 'descoberto'), item('b1', 'b', 'descoberto')]
    atual = [item('a1', 'a', 'conferido'), *base[1:]]  # o Resolvedor andou durante a coleta
    _acervo(tmp_path / 'raiz', atual, [{'slug': 'a'}, {'slug': 'b', 'so_local': True}])  # marcada durante a coleta
    _acervo(tmp_path / 'partida', base, bancas)
    _acervo(tmp_path / 'r' / 'a', [base[0], item('a2', 'a', 'extraido'), base[2], item('a3', 'a', 'baixado')],
            bancas, 'base\nnota a\n', ['a'])
    _acervo(tmp_path / 'r' / 'b', [*base[:2], item('b1', 'b', 'revisao')], [{'slug': 'a'}, {'slug': 'b', 'bloqueada': True}],
            'base\nnota b\n', ['b'])
    raiz, p = tmp_path / 'raiz', tmp_path / 'partida'
    assert juntar.juntar(raiz, p, tmp_path / 'r') == ['a', 'b']
    fila = {i['id']: i['estado'] for i in json.loads((raiz / 'FILA.json').read_text(encoding='utf-8'))}
    assert fila == {'a1': 'conferido', 'a2': 'extraido', 'b1': 'revisao', 'a3': 'baixado'}
    assert (raiz / 'PARA-O-DONO.md').read_text(encoding='utf-8') == 'base\nnota a\nnota b\n'
    assert json.loads((raiz / 'bancas.json').read_text(encoding='utf-8'))['bancas'][1]['bloqueada']
    assert json.loads((raiz / 'bancas.json').read_text(encoding='utf-8'))['bancas'][1]['so_local']
    assert (raiz / 'trabalho' / 'a' / 'lote-001.json').exists() and (raiz / 'catalogo' / 'b.json').exists()
