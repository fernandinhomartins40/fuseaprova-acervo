"""O lote que o coletor grava passa pelas ferramentas do Resolvedor (cegar, mostrar, conferir, pacote)."""
import json
import pathlib
import subprocess
import sys

from test_coletor import rodar

FERR = pathlib.Path(__file__).resolve().parents[2] / 'ferramentas'


def roda(*args):
    return subprocess.run([sys.executable, '-I', '-X', 'utf8', *map(str, args)], capture_output=True, text=True)


def test_lote_do_coletor_nas_ferramentas(raiz, relogio, tmp_path, monkeypatch):
    monkeypatch.setenv('COLETOR_CACHE_DIR', str(tmp_path.parent / (tmp_path.name + '-cache')))
    assert rodar(raiz, relogio, __import__('test_coletor').rotas())[0] == 0
    (raiz / 'assuntos-prod.tsv').write_text('matematica|operacoes|Operações\ngerais|cores|Cores\n', encoding='utf-8')

    r = roda(FERR / 'cegar.py', raiz, 'teste', 'lote-001')
    assert r.returncode == 0, r.stderr
    cego = json.loads((raiz / 'cego/teste/lote-001.json').read_text(encoding='utf-8'))
    assert all('gabaritoOficial' not in q and 'ocorrencias' not in q for q in cego['questoes'])

    r = roda(FERR / 'mostrar.py', raiz, 'teste', 'lote-001')
    assert r.returncode == 0, r.stderr
    assert 'Quanto é 2 + 2?' in r.stdout and '(ANULADA)' in r.stdout and 'FIGURA: figuras/teste/' in r.stdout

    enr = {'assuntosNovos': [], 'questoes': [
        {'n': 1, 'r': 'B', 'd': 'matematica', 'a': 'operacoes', 'ar': [], 'f': 1, 'di': 'Some.', 'ex': '2 + 2 = 4.', 'db': 'Conta.'},
        {'n': 2, 'r': 'C', 'd': 'gerais', 'a': 'cores', 'ar': [], 'f': 1, 'img': True}]}
    (raiz / 'enriquecido/teste').mkdir(parents=True)
    (raiz / 'enriquecido/teste/lote-001.json').write_text(json.dumps(enr), encoding='utf-8')
    r = roda(FERR / 'conferir.py', raiz, 'teste', 'lote-001')
    assert r.returncode == 0, r.stdout + r.stderr

    saida = raiz / 'lotes/teste/lote-001.json'
    r = roda(FERR / 'pacote.py', raiz, 'teste', saida, 1, 1)
    assert r.returncode == 0, r.stdout + r.stderr
    pacote = json.loads(saida.read_text(encoding='utf-8'))
    assert pacote['formato'] == 'fuse-aprova/conteudo@1'
    assert [q['status'] for q in pacote['questoes']] == ['publicada', 'anulada']
    assert pacote['provas'][0]['cargo'] == 'Agente Administrativo'
