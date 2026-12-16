"""Junta na raiz o resultado das bancas coletadas em paralelo (uma máquina por banca no Actions).

Uso: python -X utf8 juntar.py <raiz> <pasta partida> <pasta resultados>
`partida` tem FILA.json, PARA-O-DONO.md e CUSTO.md de quando a coleta começou;
`resultados/<slug>/` é a cópia do acervo depois da coleta daquela banca. Cada banca só leva o que é dela.
Na fila, só entra o item que a coleta mudou em relação à partida: o que o Resolvedor mudou enquanto isso fica.
shortcut: ocorrência em lote de OUTRA banca (questão repetida entre bancas) não é levada; rever se fizer falta.
"""
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import acervo  # noqa: E402


def _ler(p) -> str:
    p = pathlib.Path(p)
    return p.read_text(encoding='utf-8') if p.exists() else ''


def juntar(raiz, partida_dir, resultados) -> list:
    raiz, partida_dir, feitas = pathlib.Path(raiz), pathlib.Path(partida_dir), []
    partida = {i['id']: i for i in acervo.ler_fila(partida_dir)}
    fila = acervo.ler_fila(raiz)
    pos = {i['id']: k for k, i in enumerate(fila)}
    bancas = acervo.ler_bancas(raiz)
    for res in sorted(p for p in pathlib.Path(resultados).iterdir() if (p / 'FILA.json').exists()):
        slug = res.name
        for item in acervo.ler_fila(res):
            if item['banca'] != slug or item == partida.get(item['id']):
                continue
            if item['id'] in pos:
                fila[pos[item['id']]] = item
            else:
                pos[item['id']] = len(fila)
                fila.append(item)
        if (res / 'catalogo' / f'{slug}.json').exists():
            (raiz / 'catalogo').mkdir(exist_ok=True)
            shutil.copy2(res / 'catalogo' / f'{slug}.json', raiz / 'catalogo')
        for pasta in ('trabalho', 'figuras'):
            if (res / pasta / slug).is_dir():
                shutil.copytree(res / pasta / slug, raiz / pasta / slug, dirs_exist_ok=True)
        nova = acervo.banca(res, slug)
        for k, b in enumerate(bancas['bancas']):
            if b['slug'] == slug and nova:
                # A configuração é da main: rodada que começou antes não desfaz uma mudança feita à mão.
                for campo in ('so_local', 'coleta', 'observacoes'):
                    nova.pop(campo, None)
                    if campo in b:
                        nova[campo] = b[campo]
                bancas['bancas'][k] = nova
        for nome in ('PARA-O-DONO.md', 'CUSTO.md'):  # só o que a coleta acrescentou no fim
            antes, texto = _ler(partida_dir / nome), _ler(res / nome)
            if texto.startswith(antes) and len(texto) > len(antes):
                with open(raiz / nome, 'a', encoding='utf-8', newline='\n') as f:
                    f.write(texto[len(antes):])
        feitas.append(slug)
    acervo.gravar_fila(raiz, fila)
    acervo.gravar_json(raiz / 'bancas.json', bancas)
    return feitas


if __name__ == '__main__':
    print('Bancas juntadas:', ', '.join(juntar(*sys.argv[1:4])) or 'nenhuma')
